from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="vendor-connect-home"),
    path("products/", views.vendor_product_list, name="product-list"),

    path("vendors/", views.vendors_list, name="vendor-list"),
    path("vendors/products/", views.vendor_product_list, name="vendor-product-list"),
    path(
        "vendors/products/add/", views.vendor_product_create, name="vendor-product-add"
    ),
    path(
        "vendors/products/<int:pk>/edit/",
        views.vendor_product_edit,
        name="vendor-product-edit",
    ),
    path("vendors/dashboard/", views.vendor_dashboard, name="vendor-dashboard"),
    path("vendors/orders", views.my_orders_view, name="vendor-orders"),
    path('vendor/reports/', views.vendor_reports, name='vendor-reports'),
    path("vendors/chart-data/", views.vendor_chart_data, name="vendor_chart_data"),
    path("orders/<int:order_id>/update-status/", views.update_order_status, name="update_order_status"),
    path("faq/", views.faq_view, name="faq"),
]
