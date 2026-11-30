from django.urls import path, re_path

from . import views

app_name = "service"

urlpatterns = [
    path("", views.home, name="home"),
    path("tz/", views.set_timezone, name="set_timezone"),
    path("services/", views.services_catalog, name="services_catalog"),
    path("schedule/", views.master_schedule, name="master_schedule"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("signup/", views.signup, name="signup"),
    path("orders/", views.order_list, name="orders"),
    path("orders/new/", views.order_create, name="order_create"),
    path("orders/<int:pk>/edit/", views.order_update, name="order_update"),
    path("orders/<int:pk>/delete/", views.order_delete, name="order_delete"),
    path("orders/<int:pk>/status/", views.order_change_status, name="order_change_status"),
    path("reviews/", views.reviews, name="reviews"),
    path("reviews/new/", views.add_review, name="review_create"),
    path("reviews/<int:pk>/edit/", views.review_update, name="review_update"),
    path("reviews/<int:pk>/delete/", views.review_delete, name="review_delete"),
    path("company/", views.company, name="company"),
    path("news/", views.news_list, name="news"),
    path("faq/", views.faq, name="faq"),
    path("glossary/", views.glossary, name="glossary"),
    path("contacts/", views.contacts, name="contacts"),
    path("vacancies/", views.vacancies, name="vacancies"),
    path("privacy/", views.privacy, name="privacy"),
    path("promocodes/", views.promo_codes, name="promocodes"),
    path("external-api/", views.external_api_data, name="external_api"),
    path("api/private/orders/", views.private_orders_api, name="private_orders_api"),
    re_path(r"^news/(?P<pk>\d{1,4})/$", views.news_detail, name="news_by_id"),
]
