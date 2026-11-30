import calendar
import io
import logging
import statistics
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402 - backend is selected immediately before pyplot import

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import RepairOrderForm, ReviewForm, SignUpForm
from .models import (
    ClientProfile,
    CompanyInfo,
    ContactPerson,
    GlossaryTerm,
    NewsArticle,
    PromoCode,
    RepairOrder,
    Review,
    Service,
    ServiceCategory,
    Vacancy,
)

logger = logging.getLogger(__name__)

# Order lifecycle from L1: new -> in_progress/cancelled; in_progress -> done/cancelled.
# done and cancelled are terminal states.
ORDER_STATUS_TRANSITIONS = {
    RepairOrder.Status.NEW: {RepairOrder.Status.IN_PROGRESS, RepairOrder.Status.CANCELLED},
    RepairOrder.Status.IN_PROGRESS: {RepairOrder.Status.DONE, RepairOrder.Status.CANCELLED},
    RepairOrder.Status.DONE: set(),
    RepairOrder.Status.CANCELLED: set(),
}


def _user_timezone(request):
    tz_name = request.session.get("tz") or request.GET.get("tz") or settings.TIME_ZONE
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo("UTC")


def set_timezone(request):
    tz = (request.GET.get("tz") or "").strip()
    if tz:
        request.session["tz"] = tz
    return JsonResponse({"ok": True, "tz": request.session.get("tz", settings.TIME_ZONE)})


def _fmt_dt_pair(dt, user_tz):
    if not dt:
        return {"utc": "", "user": ""}
    if timezone.is_aware(dt):
        utc_dt = dt.astimezone(ZoneInfo("UTC"))
        user_dt = utc_dt.astimezone(user_tz)
    else:
        utc_dt = dt
        user_dt = dt
    return {
        "utc": utc_dt.strftime("%d/%m/%Y %H:%M"),
        "user": user_dt.strftime("%d/%m/%Y %H:%M"),
    }


def _build_status_chart_svg(status_counts):
    labels_map = {
        "new": "New",
        "in_progress": "In progress",
        "done": "Done",
        "cancelled": "Cancelled",
    }
    keys = list(labels_map.keys())
    display_labels = list(labels_map.values())
    values = [status_counts.get(k, 0) for k in keys]

    fig, ax = plt.subplots(figsize=(4.2, 2.2))
    bars = ax.bar(display_labels, values, color="#4f46e5", width=0.6)
    ax.set_ylabel("Count")

    for bar in bars:
        height = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            height + max(values) * 0.02 if max(values) else 0.5,
            str(int(height)),
            ha="center",
            va="bottom",
            fontsize=9,
        )

    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def _can_modify_order(user, order):
    """Return whether the user owns the order or is a superuser.

    Use getattr for the reverse one-to-one profile so malformed or lightweight
    test objects without a ``pk`` are denied safely instead of raising
    AttributeError. A real ClientProfile always has a primary key.
    """
    if getattr(user, "is_superuser", False):
        return True
    client_profile = getattr(user, "client_profile", None)
    client_profile_id = getattr(client_profile, "pk", None)
    return client_profile_id is not None and order.client_id == client_profile_id


def _can_change_order_status(user, order=None):
    if user.is_superuser:
        return True
    master = getattr(user, "master_profile", None)
    if master is None:
        return False
    return order is None or order.master_id == master.pk


def _apply_validation_errors_to_form(form, exc):
    if hasattr(exc, "error_dict"):
        for field, errors in exc.error_dict.items():
            form.add_error(field if field != "__all__" else None, errors)
    else:
        form.add_error(None, exc.messages)


def _save_repair_order(request, form, *, existing_order=None):
    order = form.save(commit=False)
    if hasattr(request.user, "client_profile"):
        order.client = request.user.client_profile
    elif existing_order is not None:
        order.client = existing_order.client
    tz_name = form.cleaned_data.get("user_timezone") or str(_user_timezone(request))
    order.set_submitted_timestamps(tz_name)
    try:
        order.save()
    except ValidationError as exc:
        _apply_validation_errors_to_form(form, exc)
        return None
    form.save_m2m()
    return order


NO_USER_USERNAME = "NO USER"


def _can_post_review(user):
    if not user.is_authenticated:
        return False
    return user.username.strip().upper() != NO_USER_USERNAME


def _can_modify_review(user, review):
    if user.is_superuser:
        return True
    return review.author_id == user.id


