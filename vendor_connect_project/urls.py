"""
URL configuration for vendor_connect_project project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from user_management import views as user_views
from vendor_connect_app import views as vendor_views

# TODO : change media to static in production
urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="user_management/login.html"),
        name="login",
    ),
    path("logout/", user_views.user_logout, name="logout"),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="user_management/password_reset_form.html"
        ),
        name="password_reset",
    ),
    path(
        "password-reset-confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="user_management/password_reset_confirm.html"
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="user_management/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "password-reset-complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="user_management/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),
    path("register/", user_views.register, name="register"),
    path("profile/", user_views.user_profile, name="user-profile"),
    path("", include("vendor_connect_app.urls")),
    path(
        "dashboard/",
        vendor_views.vendor_dashboard,
        name="dashboard-view",
    ),
    path('cart/add/', vendor_views.add_to_cart, name='add_to_cart'),
    path('cart/update/', vendor_views.update_cart_item, name='update_cart_item'),
    path('cart/submit/', vendor_views.submit_order, name='submit_order'),
    path('cart/', vendor_views.cart_view, name='cart_view'),
    path('cart/remove/', vendor_views.remove_cart_item, name='remove_cart_item'),
    path('cart/success/', vendor_views.order_success, name='order_success'),
]

print("✅ DEBUGGING IN URLS.PY — ALLOWED_HOSTS:", settings.ALLOWED_HOSTS)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
