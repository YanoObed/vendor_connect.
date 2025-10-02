from django.db import models
from django.contrib.auth.models import AbstractUser
import datetime

MAX_CODE_LENGTH = 100
MAX_NAME_LENGTH = 100

COUNTRY = "CNT"
ZONE = "ZNE"
REGION = "RGN"
DISTRICT = "DST"
ZONE_LEVEL_CHOICES = [
    (COUNTRY, "COUNTRY"),
    (ZONE, "ZONE"),
    (REGION, "REGION"),
    (DISTRICT, "DISTRICT"),
]

STOCK_AVAILABLE = "AVAILABLE"
STOCK_NOT_AVAILABLE = "NOT_AVAILABLE"
UNKNOWN = "UN"

PRODUCT_STATUS_CHOICES = [
    (STOCK_AVAILABLE, "Stock Available"),
    (STOCK_NOT_AVAILABLE, "Stock Not Available"),
]

ORDER_STATUS_CHOICES = [
    ("PENDING", "Pending"),
    ("RECEIVED", "Received"),
    ("IN_PROGRESS", "In Progress"),
    ("DELIVERED", "Delivered"),
    ("CANCELLED", "Cancelled"),
]

TRANSACTION_TYPE_CHOICES = [
    ("ORDER", "Order"),
    ("ADJUSTMENT", "Adjustment"),
    ("DONATION", "Donation"),
]

SUBSCRIPTION_TIER_CHOICES = [
    ("FREE", "Free"),
    ("PREMIUM", "Premium"),
]


class RightsSupport(models.Model):
    class Meta:
        managed = False
        default_permissions = ()
        permissions = (
            ("upload_document", "Can upload document"),
            ("view_dashboard", "Can view dashboard"),
            ("view_reports", "Can view reports"),
            ("view_integration_status", "Can view integration status"),
        )


class Unit(models.Model):
    code = models.CharField(max_length=MAX_CODE_LENGTH, unique=True)
    name = models.CharField(max_length=MAX_NAME_LENGTH)
    conversion_factor = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "units"
        ordering = ["-id"]


