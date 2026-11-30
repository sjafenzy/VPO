from django.contrib import admin

from .models import (
    Car,
    CarType,
    ClientProfile,
    CompanyInfo,
    ContactPerson,
    GlossaryTerm,
    MasterProfile,
    NewsArticle,
    OrderPart,
    PartType,
    PromoCode,
    RepairOrder,
    Review,
    Service,
    ServiceCategory,
    SparePart,
    Vacancy,
)


class OrderPartInline(admin.TabularInline):
    model = OrderPart
    extra = 1


@admin.register(RepairOrder)
class RepairOrderAdmin(admin.ModelAdmin):
    list_display = ("id", "client", "master", "status", "planned_date", "created_at")
    list_filter = ("status", "planned_date", "created_at")
    search_fields = ("client__user__username", "car__brand", "car__model")
    inlines = [OrderPartInline]
    filter_horizontal = ("services",)


@admin.register(Service, ServiceCategory, CarType, PartType, SparePart, Car, ClientProfile, MasterProfile)
class MainAdmin(admin.ModelAdmin):
    search_fields = ("id",)


@admin.register(Review, PromoCode, NewsArticle, CompanyInfo, GlossaryTerm, ContactPerson, Vacancy)
class ExtraPagesAdmin(admin.ModelAdmin):
    pass


# Register your models here.
