from datetime import date, timedelta
from django.test import TestCase
from django.urls import reverse
from service.models import RepairOrder
from .factories import make_client, make_master, make_car, make_service


class RepairOrderLifecycleScenarioTests(TestCase):
    def setUp(self):
        self.client_user, self.client_profile = make_client("scenario_client")
        self.master_user, self.master_profile = make_master("scenario_master")
        self.car = make_car(self.client_profile)
        self.service = make_service()

    def test_create_assign_start_and_complete_order(self):
        # Arrange: client, car, service and master are prepared in setUp.
        self.client.force_login(self.client_user)
        # Act 1: client creates a new order.
        create_response = self.client.post(
            reverse("service:order_create"),
            {
                "car": self.car.pk,
                "services": [self.service.pk],
                "planned_date": (date.today() + timedelta(days=2)).isoformat(),
                "notes": "Полный сценарий",
                "promo_code_text": "",
            },
        )
        # Assert 1: the order is persisted in the initial state.
        self.assertEqual(create_response.status_code, 302)
        order = RepairOrder.objects.get(client=self.client_profile)
        self.assertEqual(order.status, RepairOrder.Status.NEW)
        # Act 2: master assigns and starts the order.
        order.master = self.master_profile
        order.save()
        self.client.force_login(self.master_user)
        start_response = self.client.post(
            reverse("service:order_change_status", args=[order.pk]), {"status": "in_progress"}
        )
        # Assert 2: order moved to in progress.
        self.assertEqual(start_response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, RepairOrder.Status.IN_PROGRESS)
        # Act 3: master completes the order.
        finish_response = self.client.post(reverse("service:order_change_status", args=[order.pk]), {"status": "done"})
        # Assert 3: terminal state is stored.
        self.assertEqual(finish_response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, RepairOrder.Status.DONE)

    def test_client_creates_order_and_then_cancels_it_by_deleting(self):
        self.client.force_login(self.client_user)
        response = self.client.post(
            reverse("service:order_create"),
            {
                "car": self.car.pk,
                "services": [self.service.pk],
                "planned_date": (date.today() + timedelta(days=2)).isoformat(),
                "notes": "Отмена",
                "promo_code_text": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        order = RepairOrder.objects.get(client=self.client_profile)
        delete_response = self.client.post(reverse("service:order_delete", args=[order.pk]))
        self.assertEqual(delete_response.status_code, 302)
        self.assertFalse(RepairOrder.objects.filter(pk=order.pk).exists())
