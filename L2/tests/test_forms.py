from datetime import date, timedelta
from django.contrib.auth.models import User
from django.test import TestCase
from service.forms import SignUpForm, RepairOrderForm, ReviewForm
from service.models import PromoCode
from .factories import make_client, make_car, make_service


class SignUpFormTests(TestCase):
    def payload(self, **overrides):
        data = {
            "username": "newclient",
            "first_name": "Ivan",
            "last_name": "Ivanov",
            "email": "ivan@example.com",
            "phone": "+375 (29) 123-45-67",
            "birth_date": "1995-05-10",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        }
        data.update(overrides)
        return data

    def test_valid_signup_form(self):
        self.assertTrue(SignUpForm(data=self.payload()).is_valid())

    def test_signup_rejects_duplicate_username_case_insensitive(self):
        User.objects.create_user(username="NewClient")
        form = SignUpForm(data=self.payload())
        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)

    def test_signup_rejects_username_with_symbols(self):
        form = SignUpForm(data=self.payload(username="bad_user"))
        self.assertFalse(form.is_valid())

    def test_signup_rejects_invalid_email(self):
        form = SignUpForm(data=self.payload(email="not-an-email"))
        self.assertFalse(form.is_valid())

    def test_signup_rejects_unsupported_phone_operator(self):
        form = SignUpForm(data=self.payload(phone="+375 (17) 123-45-67"))
        self.assertFalse(form.is_valid())
        self.assertIn("phone", form.errors)

    def test_signup_rejects_underage_user(self):
        form = SignUpForm(data=self.payload(birth_date=(date.today() - timedelta(days=365 * 16)).isoformat()))
        self.assertFalse(form.is_valid())
        self.assertIn("birth_date", form.errors)

    def test_signup_rejects_mismatched_passwords(self):
        form = SignUpForm(data=self.payload(password2="DifferentPass123!"))
        self.assertFalse(form.is_valid())


class RepairOrderFormTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_client()
        self.car = make_car(self.profile)
        self.service = make_service()

    def payload(self, **overrides):
        data = {
            "car": self.car.pk,
            "services": [self.service.pk],
            "planned_date": (date.today() + timedelta(days=1)).isoformat(),
            "notes": "Проверить двигатель",
            "promo_code_text": "",
        }
        data.update(overrides)
        return data

    def test_valid_order_form(self):
        self.assertTrue(RepairOrderForm(data=self.payload(), user=self.user).is_valid())

    def test_order_form_rejects_past_date(self):
        form = RepairOrderForm(
            data=self.payload(planned_date=(date.today() - timedelta(days=1)).isoformat()), user=self.user
        )
        self.assertFalse(form.is_valid())
        self.assertIn("planned_date", form.errors)

    def test_order_form_rejects_unknown_promo(self):
        form = RepairOrderForm(data=self.payload(promo_code_text="UNKNOWN"), user=self.user)
        self.assertFalse(form.is_valid())
        self.assertIn("promo_code_text", form.errors)

    def test_order_form_accepts_active_promo_case_insensitively(self):
        PromoCode.objects.create(code="SAVE10", discount_percent=10)
        form = RepairOrderForm(data=self.payload(promo_code_text="save10"), user=self.user)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["promo_code_text"], "SAVE10")

    def test_order_form_rejects_inactive_promo(self):
        PromoCode.objects.create(code="STOP", discount_percent=10, is_active=False)
        form = RepairOrderForm(data=self.payload(promo_code_text="STOP"), user=self.user)
        self.assertFalse(form.is_valid())

    def test_order_form_rejects_expired_promo(self):
        PromoCode.objects.create(code="OLD", discount_percent=10, expires_at=date.today() - timedelta(days=1))
        form = RepairOrderForm(data=self.payload(promo_code_text="OLD"), user=self.user)
        self.assertFalse(form.is_valid())


class ReviewFormTests(TestCase):
    def test_review_form_accepts_rating_1_and_5(self):
        for rating in (1, 5):
            form = ReviewForm(data={"rating": rating, "text": "Отзыв"})
            self.assertTrue(form.is_valid(), form.errors)

    def test_review_form_rejects_rating_out_of_range(self):
        for rating in (0, 6):
            form = ReviewForm(data={"rating": rating, "text": "Отзыв"})
            self.assertFalse(form.is_valid())