def home(request):
    latest_article = NewsArticle.objects.first()
    return render(request, "service/home.html", {"latest_article": latest_article})


def services_catalog(request):
    categories = ServiceCategory.objects.order_by("name")
    queryset = Service.objects.select_related("category").order_by("name")

    selected_category = request.GET.get("category", "").strip()
    if selected_category:
        queryset = queryset.filter(category_id=selected_category)

    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    if min_price:
        try:
            queryset = queryset.filter(base_price__gte=float(min_price))
        except ValueError:
            pass
    if max_price:
        try:
            queryset = queryset.filter(base_price__lte=float(max_price))
        except ValueError:
            pass

    if not request.user.is_authenticated:
        queryset = queryset.filter(available_for_guests=True)

    return render(
        request,
        "service/services_catalog.html",
        {
            "services": queryset,
            "categories": categories,
            "selected_category": selected_category,
            "min_price": min_price,
            "max_price": max_price,
        },
    )


@login_required
def master_schedule(request):
    if not hasattr(request.user, "master_profile"):
        return HttpResponseForbidden("Доступно только мастеру.")

    master = request.user.master_profile
    orders = (
        RepairOrder.objects.filter(master=master)
        .select_related("client__user", "car")
        .prefetch_related("services")
        .order_by("planned_date", "created_at")
    )

    schedule = {}
    for order in orders:
        key = order.planned_date.strftime("%d/%m/%Y")
        schedule.setdefault(key, []).append(order)

    return render(
        request,
        "service/master_schedule.html",
        {
            "master": master,
            "schedule": schedule,
        },
    )


