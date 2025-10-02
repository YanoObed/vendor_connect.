from django.conf import settings


def settings_processor(request):
    return {"app_name": settings.APP_NAME}


def cart_count(request):
    cart = request.session.get("cart", {})
    return {"cart_count": sum(item["quantity"] for item in cart.values())}
