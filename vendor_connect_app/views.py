import os
from httpx import request
from supabase import create_client
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.core.paginator import Paginator
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.db.models import (
    Prefetch, Sum, Count, F, Value as V, DecimalField, Avg, 
    ExpressionWrapper, DurationField, 
    DateTimeField, Q, IntegerField, Case, When, FloatField
)
from django.db.models.functions import Coalesce, Cast
from django.views.decorators.cache import cache_page
from django.core.cache import cache
from django.views.decorators.csrf import csrf_exempt
from django.core.mail import send_mail
import json
from vendor_connect_app.models import (
    Vendor,
    Promotion,
    Announcement,
    Product,
    VendorProduct,
    Order,
    OrderItem,
    Notification,
    User,
    STOCK_NOT_AVAILABLE,
    STOCK_AVAILABLE,
    ORDER_STATUS_CHOICES
)
from vendor_connect_app.forms import VendorProductForm, PromotionForm
import datetime
from collections import defaultdict
from django.utils.timezone import localtime
from django.conf import settings
import logging
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator


logger = logging.getLogger(__name__)

def get_notification_context(user):
    if user.is_authenticated:
        unread_notification_count = Notification.objects.filter(user=user, is_read=False).count()
        notifications = Notification.objects.filter(user=user).order_by('-created_at')[:5]
    else:
        unread_notification_count = 0
        notifications = []
    return {
        "unread_notification_count": unread_notification_count,
        "notifications": notifications,
    }


def get_cart(request):
    return request.session.get("cart", {})


def save_cart(request, cart):
    request.session["cart"] = cart
    request.session.modified = True


def home(request):
    promotions = Promotion.objects.order_by("-created_at")[:3]
    announcements = Announcement.objects.order_by("-created_at")[:5]
    return render(
        request,
        "vendor_connect_app/index.html",
        {"promotions": promotions, "announcements": announcements or []},
    )

def faq_view(request):
    faqs = [
        ("How do I register?", """To register, follow these steps\n1. Visit https://vendorconnect-ne5d8.ondigitalocean.app/\n2. Click Sign Up, fill your details, and register.\n3. You’ll be redirected to the login screen.\n4. Use your new credentials to log in."""),
        ("How do I reset my password?", """To reset your password:\n1. On the login screen, click 'Forgot Password'\n2. Enter your email and click 'Recover password'\n3. Open the link in your email and set a new password."""),
        ("I can't log in, what should I do?", """- Check your credentials\n- Try 'Forgot Password' option\n- Clear browser cache\n- Try a different browser\n- Still stuck? Email [support@example.com] or call [+255-XXX-XXXXXX]"""),
        ("I uploaded a wrong report, how can I replace it?", """Contact support at [support@example.com] with the subject “Report Replacement Request.” Include the report name and corrected file."""),
        ("Who do I contact if I experience system error", """Email [support@example.com] with error details, screenshot, time, and steps you took. Or call us at [+255-XXX-XXXXXX] during business hours."""),
        ("How do I know I receive a new purchase order?", """Click the notification bell. For full details, go to the Resources tab > Reports."""),
        ("How do I update an order received?", """Go to Reports > click the Status tab > choose from Pending, Received, In Progress, Delivered, or Cancelled."""),
        ("Can I export my transactions and reports?", """Yes, you can export reports in PDF or Excel format from the dashboard."""),
        ("How do I manage my product catalog as a vendor?", """Log in, go to 'Manage Products', and use the tools there to add, edit, or remove items.""")
    ]
    return render(request, "vendor_connect_app/faq.html", {"faqs": faqs})