class Product(models.Model):
    code = models.CharField(max_length=MAX_CODE_LENGTH, unique=True)
    name = models.CharField(max_length=500)
    description = models.TextField(null=True, blank=True)
    unit_of_measure = models.ForeignKey(
        "Unit",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    image = models.ImageField(upload_to="product_images/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.unit_of_measure:
            return f"{self.name} ({self.unit_of_measure.name})"
        return f"{self.name}"

    class Meta:
        db_table = "products"
        ordering = ["-id"]


class ProductUnit(models.Model):
    product = models.ForeignKey("Product", on_delete=models.CASCADE)
    unit = models.ForeignKey("Unit", on_delete=models.CASCADE)
    conversion_factor = models.FloatField()
    default = models.BooleanField(default=False)

    class Meta:
        db_table = "product_units"


class GeographicLevel(models.Model):
    code = models.CharField(max_length=MAX_CODE_LENGTH, unique=True)
    name = models.CharField(max_length=MAX_NAME_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "geographic_levels"
        ordering = ["-id"]


class GeographicZone(models.Model):
    code = models.CharField(max_length=MAX_CODE_LENGTH, unique=True)
    name = models.CharField(max_length=MAX_NAME_LENGTH)
    iso_code = models.CharField(max_length=MAX_NAME_LENGTH, null=True, blank=True)
    parent = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True)
    geographic_level = models.CharField(choices=ZONE_LEVEL_CHOICES, max_length=3)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "geographic_zones"
        ordering = ["-id"]


class Vendor(models.Model):
    # objects = None
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)
    stock_visible = models.BooleanField(default=True)
    email = models.EmailField()
    phone = models.CharField(max_length=100)
    address = models.CharField(max_length=100)
    geographical_zone = models.ForeignKey(
        "GeographicZone", on_delete=models.SET_NULL, null=True, blank=True
    )
    geographical_level = models.ForeignKey(
        "GeographicLevel", on_delete=models.SET_NULL, null=True, blank=True
    )
    subscription_tier = models.CharField(
        max_length=20, choices=SUBSCRIPTION_TIER_CHOICES, default="FREE"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)



    def __str__(self):
        return f"{self.code} - {self.name} ({self.address})"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        previous = None
        if not is_new:
            previous = Vendor.objects.get(pk=self.pk)
        super().save(*args, **kwargs)

        # Only update users if subscription tier has changed
        if is_new or (
            previous and previous.subscription_tier != self.subscription_tier
        ):
            self.user_set.update(subscription_tier=self.subscription_tier)

    class Meta:
        db_table = "vendors"
        ordering = ["name"]


class User(AbstractUser):
    phone = models.CharField(max_length=20, null=True, blank=True)
    vendor = models.ForeignKey(
        "Vendor", on_delete=models.SET_NULL, null=True, blank=True
    )
    subscription_tier = models.CharField(
        max_length=20, choices=SUBSCRIPTION_TIER_CHOICES, default="FREE"
    )

    class Meta:
        db_table = "users"


class Facility(models.Model):
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=100)
    description = models.TextField()
    geographical_zone = models.ForeignKey(
        "GeographicZone", on_delete=models.SET_NULL, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "facilities"


class FacilityProduct(models.Model):
    facility = models.ForeignKey("Facility", on_delete=models.CASCADE)
    product = models.ForeignKey("Product", on_delete=models.CASCADE)
    period = models.CharField(max_length=100)
    period_date = models.DateField(default=datetime.date.today)
    status = models.CharField(max_length=100, choices=PRODUCT_STATUS_CHOICES)
    soh = models.PositiveIntegerField()
    amc = models.PositiveIntegerField()
    mos = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = "facility_products"


class VendorProduct(models.Model):
    vendor = models.ForeignKey("Vendor", on_delete=models.CASCADE)
    product = models.ForeignKey(
        "Product", on_delete=models.CASCADE, related_name="vendor_products"
    )
    stock_date = models.DateField(default=datetime.date.today)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    status = models.CharField(
        max_length=100, choices=PRODUCT_STATUS_CHOICES, default=STOCK_AVAILABLE
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "vendor_products"


class StockChangeHistory(models.Model):
    vendor_product = models.ForeignKey("VendorProduct", on_delete=models.CASCADE)
    previous_quantity = models.PositiveIntegerField()
    new_quantity = models.PositiveIntegerField()
    changed_by = models.ForeignKey("User", on_delete=models.SET_NULL, null=True)
    change_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "stock_change_history"
        ordering = ["-change_date"]


class Order(models.Model):
    # objects = None
    buyer = models.ForeignKey(
        "User", on_delete=models.CASCADE, related_name="orders_placed"
    )
    seller = models.ForeignKey(
        "Vendor", on_delete=models.CASCADE, related_name="orders_received"
    )
    order_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20, choices=ORDER_STATUS_CHOICES, default="PENDING"
    )
    delivery_date = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # self.items = None

    @property
    def fulfillment_rate(self):
        items = self.items.all()
        if not items:
            return 0
        total_requested = sum(item.quantity_requested for item in items)
        total_fulfilled = sum(item.quantity_fulfilled for item in items)
        return (
            round((total_fulfilled / total_requested) * 100, 2)
            if total_requested
            else 0
        )

    class Meta:
        db_table = "orders"
        ordering = ["-order_date"]


class OrderItem(models.Model):
    # objects = None
    order = models.ForeignKey("Order", on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("Product", on_delete=models.CASCADE)
    quantity_requested = models.PositiveIntegerField()
    quantity_fulfilled = models.PositiveIntegerField(default=0)
    unit = models.ForeignKey("Unit", on_delete=models.SET_NULL, null=True, blank=True)

    @property
    def fulfillment_rate(self):
        if self.quantity_requested == 0:
            return 0
        return round((self.quantity_fulfilled / self.quantity_requested) * 100, 2)

    class Meta:
        db_table = "order_items"
        ordering = ["order"]


class Announcement(models.Model):
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "announcements"
        ordering = ["-created_at"]


class Promotion(models.Model):
    vendor = models.ForeignKey("Vendor", on_delete=models.CASCADE)
    product = models.ForeignKey("Product", on_delete=models.CASCADE)
    promotion_title = models.CharField(max_length=200, null=True, blank=True)
    promotion_description = models.TextField(max_length=1000, null=True, blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "promotions"
        ordering = ["-created_at"]


class StockTransaction(models.Model):
    vendor = models.ForeignKey("Vendor", on_delete=models.CASCADE)
    product = models.ForeignKey("Product", on_delete=models.CASCADE)
    quantity = models.IntegerField()
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    reference_id = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "stock_transactions"
        ordering = ["-created_at"]


class Notification(models.Model):
    user = models.ForeignKey("User", on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    link = models.CharField(max_length=500, null=True, blank=True)
    type = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at"]


# class StockStatus(models.Model):
#     date = models.DateField(null=True)
#     product = models.ForeignKey(
#         "Product",
#         models.CASCADE,
#         related_name="stock_status",
#     )
#     geographic_zone = models.ForeignKey(
#         "GeographicZone", models.CASCADE, related_name="stock_status"
#     )
#     unit_of_measure = models.ForeignKey(
#         "Unit", models.CASCADE, related_name="stock_status_uom", null=True, blank=True
#     )
#     revision_num = models.CharField(max_length=100, null=True, blank=False)
#     quantity = models.BigIntegerField()
#     created_at = models.DateTimeField(auto_now_add=True)
#     updated_at = models.DateTimeField(auto_now=True)

#     class Meta:
#         db_table = "stock_status"
#         ordering = ["-id"]
#         unique_together = (
#             "product",
#             "geographic_zone",
#             "unit_of_measure",
#             "revision_num",
#         )

#     def __str__(self):
#         return self.product.name

# class ApiPaginator(models.Model):
#     code = models.CharField(max_length=MAX_NAME_LENGTH, blank=False)
#     geographic_zone = models.ForeignKey(
#         "GeographicZone",
#         models.CASCADE,
#     )
#     last_fetch_date = models.DateField()

#     class Meta:
#         db_table = "api_paginator"
#         unique_together = (
#             "code",
#             "geographic_zone",
#         )