def signup(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            try:
                user = form.save()
            except IntegrityError:
                form.add_error("username", "Пользователь с таким логином уже зарегистрирован.")
            else:
                login(request, user)
                return redirect("service:dashboard")
    else:
        form = SignUpForm()
    return render(request, "registration/signup.html", {"form": form})


@login_required
def dashboard(request):
    tz = _user_timezone(request)
    now_utc = timezone.now()
    now_user = now_utc.astimezone(tz)

    orders = RepairOrder.objects.select_related("client__user", "master__user", "car").prefetch_related("services")
    if hasattr(request.user, "client_profile"):
        orders = orders.filter(client=request.user.client_profile)
    elif hasattr(request.user, "master_profile"):
        orders = orders.filter(master=request.user.master_profile)

    totals = [float(order.total_price) for order in orders]
    all_orders = RepairOrder.objects.prefetch_related("services").select_related("client__user")
    all_totals = [float(order.total_price) for order in all_orders]
    clients_alpha = ClientProfile.objects.select_related("user").order_by(
        "user__last_name", "user__first_name", "user__username"
    )
    client_ages = []
    today = timezone.localdate()
    for client in clients_alpha:
        years = (
            today.year
            - client.birth_date.year
            - ((today.month, today.day) < (client.birth_date.month, client.birth_date.day))
        )
        client_ages.append(years)

    category_counter = {}
    category_revenue = {}
    for order in all_orders:
        for service in order.services.all():
            category_name = service.category.name
            category_counter[category_name] = category_counter.get(category_name, 0) + 1
            category_revenue[category_name] = category_revenue.get(category_name, 0) + float(service.base_price)

    most_popular_category = max(category_counter, key=category_counter.get, default="Нет данных")
    most_profitable_category = max(category_revenue, key=category_revenue.get, default="Нет данных")
    status_counts = dict(all_orders.values("status").annotate(total=Count("id")).values_list("status", "total"))

    stats = {
        "orders_count": orders.count(),
        "revenue_total": sum(totals) if totals else 0,
        "mean": statistics.mean(totals) if totals else 0,
        "median": statistics.median(totals) if totals else 0,
        "mode": statistics.mode(totals) if len(totals) >= 2 else 0,
        "all_revenue_total": sum(all_totals) if all_totals else 0,
        "all_sales_mean": statistics.mean(all_totals) if all_totals else 0,
        "all_sales_median": statistics.median(all_totals) if all_totals else 0,
        "all_sales_mode": statistics.mode(all_totals) if len(all_totals) >= 2 else 0,
        "client_age_mean": statistics.mean(client_ages) if client_ages else 0,
        "client_age_median": statistics.median(client_ages) if client_ages else 0,
        "most_popular_category": most_popular_category,
        "most_profitable_category": most_profitable_category,
    }

    calendar_text = calendar.TextCalendar(firstweekday=0).formatmonth(now_user.year, now_user.month)

    master_clients = []
    if hasattr(request.user, "master_profile"):
        master_clients = (
            ClientProfile.objects.filter(orders__master=request.user.master_profile)
            .select_related("user")
            .distinct()
            .order_by("user__last_name", "user__first_name", "user__username")
        )

    return render(
        request,
        "service/dashboard.html",
        {
            "orders": orders[:10],
            "stats": stats,
            "today_user": now_user.strftime("%d/%m/%Y"),
            "today_utc": now_utc.strftime("%d/%m/%Y"),
            "now_utc": now_utc.strftime("%d/%m/%Y %H:%M"),
            "now_user": now_user.strftime("%d/%m/%Y %H:%M"),
            "calendar_text": calendar_text,
            "timezone_name": str(tz),
            "status_chart_svg": _build_status_chart_svg(status_counts),
            "clients_alpha": clients_alpha,
            "master_clients": master_clients,
        },
    )


@login_required
def order_list(request):
    tz = _user_timezone(request)
    queryset = (
        RepairOrder.objects.select_related("client", "master", "car")
        .prefetch_related("services", "order_parts", "promo_code")
        .order_by("-created_at")
    )

    if request.user.is_superuser:
        pass
    elif hasattr(request.user, "client_profile"):
        queryset = queryset.filter(client=request.user.client_profile)
    elif hasattr(request.user, "master_profile"):
        queryset = queryset.filter(master=request.user.master_profile)
    else:
        queryset = queryset.none()

    query = request.GET.get("q", "").strip()
    sort = request.GET.get("sort", "-created_at")
    if query:
        queryset = queryset.filter(
            Q(car__brand__icontains=query)
            | Q(car__model__icontains=query)
            | Q(client__user__username__icontains=query)
            | Q(notes__icontains=query)
        )
    if sort in {"created_at", "-created_at", "planned_date", "-planned_date"}:
        queryset = queryset.order_by(sort)

    visible_orders = list(queryset[:200])
    order_rows = []
    for order in visible_orders:
        created = _fmt_dt_pair(order.created_at, tz)
        updated = _fmt_dt_pair(order.updated_at, tz)
        allowed_statuses = ORDER_STATUS_TRANSITIONS.get(order.status, set())
        allowed_choices = [(value, label) for value, label in RepairOrder.Status.choices if value in allowed_statuses]
        order_rows.append(
            {
                "order": order,
                "created_user": created["user"],
                "created_utc": created["utc"],
                "updated_user": updated["user"],
                "updated_utc": updated["utc"],
                "status_choices": allowed_choices,
            }
        )

    return render(
        request,
        "service/order_list.html",
        {
            "orders": order_rows,
            "query": query,
            "sort": sort,
            "status_choices": RepairOrder.Status.choices,
            "can_change_status": _can_change_order_status(request.user),
            "timezone_name": str(tz),
        },
    )


@login_required
def order_change_status(request, pk):
    if request.method != "POST":
        return redirect("service:orders")
    order = get_object_or_404(RepairOrder, pk=pk)
    if not _can_change_order_status(request.user, order):
        return HttpResponseForbidden("Недостаточно прав для смены статуса этого заказа.")

    new_status = request.POST.get("status", "")
    allowed_statuses = ORDER_STATUS_TRANSITIONS.get(order.status, set())
    if new_status not in allowed_statuses:
        messages.error(request, "Недопустимый переход статуса заказа.")
        return redirect("service:orders")

    order.status = new_status
    order.save(update_fields=["status", "updated_at"])
    messages.success(request, f"Статус заказа #{order.pk} обновлен: {order.get_status_display()}.")
    return redirect("service:orders")


@login_required
def order_create(request):
    if not hasattr(request.user, "client_profile"):
        return HttpResponseForbidden("Только клиенты могут создавать заказы.")

    if request.method == "POST":
        form = RepairOrderForm(request.POST, user=request.user)
        if form.is_valid():
            order = _save_repair_order(request, form)
            if order:
                logger.info("New repair order created by %s", request.user.username)
                return redirect("service:orders")
    else:
        form = RepairOrderForm(user=request.user)
    return render(request, "service/order_form.html", {"form": form, "mode": "create"})


@login_required
def order_update(request, pk):
    messages.error(request, "Редактирование заказа после создания недоступно.")
    return redirect("service:orders")


@login_required
def order_delete(request, pk):
    order = get_object_or_404(RepairOrder, pk=pk)
    if not _can_modify_order(request.user, order):
        return HttpResponseForbidden("Недостаточно прав для удаления заказа.")

    if request.method == "POST":
        order.delete()
        return redirect("service:orders")
    return render(request, "service/order_confirm_delete.html", {"order": order})


@login_required
def add_review(request):
    if not _can_post_review(request.user):
        messages.error(request, "Этому пользователю нельзя оставлять отзывы.")
        return redirect("service:reviews")

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.author = request.user
            review.save()
            messages.success(request, "Отзыв добавлен.")
            return redirect("service:reviews")
    else:
        form = ReviewForm()
    return render(request, "service/review_form.html", {"form": form, "mode": "create"})


@login_required
def review_update(request, pk):
    review = get_object_or_404(Review, pk=pk)
    if not _can_modify_review(request.user, review):
        return HttpResponseForbidden("Недостаточно прав для редактирования отзыва.")

    if request.method == "POST":
        form = ReviewForm(request.POST, instance=review)
        if form.is_valid():
            form.save()
            messages.success(request, "Отзыв обновлён.")
            return redirect("service:reviews")
    else:
        form = ReviewForm(instance=review)
    return render(
        request,
        "service/review_form.html",
        {"form": form, "mode": "update", "review": review},
    )


@login_required
def review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk)
    if not _can_modify_review(request.user, review):
        return HttpResponseForbidden("Недостаточно прав для удаления отзыва.")

    if request.method == "POST":
        review.delete()
        messages.success(request, "Отзыв удалён.")
        return redirect("service:reviews")
    return render(request, "service/review_confirm_delete.html", {"review": review})