@login_required
def vendor_dashboard(request):
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_API_KEY = os.getenv("SUPABASE_API_KEY")

    if not SUPABASE_URL or not SUPABASE_API_KEY:
        raise Exception("SUPABASE_URL and SUPABASE_API_KEY must be set in environment variables")
    supabase = create_client(SUPABASE_URL, SUPABASE_API_KEY)

    #FETCH DATA
    # Define the table and the columns you want
    table_name = "vendor_products"
    columns = "id, stock_date, quantity, status, product_id, vendor_id"

    # Step 1: Get the total count of records
    # Use { count: 'exact' } and head=True to get the total count efficiently
    count_response = (
        supabase.table(table_name)
        .select(columns, count="exact")
        .limit(0) # Get no data, just the count
        .execute()
    )
    total_count = count_response.count

    # Initialize a list to hold all your data
    vendor_products = []

    # Define the batch size (e.g., 1000, which is the default limit)
    batch_size = 1000

    # Step 2: Loop to fetch data in batches
    for i in range(0, total_count, batch_size):
        start_index = i
        end_index = i + batch_size - 1
        
        # Fetch the batch using the .range() method
        response = (
            supabase.table(table_name)
            .select(columns)
            .range(start_index, end_index)
            .execute()
        )
        
        # Append the fetched data to your list
        if response.data:
            vendor_products.extend(response.data)

    

        #Normalize all vendor_ids to int
        for vp in vendor_products:
            vp["vendor_id"] = int(vp["vendor_id"])

        products = supabase.table("products").select("id, name").execute().data or []
        product_lookup = {int(p["id"]): p["name"] for p in products}  # normalize product IDs
        product_names = sorted(list(set(p["name"] for p in products)))
        

        vendors = supabase.table("vendors").select("id, name").execute().data or []
        vendor_lookup = {int(v["id"]): v["name"] for v in vendors}  # normalize vendor IDs

        

        vp_pids = {vp.get("product_id") for vp in vendor_products}
        prod_ids = set(product_lookup.keys())
        missing = vp_pids - prod_ids
        

    #SEARCH/FILTER
    vendor_search = request.GET.get("vendor_search", "").strip()
    product_search = request.GET.get("product_search", "").strip()
    date_filter = request.GET.get("date", "").strip()
    selected_product_name = request.GET.get("product_name", "")

    vendor_search_lower = vendor_search.lower()
    product_search_lower = product_search.lower()

    vendor_ids_in_products = {vp["vendor_id"] for vp in vendor_products}
    

    #FILTERED LIST
    filtered_vps = []

    for vp in vendor_products:
        product_name = product_lookup.get(vp.get("product_id"), "Unknown Product")
        vendor_name = vendor_lookup.get(vp.get("vendor_id"), "Unknown Vendor")

        # Apply filters
        if vendor_search and vendor_search_lower not in vendor_name.lower():
            continue
        if product_search and product_search_lower not in product_name.lower():
            continue
        if date_filter and str(vp.get("stock_date")) != date_filter:
            continue

        # Append structured record
        filtered_vps.append({
            "id": vp.get("id"),
            "stock_date": str(vp.get("stock_date")),
            "quantity": vp.get("quantity", 0) or 0,
            "status": vp.get("status"),
            "product_name": product_name,
            "vendor_name": vendor_name,
        })




    # Build current stock (sum of quantities in filtered_vps)
    current_stock = sum(item["quantity"] for item in filtered_vps)

    # Build line chart: aggregate quantity per stock_date (sorted)
    date_to_qty = {}
    for item in filtered_vps:
        d = item["stock_date"] or ""
        date_to_qty[d] = date_to_qty.get(d, 0) + item["quantity"]
    # Sort dates (assuming ISO-like dates, otherwise you'll need proper parsing)
    sorted_dates = sorted(date_to_qty.keys())
    line_chart_labels = sorted_dates[-6:]  # last 6 dates
    line_chart_values = [date_to_qty[d] for d in line_chart_labels]

        # Aggregate quantities per vendor (only those with data)
    vendor_totals = {}
    for item in filtered_vps:
        v = item["vendor_name"]
        vendor_totals[v] = vendor_totals.get(v, 0) + item["quantity"]

    # Keep only vendors with > 0, sort by quantity, take top 7
    sorted_vendor_totals = sorted(
        ((v, q) for v, q in vendor_totals.items() if q > 0),
        key=lambda x: x[1],
        reverse=True
    )[:7]

    vendor_chart_labels = [v for v, _ in sorted_vendor_totals]
    vendor_chart_values = [q for _, q in sorted_vendor_totals]


    # --- Product chart ---
    # Aggregate quantities per product (only those with data)
    product_totals = {}
    for item in filtered_vps:
        p = item["product_name"]
        product_totals[p] = product_totals.get(p, 0) + item["quantity"]

    # Keep only products with > 0, sort by quantity, take top 7
    sorted_product_totals = sorted(
        ((p, q) for p, q in product_totals.items() if q > 0),
        key=lambda x: x[1],
        reverse=True
    )[:7]

    product_chart_labels = [p for p, _ in sorted_product_totals]
    product_chart_values = [q for _, q in sorted_product_totals]

    # Chart-ready dictionary (optional)
    product_chart_data = dict(sorted_product_totals)

