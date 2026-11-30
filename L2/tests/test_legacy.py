from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from service.models import Car, CarType, ClientProfile, RepairOrder, Service, ServiceCategory


class ServiceFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="client1", password="StrongPass123")
        self.client_profile = ClientProfile.objects.create(
            user=self.user, phone="+375 (29) 123-45-67", birth_date=date(1999, 1, 1)
        )
        self.service_category = ServiceCategory.objects.create(name="Диагностика")
        self.service_item = Service.objects.create(
            name="Компьютерная диагностика",
            category=self.service_category,
            base_price=50,
            duration_minutes=30,
        )
        self.car_type = CarType.objects.create(name="Седан")
        self.car = Car.objects.create(
            client=self.client_profile,
            car_type=self.car_type,
            brand="Volkswagen",
            model="Passat",
            year=2018,
            vin="WVWZZZ3CZJE123456",
            plate_number="1234 AB-7",
        )

    def test_home_page(self):
        response = self.client.get(reverse("service:home"))
        self.assertEqual(response.status_code, 200)

    def test_private_api_requires_login(self):
        response = self.client.get(reverse("service:private_orders_api"))
        self.assertEqual(response.status_code, 302)

    def test_create_order(self):
        self.client.login(username="client1", password="StrongPass123")
        response = self.client.post(
            reverse("service:order_create"),
            {
                "car": self.car.id,
                "services": [self.service_item.id],
                "planned_date": (date.today() + timedelta(days=2)).isoformat(),
                "notes": "Проверить тормозные колодки",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(RepairOrder.objects.count(), 1)

    def test_master_schedule_requires_master(self):
        self.client.login(username="client1", password="StrongPass123")
        response = self.client.get(reverse("service:master_schedule"))
        self.assertEqual(response.status_code, 403)


# Create your tests here.
