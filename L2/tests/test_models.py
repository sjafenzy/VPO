from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from service.models import ClientProfile, PromoCode, RepairOrder, Review
from .factories import make_client, make_car, make_service, make_order


class ProfileModelTests(TestCase):
    def test_client_profile_accepts_adult(self):
        user, profile = make_client()
        self.assertTrue(profile.is_adult)

    def test_client_profile_rejects_minor(self):
        user = User.objects.create_user(username="minor")
        profile = ClientProfile(
            user=user, phone="+375 (29) 123-45-67", birth_date=timezone.localdate() - timedelta(days=365 * 16)
        )
        with self.assertRaises(ValidationError):
            profile.save()

    def test_client_profile_rejects_future_birth_date(self):
        user = User.objects.create_user(username="future")
        profile = ClientProfile(
            user=user, phone="+375 (29) 123-45-67", birth_date=timezone.localdate() + timedelta(days=1)
        )
        with self.assertRaises(ValidationError):
            profile.save()


class RepairOrderModelTests(TestCase):
    def setUp(self):
        _, self.client_profile = make_client()
        self.car = make_car(self.client_profile)
        self.service = make_service()

    def test_order_defaults_to_new_status(self):
        order = make_order(self.client_profile, self.car, self.service)
        self.assertEqual(order.status, RepairOrder.Status.NEW)

    def test_order_rejects_past_planned_date(self):
        order = RepairOrder(client=self.client_profile, car=self.car, planned_date=date.today() - timedelta(days=1))
        with self.assertRaises(ValidationError):
            order.save()

    def test_order_rejects_car_owned_by_another_client(self):
        _, other_profile = make_client("different_car_owner")
        other_car = make_car(other_profile, vin="WVWZZZ3CZJE654325")
        order = RepairOrder(
            client=self.client_profile,
            car=other_car,
            planned_date=date.today() + timedelta(days=1),
        )
        with self.assertRaises(ValidationError) as error:
            order.save()
        self.assertIn("car", error.exception.message_dict)

    def test_order_total_includes_services(self):
        order = make_order(self.client_profile, self.car, self.service)
        self.assertEqual(order.services_total, Decimal("50.00"))
        self.assertEqual(order.total_price, Decimal("50.00"))

    def test_order_total_is_zero_without_discount_when_no_service(self):
        order = RepairOrder.objects.create(
            client=self.client_profile, car=self.car, planned_date=date.today() + timedelta(days=1)
        )
        self.assertEqual(order.total_price, Decimal("0.00"))

    def test_active_promo_discount_is_calculated(self):
        promo = PromoCode.objects.create(code="SAVE10", discount_percent=10)
        order = RepairOrder.objects.create(
            client=self.client_profile, car=self.car, planned_date=date.today() + timedelta(days=1), promo_code=promo
        )
        order.services.add(self.service)
        self.assertEqual(order.promo_discount_amount, Decimal("5.00"))
        self.assertEqual(order.total_price, Decimal("45.00"))

    def test_inactive_promo_is_rejected(self):
        promo = PromoCode.objects.create(code="OFF", discount_percent=10, is_active=False)
        order = RepairOrder(
            client=self.client_profile, car=self.car, planned_date=date.today() + timedelta(days=1), promo_code=promo
        )
        with self.assertRaises(ValidationError):
            order.save()

    def test_expired_promo_is_rejected(self):
        promo = PromoCode.objects.create(code="OLD", discount_percent=10, expires_at=date.today() - timedelta(days=1))
        order = RepairOrder(
            client=self.client_profile, car=self.car, planned_date=date.today() + timedelta(days=1), promo_code=promo
        )
        with self.assertRaises(ValidationError):
            order.save()

    def test_invalid_timezone_falls_back_to_utc(self):
        order = RepairOrder(client=self.client_profile, car=self.car, planned_date=date.today() + timedelta(days=1))
        order.set_submitted_timestamps("Not/A_Timezone")
        self.assertEqual(order.submitted_timezone, "UTC")
        self.assertEqual(order.submitted_at_utc, order.submitted_at_user_tz)

    def test_empty_timezone_uses_utc(self):
        order = RepairOrder(client=self.client_profile, car=self.car, planned_date=date.today() + timedelta(days=1))
        order.set_submitted_timestamps("")
        self.assertEqual(order.submitted_timezone, "UTC")


class ReviewModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="reviewer")

    def test_review_accepts_rating_in_range(self):
        review = Review.objects.create(author=self.user, rating=5, text="Хорошо")
        self.assertEqual(review.rating, 5)

    def test_review_rejects_rating_above_five_on_full_clean(self):
        review = Review(author=self.user, rating=6, text="Текст")
        with self.assertRaises(ValidationError):
            review.full_clean()
