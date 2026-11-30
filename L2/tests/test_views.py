from datetime import date, timedelta
from unittest.mock import patch, Mock
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from service.models import RepairOrder, Review
from .factories import make_client, make_master, make_car, make_service, make_order


class PublicPageTests(TestCase):
    def test_public_pages_return_success(self):
        names = [
            "home",
            "services_catalog",
            "reviews",
            "company",
            "news",
            "faq",
            "contacts",
            "vacancies",
            "privacy",
            "promocodes",
        ]
        for name in names:
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(f"service:{name}")).status_code, 200)

    def test_glossary_redirects_to_faq(self):
        response = self.client.get(reverse("service:glossary"))
        self.assertRedirects(response, reverse("service:faq"))

    def test_timezone_endpoint_stores_timezone(self):
        response = self.client.get(reverse("service:set_timezone"), {"tz": "Europe/Paris"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["tz"], "Europe/Paris")

    def test_timezone_endpoint_without_value_uses_default(self):
        response = self.client.get(reverse("service:set_timezone"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])

    @patch("service.views.requests.get")
    def test_external_api_page_uses_external_responses(self, mocked_get):
        dog = Mock()
        dog.json.return_value = {"message": "https://example.test/dog.jpg"}
        cat = Mock()
        cat.json.return_value = {"fact": "Cats sleep."}
        mocked_get.side_effect = [dog, cat]
        response = self.client.get(reverse("service:external_api"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cats sleep.")
        self.assertEqual(mocked_get.call_count, 2)

    @patch("service.views.requests.get", side_effect=TimeoutError("timeout"))
    def test_external_api_page_survives_external_timeout(self, mocked_get):
        response = self.client.get(reverse("service:external_api"))
        self.assertEqual(response.status_code, 200)


class OrderAccessTests(TestCase):
    def setUp(self):
        self.user, self.profile = make_client("client_a")
        self.car = make_car(self.profile)
        self.service = make_service()
        self.order = make_order(self.profile, self.car, self.service)

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("service:dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_orders_requires_login(self):
        response = self.client.get(reverse("service:orders"))
        self.assertEqual(response.status_code, 302)

    def test_client_sees_own_order(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("service:orders"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"#{self.order.pk}")

    def test_client_can_create_order(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("service:order_create"),
            {
                "car": self.car.pk,
                "services": [self.service.pk],
                "planned_date": (date.today() + timedelta(days=3)).isoformat(),
                "notes": "Плановый осмотр",
                "promo_code_text": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(RepairOrder.objects.count(), 2)

    def test_non_client_cannot_create_order(self):
        other = User.objects.create_user(username="ordinary", password="StrongPass123")
        self.client.force_login(other)
        response = self.client.get(reverse("service:order_create"))
        self.assertEqual(response.status_code, 403)

    def test_order_edit_is_disabled_by_current_implementation(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("service:order_update", args=[self.order.pk]))
        self.assertRedirects(response, reverse("service:orders"))

    def test_client_can_delete_own_order(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("service:order_delete", args=[self.order.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(RepairOrder.objects.filter(pk=self.order.pk).exists())

    def test_client_cannot_delete_another_clients_order(self):
        _, other_profile = make_client("client_delete_other")
        other_car = make_car(other_profile, vin="WVWZZZ3CZJE654326")
        other_order = make_order(other_profile, other_car, self.service)
        self.client.force_login(self.user)
        response = self.client.post(reverse("service:order_delete", args=[other_order.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(RepairOrder.objects.filter(pk=other_order.pk).exists())

    def test_client_cannot_change_order_status(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("service:order_change_status", args=[self.order.pk]), {"status": "done"})
        self.assertEqual(response.status_code, 403)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, RepairOrder.Status.NEW)

    def test_master_can_change_order_status(self):
        master_user, master = make_master()
        self.order.master = master
        self.order.save()
        self.client.force_login(master_user)
        response = self.client.post(
            reverse("service:order_change_status", args=[self.order.pk]), {"status": "in_progress"}
        )
        self.assertEqual(response.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, RepairOrder.Status.IN_PROGRESS)

    def test_invalid_status_does_not_change_order(self):
        master_user, master = make_master()
        self.order.master = master
        self.order.save()
        self.client.force_login(master_user)
        response = self.client.post(reverse("service:order_change_status", args=[self.order.pk]), {"status": "unknown"})
        self.assertEqual(response.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, RepairOrder.Status.NEW)

    def test_master_schedule_forbidden_to_client(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("service:master_schedule"))
        self.assertEqual(response.status_code, 403)

    def test_private_orders_api_requires_authentication(self):
        response = self.client.get(reverse("service:private_orders_api"))
        self.assertEqual(response.status_code, 302)

    def test_private_orders_api_returns_json_for_authenticated_user(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("service:private_orders_api"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("orders", response.json())

    def test_private_orders_api_does_not_expose_other_clients_orders(self):
        _, other_profile = make_client("client_b")
        other_car = make_car(other_profile, vin="WVWZZZ3CZJE654321")
        make_order(other_profile, other_car, self.service)
        self.client.force_login(self.user)
        response = self.client.get(reverse("service:private_orders_api"))
        self.assertEqual(response.status_code, 200)
        returned_ids = {row["id"] for row in response.json()["orders"]}
        self.assertSetEqual(returned_ids, {self.order.pk})

    def test_order_form_does_not_offer_another_clients_car(self):
        _, other_profile = make_client("client_c")
        other_car = make_car(other_profile, vin="WVWZZZ3CZJE654322")
        self.client.force_login(self.user)
        response = self.client.get(reverse("service:order_create"))
        self.assertEqual(response.status_code, 200)
        available_car_ids = set(response.context["form"].fields["car"].queryset.values_list("id", flat=True))
        self.assertNotIn(other_car.pk, available_car_ids)

    def test_order_creation_rejects_posted_foreign_car(self):
        _, other_profile = make_client("client_d")
        other_car = make_car(other_profile, vin="WVWZZZ3CZJE654323")
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("service:order_create"),
            {
                "car": other_car.pk,
                "services": [self.service.pk],
                "planned_date": (date.today() + timedelta(days=2)).isoformat(),
                "notes": "Чужой автомобиль",
                "promo_code_text": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(RepairOrder.objects.count(), 1)
        self.assertIn("car", response.context["form"].errors)

    def test_master_order_list_shows_only_assigned_orders(self):
        master_user, master = make_master("assigned_master")
        self.order.master = master
        self.order.save()
        _, other_profile = make_client("client_e")
        other_car = make_car(other_profile, vin="WVWZZZ3CZJE654324")
        other_order = make_order(other_profile, other_car, self.service)
        self.client.force_login(master_user)
        response = self.client.get(reverse("service:orders"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"#{self.order.pk}")
        self.assertNotContains(response, f"#{other_order.pk}")

    def test_master_cannot_change_unassigned_order(self):
        master_user, _ = make_master("different_master")
        self.client.force_login(master_user)
        response = self.client.post(
            reverse("service:order_change_status", args=[self.order.pk]),
            {"status": RepairOrder.Status.IN_PROGRESS},
        )
        self.assertEqual(response.status_code, 403)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, RepairOrder.Status.NEW)

    def test_plain_authenticated_user_cannot_access_private_orders_api(self):
        ordinary_user = User.objects.create_user(username="ordinary_api_user", password="StrongPass123")
        self.client.force_login(ordinary_user)
        response = self.client.get(reverse("service:private_orders_api"))
        self.assertEqual(response.status_code, 403)

    def test_completed_order_cannot_return_to_new_status(self):
        master_user, master = make_master()
        self.order.master = master
        self.order.status = RepairOrder.Status.DONE
        self.order.save()
        self.client.force_login(master_user)
        self.client.post(reverse("service:order_change_status", args=[self.order.pk]), {"status": "new"})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, RepairOrder.Status.DONE)


class ReviewViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="reviewer", password="StrongPass123")
        self.review = Review.objects.create(author=self.user, rating=5, text="Отлично")

    def test_authenticated_user_can_add_review(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("service:review_create"), {"rating": 4, "text": "Хорошо"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Review.objects.count(), 2)

    def test_owner_can_edit_review(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("service:review_update", args=[self.review.pk]), {"rating": 3, "text": "Обновлено"}
        )
        self.assertEqual(response.status_code, 302)
        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 3)

    def test_owner_can_delete_review(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("service:review_delete", args=[self.review.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Review.objects.filter(pk=self.review.pk).exists())

    def test_other_user_cannot_edit_review(self):
        other = User.objects.create_user(username="other", password="StrongPass123")
        self.client.force_login(other)
        response = self.client.get(reverse("service:review_update", args=[self.review.pk]))
        self.assertEqual(response.status_code, 403)

    def test_other_user_cannot_delete_review(self):
        other = User.objects.create_user(username="other", password="StrongPass123")
        self.client.force_login(other)
        response = self.client.post(reverse("service:review_delete", args=[self.review.pk]))
        self.assertEqual(response.status_code, 403)
