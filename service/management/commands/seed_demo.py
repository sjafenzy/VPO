from datetime import date, timedelta

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand

from service.models import (
    PartType,
    SparePart,
    OrderPart,
    Car,
    CarType,
    ClientProfile,
    MasterProfile,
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


class Command(BaseCommand):
    help = "Наполняет демо-данными проект автосервиса."

    def handle(self, *args, **options):
        Group.objects.get_or_create(name="client")
        car_types = []
        for i in range(1, 11):
            car_type, _ = CarType.objects.get_or_create(name=f"Тип авто {i}", defaults={"description": "Демо тип авто"})
            car_types.append(car_type)
        diagnostics, _ = ServiceCategory.objects.get_or_create(name="Диагностика")
        for i in range(1, 10):
            ServiceCategory.objects.get_or_create(
                name=f"Категория {i}", defaults={"description": "Демо категория услуг"}
            )

        master_user, created = User.objects.get_or_create(username="master1", defaults={"email": "master1@mail.test"})
        if created:
            master_user.set_password("StrongPass123")
            master_user.first_name = "Мастер"
            master_user.last_name = "Первый"
            master_user.save()
        master_profile, _ = MasterProfile.objects.get_or_create(
            user=master_user,
            defaults={"phone": "+375 (29) 555-55-55", "birth_date": date(1990, 2, 2)},
        )
        master_profile.specializations.add(diagnostics)
        for i in range(2, 11):
            staff_user, created = User.objects.get_or_create(
                username=f"master{i}", defaults={"email": f"master{i}@mail.test"}
            )
            if created:
                staff_user.set_password("StrongPass123")
                staff_user.first_name = "Мастер"
                staff_user.last_name = f"#{i}"
                staff_user.save()
            profile, _ = MasterProfile.objects.get_or_create(
                user=staff_user,
                defaults={"phone": f"+375 (29) 600-60-{i:02d}", "birth_date": date(1988, 3, min(i, 28))},
            )
            profile.specializations.add(diagnostics)

        services = []
        for i in range(1, 11):
            service, _ = Service.objects.get_or_create(
                name=f"Услуга {i}",
                defaults={"category": diagnostics, "base_price": 30 + i * 10, "duration_minutes": 40 + i * 5},
            )
            services.append(service)

        part_types = []
        for i in range(1, 11):
            part_type, _ = PartType.objects.get_or_create(name=f"Тип запчастей {i}")
            part_types.append(part_type)
        spare_parts = []
        for i in range(1, 11):
            part, _ = SparePart.objects.get_or_create(
                sku=f"SKU-{1000 + i}",
                defaults={
                    "name": f"Запчасть {i}",
                    "part_type": part_types[(i - 1) % len(part_types)],
                    "price": 10 + i * 2,
                    "stock": 5 + i,
                },
            )
            spare_parts.append(part)

        for i in range(1, 11):
            username = f"client{i}"
            user, created = User.objects.get_or_create(username=username, defaults={"email": f"{username}@mail.test"})
            if created:
                user.set_password("StrongPass123")
                user.save()
            profile, _ = ClientProfile.objects.get_or_create(
                user=user,
                defaults={"phone": f"+375 (29) 000-00-{i:02d}", "birth_date": date(1990, 1, min(i, 28))},
            )
            car, _ = Car.objects.get_or_create(
                client=profile,
                vin=f"WVWZZZ3CZJE1234{i:02d}",
                defaults={
                    "car_type": car_types[(i - 1) % len(car_types)],
                    "brand": "Skoda",
                    "model": f"Octavia {i}",
                    "year": 2016 + i % 5,
                    "plate_number": f"{1000 + i} AB-7",
                },
            )
            order, _ = RepairOrder.objects.get_or_create(
                client=profile,
                car=car,
                planned_date=date.today() + timedelta(days=i),
                defaults={
                    "notes": "Демо заказ",
                    "master": master_profile,
                    "status": RepairOrder.Status.DONE if i % 2 == 0 else RepairOrder.Status.NEW,
                },
            )
            order.services.set(services[: (i % 5) + 1])
            part = spare_parts[(i - 1) % len(spare_parts)]
            OrderPart.objects.get_or_create(
                order=order,
                part=part,
                defaults={"quantity": 1 + i % 3, "price_at_moment": part.price},
            )

        CompanyInfo.objects.update_or_create(
            id=1,
            defaults={
                "text": (
                    "AutoMaster 17 выполняет диагностику, плановое ТО и сложный ремонт авто. "
                    "Мы работаем с оригинальными и аналоговыми запчастями, предоставляем гарантию на работы."
                )
            },
        )

        for i in range(1, 11):
            NewsArticle.objects.get_or_create(
                title=f"Новость автосервиса #{i}",
                defaults={
                    "short_text": f"Короткое описание новости #{i}.",
                    "body": f"Полный текст новости #{i} о работе автосервиса и новых услугах.",
                    "image_url": "https://images.unsplash.com/photo-1493238792000-8113da705763",
                },
            )

        for i in range(1, 11):
            GlossaryTerm.objects.get_or_create(
                term=f"Термин {i}",
                defaults={"answer": f"Описание термина {i} для словаря автосервиса."},
            )

        for i in range(1, 11):
            ContactPerson.objects.get_or_create(
                email=f"contact{i}@automaster17.by",
                defaults={
                    "name": f"Сотрудник {i}",
                    "role": f"Роль {i}",
                    "work_description": f"Описание выполняемых работ сотрудника {i}.",
                    "phone": f"+375 (29) 110-11-{i:02d}",
                    "photo_url": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e",
                },
            )

        for i in range(1, 11):
            Vacancy.objects.get_or_create(
                title=f"Вакансия {i}",
                defaults={"description": f"Описание обязанностей и требований для вакансии {i}."},
            )

        for i in range(1, 11):
            PromoCode.objects.get_or_create(
                code=f"PROMO{i:02d}",
                defaults={"discount_percent": 5 + i, "is_active": i % 3 != 0},
            )

        for i in range(1, 11):
            user = User.objects.filter(username=f"client{i}").first()
            if user:
                Review.objects.get_or_create(
                    author=user,
                    text=f"Обслуживание понравилось, заказ #{i} выполнен качественно.",
                    defaults={"rating": 4 + (i % 2)},
                )

        self.stdout.write(self.style.SUCCESS("Демо-данные созданы"))