def reviews(request):
    return render(
        request,
        "service/reviews.html",
        {
            "reviews": Review.objects.select_related("author").all().order_by("-created_at"),
            "can_post_review": _can_post_review(request.user),
        },
    )


def company(request):
    return render(request, "service/company.html", {"info": CompanyInfo.objects.first()})


def news_list(request):
    return render(request, "service/news.html", {"items": NewsArticle.objects.all()})


def news_detail(request, pk):
    item = get_object_or_404(NewsArticle, pk=pk)
    return render(request, "service/news_detail.html", {"item": item})


def faq(request):
    return render(request, "service/faq.html", {"items": GlossaryTerm.objects.all()})


def glossary(request):
    return redirect("service:faq")


def contacts(request):
    return render(request, "service/contacts.html", {"items": ContactPerson.objects.all()})


def vacancies(request):
    return render(request, "service/vacancies.html", {"items": Vacancy.objects.all()})


def privacy(request):
    return render(request, "service/privacy.html")


def promo_codes(request):
    active = PromoCode.objects.filter(is_active=True)
    archived = PromoCode.objects.filter(is_active=False)
    return render(request, "service/promos.html", {"active": active, "archived": archived})


def external_api_data(request):
    dog_url = "https://dog.ceo/api/breeds/image/random"
    catfact_url = "https://catfact.ninja/fact"
    dog_data = {}
    catfact_data = {}
    try:
        dog_data = requests.get(dog_url, timeout=7).json()
    except Exception as exc:
        logger.warning("Dogs API error: %s", exc)
    try:
        catfact_data = requests.get(catfact_url, timeout=7).json()
    except Exception as exc:
        logger.warning("Cat Facts API error: %s", exc)
    return render(
        request,
        "service/external_api.html",
        {
            "dog": dog_data,
            "catfact": catfact_data,
            "fetched_at": timezone.localtime().strftime("%d/%m/%Y %H:%M"),
        },
    )


@login_required
def private_orders_api(request):
    queryset = RepairOrder.objects.all()
    if request.user.is_superuser:
        pass
    elif hasattr(request.user, "client_profile"):
        queryset = queryset.filter(client=request.user.client_profile)
    elif hasattr(request.user, "master_profile"):
        queryset = queryset.filter(master=request.user.master_profile)
    else:
        return HttpResponseForbidden("Для доступа к заказам нужна роль клиента или мастера.")

    payload = list(
        queryset.values("id", "status", "planned_date").annotate(service_count=Count("services")).order_by("id")[:50]
    )
    return JsonResponse({"orders": payload})


# Create your views here.