# Prepare lists for template
    # line_chart_labels = [item["date"] for item in line_chart_data]
    # line_chart_values = [item["quantity"] for item in line_chart_data]
    # vendor_chart_labels = list(vendor_chart_data.keys())
    # vendor_chart_values = list(vendor_chart_data.values())
    # product_chart_labels =  list(product_chart_data.keys())
    # product_chart_values = list(product_chart_data.values())

    # for the notifications
    if request.user.is_authenticated:
        unread_notification_count = Notification.objects.filter(user=request.user, is_read=False).count()
        notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
    else:
        unread_notification_count = 0
        notifications = []

    # --- PAGINATION ---
    page_number = request.GET.get("page", 1)
    paginator = Paginator(filtered_vps, 10)
    page_obj = paginator.get_page(page_number)

    # notifications
    notification_ctx = get_notification_context(request.user)

    context = {
        "table_rows": page_obj.object_list,
        "page_obj": page_obj,
        "line_chart_labels": line_chart_labels,
        "line_chart_values": line_chart_values,
        "vendor_chart_labels": vendor_chart_labels,
        "vendor_chart_values": vendor_chart_values,
        "product_chart_labels": product_chart_labels,
        "product_chart_values": product_chart_values,
        "vendor_search": vendor_search,
        "product_search": product_search,
        "product_names": product_names,
        "selected_product_name": selected_product_name,
        "current_stock": current_stock,
        "unread_notification_count": unread_notification_count,
        "notifications": notifications
    }

    # AJAX / XHR response: return JSON for front-end to update
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "table_rows": list(page_obj.object_list),
            "line_chart_labels": line_chart_labels,
            "line_chart_values": line_chart_values,
            "vendor_chart_labels": vendor_chart_labels,
            "vendor_chart_values": vendor_chart_values,
            "product_chart_labels": product_chart_labels,
            "product_chart_values": product_chart_values,
            "current_stock": current_stock,
            "date_filter": date_filter,
        })

    return render(request, "vendor_connect_app/vendors/vendor-dashboard.html", context)



   # @login_required
# def vendor_dashboard(request):
#     return render(request, "vendor_connect_app/vendors/vendor-dashboard.html")


from django.db.models import Count, Sum


@login_required
def product_list_view(request):
    view_type = request.GET.get("view", "cards")
    vendor_id = request.GET.get("vendor")
    carousel = request.GET.get("carousel")  # 'scarce', 'new', or None
    search_term = request.GET.get("search", "").strip()
    page_number = request.GET.get("page", 1)

     # --- Cache the base product queryset (excluding filters) ---
    base_cache_key = "products_base_qs"
    products_qs = cache.get(base_cache_key)

    if products_qs is None:
        products_qs = (
            Product.objects
            .select_related("unit_of_measure")
            .prefetch_related("vendor_products__vendor")
            .only("id", "name", "description", "created_at", "image", "code", "unit_of_measure")
            .order_by("name")
        )
        cache.set(base_cache_key, products_qs, timeout=3600)  # cache for 1 hour

    #skipping empty products for unauthenticated users
    if not request.user.is_authenticated:
        products_qs = products_qs.filter(vendor_products__isnull=False)

    #applying filters
    if vendor_id:
        products_qs = products_qs.filter(vendor_products__vendor__id=vendor_id)
    if search_term:
        products_qs = products_qs.filter(name__icontains=search_term)


     # --- Carousels ---
    # Scarce products: fewest vendors, lowest quantity
    scarce_products_key = f"scarce_products_{vendor_id or 'all'}_{search_term or 'all'}"
    scarce_products = cache.get(scarce_products_key)
    if scarce_products is None:
        scarce_products = (
            products_qs
            .annotate(
                vendor_count=Count('vendor_products__vendor', distinct=True),
                total_quantity=Sum('vendor_products__quantity')
            )
            .order_by("vendor_count", "total_quantity", "name")[:20]
        )
        cache.set(scarce_products_key, scarce_products, timeout=3600)

    #most recent creations
    new_products_key = f"new_products_{vendor_id or 'all'}_{search_term or 'all'}"
    new_products = cache.get(new_products_key)
    if new_products is None:
        new_products = (
            products_qs
            .annotate(vendor_count=Count("vendor_products__vendor", distinct=True))
            .filter(vendor_count__gt=0)
            .order_by("-created_at", "name")[:20]
        )
        cache.set(new_products_key, new_products, timeout=3600)

    if carousel == "scarce":
        main_products = scarce_products
    elif carousel == "new":
        main_products = new_products
    else:
        main_products = products_qs.order_by("name")

    paginator = Paginator(main_products, 20)
    page_obj = paginator.get_page(page_number)

    # Cache key for vendors list
    vendors_cache_key = 'all_vendors'
    vendors = cache.get(vendors_cache_key)
    if vendors is None:
        vendors = list(Vendor.objects.all())
        cache.set(vendors_cache_key, vendors, 3600)  # Cache for 1 hour

   

    context = {
        "products": page_obj,
        "vendors": vendors,
        "view_type": view_type,
        "scarce_products": scarce_products,
        "new_products": new_products,
        "carousel": carousel,
        "search_term": search_term,
        **get_notification_context(request.user)
    }

    template = (
        "vendor_connect_app/products/cards.html"
        if view_type == "cards"
        else "vendor_connect_app/products/table.html"
    )
    return render(request, template, context)


