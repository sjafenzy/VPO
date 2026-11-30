from datetime import date, timedelta
from django.contrib.auth.models import User
from service.models import (
    Car,
    CarType,
    ClientProfile,
    MasterProfile,
    RepairOrder,
    Service,
    ServiceCategory,
)


def make_client(username="client", password="StrongPass123", birth_date=None):
    user = User.objects.create_user(username=username, password=password)
    profile = ClientProfile.objects.create(
        user=user,
        phone="+375 (29) 123-45-67",
        birth_date=birth_date or date(1990, 1, 1),
    )
    return user, profile


def make_master(username="master"):
    user = User.objects.create_user(username=username, password="StrongPass123")
    profile = MasterProfile.objects.create(user=user, phone="+375 (29) 222-33-44", birth_date=date(1985, 1, 1))
    return user, profile


def make_car(client, vin="WVWZZZ3CZJE123456"):
    car_type, _ = CarType.objects.get_or_create(name="Седан")
    return Car.objects.create(
        client=client,
        car_type=car_type,
        brand="Volkswagen",
        model="Passat",
        year=2018,
        vin=vin,
        plate_number="1234 AB-7",
    )


def make_service(name="Диагностика", price="50.00"):
    category, _ = ServiceCategory.objects.get_or_create(name="Диагностика")
    return Service.objects.create(name=name, category=category, base_price=price, duration_minutes=30)


def make_order(client, car, service, **kwargs):
    order = RepairOrder.objects.create(
        client=client,
        car=car,
        planned_date=date.today() + timedelta(days=2),
        **kwargs,
    )
    order.services.add(service)
    return order
