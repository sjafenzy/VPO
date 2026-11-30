import re

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from django.utils import timezone

from .models import Car, ClientProfile, PromoCode, RepairOrder, Review

PHONE_PATTERN = re.compile(r"^\+375 \((29|25|33|44)\) \d{3}-\d{2}-\d{2}$")
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9]+$")


class SignUpForm(UserCreationForm):
    username = forms.CharField(
        max_length=150,
        validators=[
            RegexValidator(
                regex=r"^[A-Za-z0-9]+$",
                message="Логин может содержать только латинские буквы и цифры (без пробелов и символов).",
            )
        ],
        help_text="Только латинские буквы и цифры.",
    )
    email = forms.EmailField(required=True)
    phone = forms.CharField(
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "class": "js-by-phone",
                "autocomplete": "tel",
                "inputmode": "numeric",
                "value": "+375 (  )   -  -  ",
            }
        ),
    )
    birth_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "phone", "birth_date", "password1", "password2")

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if not USERNAME_PATTERN.match(username):
            raise forms.ValidationError("Логин может содержать только латинские буквы и цифры.")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Пользователь с таким логином уже зарегистрирован.")
        return username

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "")
        digits = re.sub(r"\D", "", phone)
        if digits.startswith("375"):
            digits = digits[3:]
        if len(digits) != 9:
            raise forms.ValidationError("Введите номер полностью: 9 цифр после +375.")
        operator = digits[:2]
        if operator not in {"29", "25", "33", "44"}:
            raise forms.ValidationError("Код оператора должен быть 29, 25, 33 или 44.")
        formatted = f"+375 ({operator}) {digits[2:5]}-{digits[5:7]}-{digits[7:9]}"
        if not PHONE_PATTERN.match(formatted):
            raise forms.ValidationError("Некорректный формат номера телефона.")
        return formatted

    def clean_birth_date(self):
        birth_date = self.cleaned_data["birth_date"]
        today = timezone.localdate()
        years = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
        if years < 18:
            raise forms.ValidationError("Регистрация доступна только пользователям 18+.")
        return birth_date

    def save(self, commit=True):
        user = super().save(commit)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            ClientProfile.objects.create(
                user=user,
                phone=self.cleaned_data["phone"],
                birth_date=self.cleaned_data["birth_date"],
            )
        return user


class RepairOrderForm(forms.ModelForm):
    user_timezone = forms.CharField(required=False, widget=forms.HiddenInput())
    promo_code_text = forms.CharField(
        required=False,
        label="Промокод",
        help_text="Введите код купона, если он у вас есть.",
    )

    class Meta:
        model = RepairOrder
        fields = ("car", "services", "planned_date", "notes", "promo_code")
        widgets = {
            "planned_date": forms.DateInput(attrs={"type": "date"}),
            "services": forms.CheckboxSelectMultiple(),
            "promo_code": forms.HiddenInput(),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.order_user = user
        super().__init__(*args, **kwargs)
        if user is not None and hasattr(user, "client_profile"):
            self.fields["car"].queryset = (
                Car.objects.filter(client=user.client_profile)
                .select_related("client__user", "car_type")
                .order_by("brand", "model")
            )
        else:
            # Fail closed: a form without a client context must not expose every customer's cars.
            self.fields["car"].queryset = Car.objects.none()

        def car_label(car):
            return f"{car} — {car.client.user.username}"

        self.fields["car"].label_from_instance = car_label
        if self.instance and self.instance.promo_code_id:
            self.fields["promo_code_text"].initial = self.instance.promo_code.code

    def clean(self):
        cleaned_data = super().clean()
        if self.order_user and hasattr(self.order_user, "client_profile"):
            self.instance.client = self.order_user.client_profile
        return cleaned_data

    def clean_planned_date(self):
        planned_date = self.cleaned_data["planned_date"]
        if planned_date < timezone.localdate():
            raise forms.ValidationError("Плановая дата не может быть в прошлом.")
        return planned_date

    def clean_promo_code_text(self):
        code = (self.cleaned_data.get("promo_code_text") or "").strip().upper()
        if not code:
            return ""
        promo = PromoCode.objects.filter(code__iexact=code).first()
        if not promo:
            raise forms.ValidationError("Промокод не найден.")
        if not promo.is_active:
            raise forms.ValidationError("Промокод неактивен.")
        if promo.expires_at and promo.expires_at < timezone.localdate():
            raise forms.ValidationError("Срок действия промокода истек.")
        return promo.code

    def save(self, commit=True):
        instance = super().save(commit=False)
        code = self.cleaned_data.get("promo_code_text", "")
        if code:
            instance.promo_code = PromoCode.objects.get(code__iexact=code)
        else:
            instance.promo_code = None
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "text")
        widgets = {
            "text": forms.Textarea(attrs={"rows": 4}),
        }
