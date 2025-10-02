from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    User,
    Vendor,
    Product,
    Promotion,
    Announcement,
)  # Supplier, Donor, Manufacturer

# Register your models here.

admin.site.register(User, UserAdmin)
admin.site.register(Promotion)
admin.site.register(Announcement)


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "address", "subscription_tier")
    list_filter = ("subscription_tier",)
    search_fields = ("name", "code", "address")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "unit_of_measure", "created_at")
    search_fields = ("name", "code")
    list_filter = ("unit_of_measure", "created_at")


# admin.site.register(Supplier)
# admin.site.register(Donor)
# admin.site.register(Manufacturer)