from django.core.paginator import Paginator


@login_required
def vendors_list(request):
    vendors = Vendor.objects.all()
    # for the notifications
    if request.user.is_authenticated:
        unread_notification_count = Notification.objects.filter(user=request.user, is_read=False).count()
        notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
    else:
        unread_notification_count = 0
        notifications = []
    paginator = Paginator(vendors, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    context = {
        "vendors": page_obj.object_list,
        "page_obj": page_obj,
        "unread_notification_count": unread_notification_count,
        "notifications": notifications,
    }
    return render(request, "vendor_connect_app/vendors/list.html", context)


@login_required
def vendor_product_list(request):
    vendor = request.user.vendor
    if not vendor:
        return redirect("vendor-dashboard")

    vendor_products = VendorProduct.objects.filter(vendor=vendor).select_related(
        "product"
    )
    # for the notifications
    if request.user.is_authenticated:
        unread_notification_count = Notification.objects.filter(user=request.user, is_read=False).count()
        notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
    else:
        unread_notification_count = 0
        notifications = []
    paginator = Paginator(vendor_products, 25)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    return render(
        request,
        "vendor_connect_app/vendors/vendor_product_list.html",
        {
            "page_obj": page_obj,
            "vendor_products": page_obj.object_list,
            "unread_notification_count": unread_notification_count,
            "notifications": notifications,
        },
    )


@login_required
def vendor_product_create(request):
    vendor = request.user.vendor
    if not vendor:
        return redirect("vendor-dashboard")

    if request.method == "POST":
        vp_form = VendorProductForm(request.POST, request.FILES)
        promo_form = PromotionForm(request.POST)

        # Always validate the product form
        if vp_form.is_valid():
            vendor_product = vp_form.save(commit=False)
            vendor_product.vendor = vendor
            vendor_product.save()

            promo_title = promo_form.data.get('promotion_title')
            promo_desc = promo_form.data.get('promotion_description')

            # Only validate and save promotion if at least one field is filled
            if promo_title or promo_desc:
                if promo_form.is_valid():
                    promotion = promo_form.save(commit=False)
                    promotion.vendor = vendor
                    promotion.product = vendor_product.product
                    if not promotion.start_date:
                        promotion.start_date = datetime.date.today()
                    if not promotion.end_date:
                        promotion.end_date = promotion.start_date + datetime.timedelta(days=30)
                    promotion.save()
                else:
                    # If promo_form is not valid, show errors
                    return render(
                        request,
                        "vendor_connect_app/vendors/vendor_product_form.html",
                        {"vp_form": vp_form, "promo_form": promo_form, "action": "Add"},
                    )

            stock_out = request.POST.get('stock_out') == 'on'
            if stock_out:
                vendor_product.quantity = 0
                vendor_product.status = STOCK_NOT_AVAILABLE
            else:
                vendor_product.status = STOCK_AVAILABLE

            return redirect("vendor_product_list")
        else:
            print("VP Form errors:", vp_form.errors)
            print("Promo Form errors:", promo_form.errors)
    else:
        vp_form = VendorProductForm()
        promo_form = PromotionForm()
    
    context = {
        "vp_form": vp_form,
        "promo_form": promo_form,
        "action": "Add",
        **get_notification_context(request.user),
    }

    return render( request,"vendor_connect_app/vendors/vendor_product_form.html", context)


@login_required
def vendor_product_edit(request, pk):
    vendor = request.user.vendor
    if not vendor:
        return redirect("vendor-dashboard")
    vendor_product = get_object_or_404(VendorProduct, pk=pk, vendor=vendor)
    promotion = Promotion.objects.filter(product=vendor_product.product).first()

    if request.method == "POST":
        vp_form = VendorProductForm(
            request.POST, request.FILES, instance=vendor_product
        )
        promo_form = PromotionForm(request.POST, instance=promotion)

        # Always validate the product form
        if vp_form.is_valid():
            vp_form.save()

            promo_title = promo_form.data.get('promotion_title')
            promo_desc = promo_form.data.get('promotion_description')

            # Only validate and save promotion if at least one field is filled
            if promo_title or promo_desc:
                if promo_form.is_valid():
                    promo = promo_form.save(commit=False)
                    promo.vendor = vendor
                    promo.product = vendor_product.product
                    if not promo.start_date:
                        promo.start_date = datetime.date.today()
                    if not promo.end_date:
                        promo.end_date = promo.start_date + datetime.timedelta(days=30)
                    promo.save()
                else:
                    # If promo_form is not valid, show errors
                    return render(
                        request,
                        "vendor_connect_app/vendors/vendor_product_form.html",
                        {"vp_form": vp_form, "promo_form": promo_form, "action": "Edit"},
                    )

            stock_out = request.POST.get('stock_out') == 'on'
            if stock_out:
                vendor_product.quantity = 0
                vendor_product.status = STOCK_NOT_AVAILABLE
            else:
                vendor_product.status = STOCK_AVAILABLE

            return redirect("vendor-product-list")
        else:
            print("VP Form errors:", vp_form.errors)
            print("Promo Form errors:", promo_form.errors)
    else:
        vp_form = VendorProductForm(instance=vendor_product)
        promo_form = PromotionForm(instance=promotion)

    context = {
        "vp_form": vp_form,
        "promo_form": promo_form,
        "action": "Edit",
        **get_notification_context(request.user),
    }

    return render(request, "vendor_connect_app/vendors/vendor_product_form.html", context)


@login_required
def add_to_cart(request):
    if request.method == "POST":
        product_id = request.POST.get("product_id")
        vendor_product_id = request.POST.get("vendor_product_id")
        quantity = int(request.POST.get("quantity", 1))

        cart = get_cart(request)
        # using vendor_product_id to allow same product from different vendors
        key = str(vendor_product_id)
        if key in cart:
            cart[key]["quantity"] += quantity
        else:
            cart[key] = {
                "product_id": product_id,
                "vendor_product_id": vendor_product_id,
                "quantity": quantity,
            }
        save_cart(request, cart)
        return JsonResponse({"success": True, "cart_count": sum(item["quantity"] for item in cart.values())})
    return JsonResponse({"success": False}, status=400)


@login_required
def update_cart_item(request):
    if request.method == "POST":
        vendor_product_id = request.POST.get("vendor_product_id")
        quantity = int(request.POST.get("quantity", 1))
        cart = get_cart(request)
        key = str(vendor_product_id)
        if key in cart:
            if quantity > 0:
                cart[key]["quantity"] = quantity
            else:
                del cart[key]
            save_cart(request, cart)
            return JsonResponse({"success": True, "cart_count": sum(item["quantity"] for item in cart.values())})
    return JsonResponse({"success": False}, status=400)


@login_required
def cart_view(request):
    if request.GET.get('clear') == '1':
        save_cart(request, {})
        return redirect('cart_view')
    cart = get_cart(request)
    vendor_product_ids = [item["vendor_product_id"] for item in cart.values()]
    vendor_products = VendorProduct.objects.filter(id__in=vendor_product_ids).select_related("vendor", "product")
    vendor_product_map = {str(vp.id): vp for vp in vendor_products}
    

    cart_items = []
    total = 0
    for item in cart.values():
        vp = vendor_product_map.get(str(item["vendor_product_id"]))
        if vp:
            price = vp.price if vp.price is not None else 0
            subtotal = price * item["quantity"]
            total += subtotal
            cart_items.append({
                "vendor_product": vp,
                "quantity": item["quantity"],
                "subtotal": subtotal,
            })

    context = {
        'cart_items': cart_items,
        'total': total,
        **get_notification_context(request.user),
    }

    return render(request, "vendor_connect_app/orders/order_view.html", context)

@require_POST
@login_required
def remove_cart_item(request):
    try:
        data = json.loads(request.body)
        vendor_product_id = str(data.get("vendor_product_id"))
        print("REMOVE VIEW TRIGGERED")

        cart = request.session.get("cart", {})
        print("Current Cart:", cart)
        print("Vendor Product ID to Remove:", vendor_product_id)
        print("Cart Keys:", list(cart.keys()))

        if vendor_product_id in cart:
            del cart[vendor_product_id]
            request.session["cart"] = cart
            return JsonResponse({"success": True, "message": "Item removed from cart."})
        else:
            return JsonResponse({"success": False, "message": "Item not found in cart."})
    except Exception as e:
        return JsonResponse({"success": False, "message": str(e)})



@login_required
def submit_order(request):
    if request.method == "POST":
        cart = get_cart(request)
        if not cart:
            return redirect('cart_view')

        # Group items by vendor (if you want one order per vendor)
        vendor_items = {}
        for item in cart.values():
            vp = VendorProduct.objects.get(id=item['vendor_product_id'])
            vendor_id = vp.vendor.id
            if vendor_id not in vendor_items:
                vendor_items[vendor_id] = []
            vendor_items[vendor_id].append((vp, item['quantity']))

        # Create an order for each vendor
        for vendor_id, items in vendor_items.items():
            order = Order.objects.create(
                buyer=request.user,
                seller_id=vendor_id,
                status="PENDING"
            )
            for vp, quantity in items:
                OrderItem.objects.create(
                    order=order,
                    product=vp.product,
                    quantity_requested=quantity,
                    unit=vp.product.unit_of_measure
                )

            # creating a notification for the vendor's users
            vendor_users = User.objects.filter(vendor_id=vendor_id)
            for user in vendor_users:
                Notification.objects.create(
                    user=user,
                    title="New Order Received",
                    message=f"You have received a new order #{order.id}.",
                    type="NEW_ORDER",
                    link=reverse('vendor-reports'),
                    is_read=False,
                )
        # Clear cart after submission
        save_cart(request, {})
        return redirect('order_success')  # Create this template/view or redirect as needed

    return redirect('cart_view')


@login_required
def order_success(request):
    context = get_notification_context(request.user)
    return render(request, "vendor_connect_app/orders/order_success.html", context)


@login_required
def vendor_reports(request):
    vendor = getattr(request.user, 'vendor', None)
    if not vendor:
        return redirect('vendor-dashboard')
    
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    # for the notifications
    if request.user.is_authenticated:
        unread_notification_count = Notification.objects.filter(user=request.user, is_read=False).count()
        notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
    else:
        unread_notification_count = 0
        notifications = []

    # --- KPI DATA ---
    orders = (
        Order.objects
        .filter(seller=vendor)
        .select_related('buyer')
    )

    kpi_data = (
        orders
        .values('buyer__id', 'buyer__username', 'buyer__first_name', 'buyer__last_name')
        .annotate(
            received=Count('id'),
            fulfilled=Count('id', filter=Q(status="DELIVERED")),
            fulfillment_rate=ExpressionWrapper(
                100 * Count('id', filter=Q(status="DELIVERED")) / Cast(Count('id'), FloatField()),
                output_field=FloatField()
            ),
            avg_lead_time=Avg(
                ExpressionWrapper(
                    F('delivery_date') - F('order_date'),
                    output_field=DurationField()
                ),
                filter=Q(status="DELIVERED")
            )
        )
    )

    kpi_table = []
    for row in kpi_data:
        client_name = f"{row['buyer__first_name']} {row['buyer__last_name']}".strip() or row['buyer__username']
        # Convert avg_lead_time to days (if not None)
        avg_lead_time_days = row['avg_lead_time'].days if row['avg_lead_time'] else None
        kpi_table.append({
            'client': client_name,
            'received': row['received'],
            'fulfilled': row['fulfilled'],
            'fulfillment_rate': round(row['fulfillment_rate'], 1) if row['fulfillment_rate'] is not None else 0,
            'avg_lead_time': avg_lead_time_days,
        })

    # All order items for this vendor
    order_items = (
        OrderItem.objects
        .filter(order__seller=vendor)
        .select_related('order', 'product', 'order__buyer')
        .order_by('-order__order_date')
    )

    # For "Orders" tab: flatten to one row per order item
    orders_data = []
    for item in order_items:
        orders_data.append({
            'order_number': item.order.id,
            'client': item.order.buyer.get_full_name() or item.order.buyer.username,
            'product': item.product.name,
            'quantity': item.quantity_requested,
            'price': item.product.vendor_products.filter(
                vendor=vendor).first().price if item.product.vendor_products.filter(vendor=vendor).exists() else 0,
            'value': (item.product.vendor_products.filter(
                vendor=vendor).first().price or 0) * item.quantity_requested if item.product.vendor_products.filter(
                vendor=vendor).exists() else 0,
            'date': item.order.order_date,
            'status': item.order.status,
        })

    # For "Agg Orders" tab: aggregate by client
    agg_orders = (
        order_items
        .values('order__buyer__id', 'order__buyer__username', 'order__buyer__first_name', 'order__buyer__last_name')
        .annotate(
            total_orders=Count('order', distinct=True),
            total_products=Count('product', distinct=True),
            total_value=Coalesce(
                Sum(
                    F('quantity_requested') *
                    Coalesce(F('product__vendor_products__price'), V(0)),
                    output_field=DecimalField()
                ),
                V(0),
                output_field=DecimalField()
            )
        )
    )

    agg_orders_data = []
    for row in agg_orders:
        client_name = f"{row['order__buyer__first_name']} {row['order__buyer__last_name']}".strip() or row[
            'order__buyer__username']
        agg_orders_data.append({
            'client': client_name,
            'total_orders': row['total_orders'],
            'total_products': row['total_products'],
            'total_value': row['total_value'],
        })

    kpi_page_number = request.GET.get('kpi_page')
    orders_page_number = request.GET.get('orders_page')
    agg_orders_page_number = request.GET.get('agg_orders_page')

    kpi_paginator = Paginator(kpi_table, 10)
    orders_paginator = Paginator(orders_data, 10)
    agg_orders_paginator = Paginator(agg_orders_data, 10)

    context = {
        'kpi_page': kpi_paginator.get_page(kpi_page_number),
        'orders_page': orders_paginator.get_page(orders_page_number),
        'agg_orders_page': agg_orders_paginator.get_page(agg_orders_page_number),
        'orders_data': orders_data,
        'agg_orders_data': agg_orders_data,
        'kpi_table': kpi_table,
        'ORDER_STATUS_CHOICES': ORDER_STATUS_CHOICES,
        'unread_notification_count': unread_notification_count,
        'notifications': notifications,
    }

    return render(request, "vendor_connect_app/reports/vendor_report.html", context)


@login_required
def vendor_chart_data(request) -> JsonResponse:
    vendor = request.user.vendor
    if not vendor:
        return JsonResponse({'line': {}, 'pie': {}})

    # Order value over time
    orders = (
        Order.objects
        .filter(seller=vendor)
        .prefetch_related("items__product")
    )
    

    value_by_month = defaultdict(float)
    total_orders = 0
    delivered_orders = 0

    for order in orders:
        month_label = localtime(order.order_date).strftime("%b-%Y")
        value = sum(
            item.quantity_requested * (item.product.vendor_products.filter(vendor=vendor).first().price or 0)
            for item in order.items.all()
        )
        value_by_month[month_label] += value
        total_orders += 1
        if order.status == "DELIVERED":
            delivered_orders += 1

    # Format for chart.js
    months_sorted = sorted(value_by_month.items(), key=lambda x: datetime.datetime.strptime(x[0], "%b-%Y"))
    line_labels = [month for month, _ in months_sorted]
    line_values = [round(val, 2) for _, val in months_sorted]

    # Pie chart for fulfillment rate
    delivered = delivered_orders
    not_delivered = total_orders - delivered_orders

    pie_data = {
        "labels": ["Delivered", "Other"],
        "values": [delivered, not_delivered],
    }


    return JsonResponse({
        "line": {
            "labels": line_labels,
            "values": line_values
        },
        "pie": pie_data
    })


# @csrf_exempt
# @login_required
# def update_order_status(request, order_id):
#     if request.method == "POST":
#         try:
#             data = json.loads(request.body)
#             new_status = data.get("status")
#             logger.info(f"Updating order {order_id} status to {new_status}")

#             order = Order.objects.get(id=order_id, seller=request.user.vendor)
#             order.status = new_status
#             order.save()
#             logger.info(f"Order {order_id} status updated successfully")

#             Notification.objects.create(
#                 user=order.buyer,
#                 title="Order Update",
#                 message=f"Your order #{order.id} status was updated to {new_status}.",
#                 type="ORDER_UPDATE",
#                 link=reverse('my-orders'),  # Create this view/template
#                 is_read=False
#             )

#             # Prepare the success message
#             success_message = f"Order #{order.id} status updated to {new_status}"

#             buyer_email = order.buyer.email
#             logger.info(f"Attempting to send email to {buyer_email}")

#             try:
#                 # Create a more detailed email message
#                 message = f"""
#                 Dear {order.buyer.get_full_name() or order.buyer.username},

#                 Your order #{order.id} status has been updated to: {new_status}

#                 Order Details:
#                 - Order Number: {order.id}
#                 - New Status: {new_status}
#                 - Date Updated: {localtime().strftime('%Y-%m-%d %H:%M:%S')}

#                 Thank you for using VendorConnect.

#                 Best regards,
#                 {request.user.vendor.name}
#                 """

#                 logger.info(f"Email settings - From: {settings.EMAIL_HOST_USER}, To: {buyer_email}")
#                 logger.info(f"Email subject: Order #{order.id} Status Update: {new_status}")

#                 send_mail(
#                     subject=f"Order #{order.id} Status Update: {new_status}",
#                     message=message,
#                     from_email=settings.EMAIL_HOST_USER,
#                     recipient_list=[buyer_email],
#                     fail_silently=False,
#                 )
#                 logger.info("Email sent successfully")
#                 return JsonResponse({
#                     "success": True,
#                     "message": f"{success_message} and email sent successfully"
#                 })
#             except Exception as e:
#                 logger.error(f"Email sending failed: {str(e)}")
#                 logger.error(
#                     f"Email settings: HOST={settings.EMAIL_HOST}, PORT={settings.EMAIL_PORT}, USER={settings.EMAIL_HOST_USER}")
#                 # Still return success for the status update, but mention email failed
#                 return JsonResponse({
#                     "success": True,
#                     "message": f"{success_message} (Email could not be sent)",
#                     "error": str(e)
#                 })
#         except Exception as e:
#             logger.error(f"Order status update failed: {str(e)}")
#             return JsonResponse({"success": False, "error": str(e)})
#     return JsonResponse({"success": False}, status=405)


@csrf_exempt
@login_required
def update_order_status(request, order_id):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            new_status = data.get("status")
            order = Order.objects.get(id=order_id, seller=request.user.vendor)
            order.status = new_status
            order.save()

            # Notify buyer
            Notification.objects.create(
                user=order.buyer,
                title="Order Update",
                message=f"Your order #{order.id} status was updated to {new_status}.",
                type="ORDER_UPDATE",
                link=reverse('vendor-orders'),
                is_read=False
            )

            # Notify seller (if needed)
            return JsonResponse({
                "success": True,
                "message": f"Order #{order.id} status updated to {new_status}. Buyer has been notified."
            })

        except Exception as e:
            return JsonResponse({
                "success": False,
                "error": str(e)
            }, status=400)

    return JsonResponse({"success": False}, status=405)

@login_required
def my_orders_view(request):
    # Fetch all buyer's orders
    orders = Order.objects.filter(buyer=request.user).select_related("seller").prefetch_related("items").order_by("-order_date")

    # Filtering by status
    status_filter = request.GET.get("status")
    if status_filter:
        orders = orders.filter(status=status_filter)

    # Paginate with 5 orders per page
    paginator = Paginator(orders, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Steps for timeline
    steps = ["PENDING", "RECEIVED", "IN_PROGRESS", "DELIVERED", "CANCELLED"]

    context = {
        "orders": page_obj,
        "steps": steps,
        "selected_status": status_filter,
        "page_obj": page_obj,
        **get_notification_context(request.user),
    }

    return render(request, "vendor_connect_app/orders/my_orders.html", context)


