from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinLengthValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


phone_validator = RegexValidator(
    regex=r"^\+375 \((29|25|33|44)\) \d{3}-\d{2}-\d{2}$",
    message="Номер должен быть в формате +375 (29) XXX-XX-XX",
)


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ServiceCategory(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class CarType(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class PartType(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True)

    def __str__(self):
        return self.name


class ClientProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="client_profile")
    phone = models.CharField(max_length=19, validators=[phone_validator])
    birth_date = models.DateField()

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def clean(self):
        if self.birth_date > timezone.localdate():
            raise ValidationError({"birth_date": "Дата рождения не может быть из будущего."})
        if not self.is_adult:
            raise ValidationError({"birth_date": "Клиент должен быть старше 18 лет."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def is_adult(self):
        today = timezone.localdate()
        years = (
            today.year
            - self.birth_date.year
            - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))
        )
        return years >= 18


class MasterProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="master_profile")
    phone = models.CharField(max_length=19, validators=[phone_validator])
    birth_date = models.DateField()
    specializations = models.ManyToManyField(ServiceCategory, blank=True, related_name="masters")

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def clean(self):
        if self.birth_date > timezone.localdate():
            raise ValidationError({"birth_date": "Дата рождения не может быть из будущего."})
        if not self.is_adult:
            raise ValidationError({"birth_date": "Мастер должен быть старше 18 лет."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def is_adult(self):
        today = timezone.localdate()
        years = (
            today.year
            - self.birth_date.year
            - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))
        )
        return years >= 18


class Service(TimeStampedModel):
    name = models.CharField(max_length=140)
    category = models.ForeignKey(ServiceCategory, on_delete=models.PROTECT, related_name="services")
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    duration_minutes = models.PositiveIntegerField(default=60)
    available_for_guests = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SparePart(TimeStampedModel):
    name = models.CharField(max_length=140)
    part_type = models.ForeignKey(PartType, on_delete=models.PROTECT, related_name="parts")
    sku = models.CharField(max_length=64, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.sku})"


class Car(TimeStampedModel):
    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name="cars")
    car_type = models.ForeignKey(CarType, on_delete=models.PROTECT, related_name="cars")
    brand = models.CharField(max_length=80)
    model = models.CharField(max_length=80)
    year = models.PositiveIntegerField(validators=[MinValueValidator(1950), MaxValueValidator(2100)])
    vin = models.CharField(max_length=17, validators=[MinLengthValidator(17)], unique=True)
    plate_number = models.CharField(max_length=16)

    class Meta:
        ordering = ["brand", "model"]

    def __str__(self):
        return f"{self.brand} {self.model} [{self.plate_number}]"


class RepairOrder(TimeStampedModel):
    class Status(models.TextChoices):
        NEW = "new", "Новый"
        IN_PROGRESS = "in_progress", "В работе"
        DONE = "done", "Завершен"
        CANCELLED = "cancelled", "Отменен"

    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name="orders")
    master = models.ForeignKey(MasterProfile, on_delete=models.SET_NULL, related_name="orders", null=True, blank=True)
    car = models.ForeignKey(Car, on_delete=models.CASCADE, related_name="orders")
    services = models.ManyToManyField(Service, related_name="orders")
    spare_parts = models.ManyToManyField(SparePart, through="OrderPart", related_name="orders", blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    promo_code = models.ForeignKey("PromoCode", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    planned_date = models.DateField()
    submitted_timezone = models.CharField(max_length=64, default="UTC")
    submitted_at_utc = models.DateTimeField(null=True, blank=True)
    submitted_at_user_tz = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Заказ #{self.pk} - {self.client}"

    def clean(self):
        if self.client_id and self.car_id and self.car.client_id != self.client_id:
            raise ValidationError({"car": "Автомобиль должен принадлежать клиенту, указанному в заказе."})
        if self.planned_date and self.planned_date < timezone.localdate():
            raise ValidationError({"planned_date": "Плановая дата не может быть в прошлом."})
        if self.promo_code:
            if not self.promo_code.is_active:
                raise ValidationError({"promo_code": "Промокод неактивен."})
            if self.promo_code.expires_at and self.promo_code.expires_at < timezone.localdate():
                raise ValidationError({"promo_code": "Срок действия промокода истек."})

    def set_submitted_timestamps(self, tz_name="UTC"):
        now_utc = timezone.now()
        self.submitted_timezone = tz_name or "UTC"
        self.submitted_at_utc = now_utc
        try:
            from zoneinfo import ZoneInfo

            user_tz = ZoneInfo(self.submitted_timezone)
            self.submitted_at_user_tz = now_utc.astimezone(user_tz)
        except Exception:
            self.submitted_timezone = "UTC"
            self.submitted_at_user_tz = now_utc

    def save(self, *args, **kwargs):
        if kwargs.pop("validate", True):
            self.full_clean()
        return super().save(*args, **kwargs)

    @property
    def services_total(self):
        return sum(service.base_price for service in self.services.all())

    @property
    def parts_total(self):
        return sum(item.total_price for item in self.order_parts.select_related("part").all())

    @property
    def subtotal_price(self):
        return self.services_total + self.parts_total

    @property
    def promo_discount_amount(self):
        if not self.promo_code_id:
            return Decimal("0.00")
        return self.subtotal_price * Decimal(self.promo_code.discount_percent) / Decimal("100")

    @property
    def total_price(self):
        total = self.subtotal_price - self.promo_discount_amount
        return total if total > 0 else Decimal("0.00")


class OrderPart(models.Model):
    order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE, related_name="order_parts")
    part = models.ForeignKey(SparePart, on_delete=models.PROTECT, related_name="order_parts")
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    price_at_moment = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])

    class Meta:
        unique_together = ("order", "part")

    @property
    def total_price(self):
        return self.price_at_moment * self.quantity


class Review(TimeStampedModel):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField()


class PromoCode(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True)
    discount_percent = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(90)])
    is_active = models.BooleanField(default=True)
    expires_at = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.code


class NewsArticle(TimeStampedModel):
    title = models.CharField(max_length=200)
    short_text = models.CharField(max_length=240)
    body = models.TextField()
    image_url = models.URLField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class CompanyInfo(models.Model):
    text = models.TextField()


class GlossaryTerm(TimeStampedModel):
    term = models.CharField(max_length=120)
    answer = models.TextField()


class ContactPerson(models.Model):
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=120)
    photo_url = models.URLField(blank=True)
    work_description = models.TextField(blank=True)
    phone = models.CharField(max_length=19, validators=[phone_validator])
    email = models.EmailField()


class Vacancy(models.Model):
    title = models.CharField(max_length=160)
    description = models.TextField()


# Create your models here.
