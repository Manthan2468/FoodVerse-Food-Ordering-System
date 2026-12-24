"""Views for cart management, checkout, Razorpay payments, orders, and addresses."""

import json
import logging
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache

from .forms import DeliveryAddressForm
from .models import Cart, CartItem, DeliveryAddress, Order
from .services import (
    build_cart_summary,
    build_items_snapshot,
    can_cancel_order,
    clear_user_cart_and_payment_session,
    create_order_from_cart,
    create_razorpay_order,
    get_orders_with_review_flags,
    is_razorpay_test_mode,
    set_default_address,
    verify_razorpay_signature,
)


logger = logging.getLogger(__name__)


def user_check(request):
    """Redirect unauthenticated visitors to the login page."""
    if not request.user.is_authenticated:
        return redirect("login")
    return None


def cart_summery(request):
    """Backwards-compatible wrapper around ``services.build_cart_summary``."""
    return build_cart_summary(request.user)


@never_cache
def cart_page(request):
    """Render the shopping cart summary page."""
    if not request.user.is_authenticated:
        return redirect("login")
    context = build_cart_summary(request.user)
    context["page"] = "Cart"
    return render(request, "cart.html", context)


def increase_quantity(request, id):
    """Increment the quantity of a cart item owned by the current user."""
    if request.user.is_authenticated:
        cart_item = get_object_or_404(CartItem, id=id, cart__user=request.user)
        cart_item.quantity += 1
        cart_item.save(update_fields=["quantity"])
    return redirect("cart_page")


def decrease_quantity(request, id):
    """Decrement a cart item's quantity, removing it once it reaches zero."""
    if request.user.is_authenticated:
        cart_item = get_object_or_404(CartItem, id=id, cart__user=request.user)
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save(update_fields=["quantity"])
        else:
            cart_item.delete()
    return redirect("cart_page")


def remove_item(request, id):
    """Remove a single line item from the current user's cart."""
    if request.user.is_authenticated:
        cart_item = get_object_or_404(CartItem, id=id, cart__user=request.user)
        cart_item.delete()
    return redirect("cart_page")


@never_cache
def checkout(request):
    """Render checkout summary with the user's default delivery address."""
    if not request.user.is_authenticated:
        return redirect("login")
    context = build_cart_summary(request.user)
    if not context["cart_items"].exists():
        messages.info(request, "Your cart is empty. Add items before checking out.")
        return redirect("cart_page")
    context["page"] = "Checkout"
    context["address"] = DeliveryAddress.objects.filter(
        user=request.user,
        is_default=True,
    ).first()
    return render(request, "checkout.html", context)


@never_cache
def place_order(request):
    """Create a COD order immediately or initiate a Razorpay online payment."""
    if not request.user.is_authenticated:
        return redirect("login")
    if request.method != "POST":
        return redirect("cart_page")

    user = request.user
    payment_method = request.POST.get("payment", "COD").upper()
    cart, _ = Cart.objects.get_or_create(user=user)
    cart_items = list(CartItem.objects.filter(cart=cart).select_related("product__restaurant"))

    if not cart_items:
        messages.info(request, "Your cart is empty. Add items before placing an order.")
        return redirect("cart_page")

    address = DeliveryAddress.objects.filter(user=user, is_default=True).first()
    if not address:
        messages.warning(
            request,
            "Please select or add a delivery address before placing your order.",
        )
        return redirect("change_address")

    cart_data = build_cart_summary(user)
    grand_total = cart_data["grand_total"].quantize(Decimal("0.01"))
    delivery_fee = Decimal(str(cart_data["delivery_charges"])).quantize(Decimal("0.01"))
    restaurant = cart_items[0].product.restaurant

    if payment_method == "COD":
        order = create_order_from_cart(
            user=user,
            restaurant_id=restaurant.id,
            address=address,
            cart_items=cart_items,
            total_amount=grand_total,
            delivery_fee=delivery_fee,
            payment_method="COD",
            is_paid=False,
        )
        clear_user_cart_and_payment_session(request)
        messages.success(
            request,
            f"Order #{order.id} placed successfully with Cash On Delivery!",
        )
        return redirect("order_success", id=order.id)

    amount_paise = int((grand_total * 100).quantize(Decimal("1")))
    test_mode = is_razorpay_test_mode()
    razorpay_fallback = False
    razorpay_error = ""
    receipt = f"fv_{user.id}_{amount_paise}"

    try:
        payment = create_razorpay_order(amount_paise, receipt)
    except Exception as exc:
        logger.exception("Razorpay order creation failed for user %s", user.id)
        if not test_mode:
            messages.error(request, "Unable to initiate online payment right now. Please try again.")
            return redirect("checkout")
        razorpay_fallback = True
        razorpay_error = str(exc)
        payment = {
            "id": f"order_TEST_{user.id}_{amount_paise}",
            "amount": amount_paise,
            "currency": "INR",
        }

    items_snapshot = build_items_snapshot(cart_items)
    request.session["pending_online_order"] = {
        "user_id": user.id,
        "restaurant_id": restaurant.id,
        "address_id": address.id,
        "subtotal": str(cart_data["subtotal"].quantize(Decimal("0.01"))),
        "delivery_charges": str(delivery_fee),
        "tax": str(cart_data["tax"].quantize(Decimal("0.01"))),
        "grand_total": str(grand_total),
        "amount_paise": amount_paise,
        "razorpay_order_id": payment["id"],
        "razorpay_fallback": razorpay_fallback,
        "items": items_snapshot,
    }
    request.session["razorpay_order_id"] = payment["id"]

    return render(
        request,
        "razorpay_payment.html",
        {
            "page": "Complete Payment",
            "payment": payment,
            "razorpay_key": settings.RAZORPAY_KEY_ID,
            "amount": grand_total,
            "subtotal": cart_data["subtotal"],
            "delivery_charges": delivery_fee,
            "tax": cart_data["tax"],
            "items_snapshot": items_snapshot,
            "restaurant": restaurant,
            "address": address,
            "is_test_mode": test_mode,
            "razorpay_fallback": razorpay_fallback,
            "razorpay_error": razorpay_error,
        },
    )


def verify_payment(request):
    """Verify Razorpay payment signature and persist the online order atomically."""
    if not request.user.is_authenticated:
        return JsonResponse({"status": "failed", "error": "Authentication required"}, status=401)
    if request.method != "POST":
        return JsonResponse({"status": "failed", "error": "Invalid request method"}, status=405)

    try:
        data = json.loads(request.body)
    except (ValueError, TypeError):
        return JsonResponse({"status": "failed", "error": "Invalid JSON payload"}, status=400)

    pending = request.session.get("pending_online_order")
    if not pending or pending.get("user_id") != request.user.id:
        return JsonResponse(
            {
                "status": "failed",
                "error": "No pending online payment found. Please try checkout again.",
            },
            status=400,
        )

    test_mode = is_razorpay_test_mode()
    if data.get("test_mode") and test_mode and pending.get("razorpay_fallback"):
        verified = True
    else:
        rzp_order_id = data.get("razorpay_order_id", "")
        if not rzp_order_id or rzp_order_id != pending.get("razorpay_order_id"):
            return JsonResponse(
                {
                    "status": "failed",
                    "error": "Order reference mismatch. Payment not verified.",
                },
                status=400,
            )
        try:
            verified = verify_razorpay_signature(
                rzp_order_id,
                data.get("razorpay_payment_id", ""),
                data.get("razorpay_signature", ""),
            )
        except Exception as exc:
            logger.exception("Razorpay signature verification failed for user %s", request.user.id)
            return JsonResponse({"status": "failed", "error": str(exc)}, status=400)

    if not verified:
        return JsonResponse(
            {"status": "failed", "error": "Payment signature verification failed."},
            status=400,
        )

    try:
        address = DeliveryAddress.objects.get(id=pending["address_id"], user=request.user)
    except DeliveryAddress.DoesNotExist:
        return JsonResponse(
            {"status": "failed", "error": "Delivery address no longer exists."},
            status=400,
        )

    cart_items = list(CartItem.objects.filter(cart__user=request.user).select_related("product__restaurant"))
    if not cart_items:
        return JsonResponse({"status": "failed", "error": "Your cart is already empty."}, status=400)

    restaurant_id = pending.get("restaurant_id") or cart_items[0].product.restaurant_id
    order = create_order_from_cart(
        user=request.user,
        restaurant_id=restaurant_id,
        address=address,
        cart_items=cart_items,
        total_amount=Decimal(pending["grand_total"]),
        delivery_fee=Decimal(pending["delivery_charges"]),
        payment_method="Online",
        is_paid=True,
    )
    clear_user_cart_and_payment_session(request)
    messages.success(request, f"Payment successful! Order #{order.id} has been placed.")
    return JsonResponse({"status": "success", "order_id": order.id})


def order_success(request, id):
    """Display confirmation for a newly placed order owned by the current user."""
    if not request.user.is_authenticated:
        return redirect("login")
    order = get_object_or_404(Order, id=id, user=request.user)
    clear_user_cart_and_payment_session(request)
    return render(
        request,
        "order_success.html",
        {
            "page": "Order Success",
            "order": order,
        },
    )


def my_orders(request):
    """List the current user's orders with active orders sorted before cancelled."""
    if not request.user.is_authenticated:
        return redirect("login")
    return render(
        request,
        "my_orders.html",
        {
            "page": "My Orders",
            "orders": get_orders_with_review_flags(request.user),
        },
    )


def change_address(request):
    """List saved delivery addresses ordered with the default address first."""
    if not request.user.is_authenticated:
        return redirect("login")
    addresses = DeliveryAddress.objects.filter(user=request.user).order_by("-is_default")
    return render(
        request,
        "change_address.html",
        {
            "page": "Change Address",
            "addresses": addresses,
        },
    )


def add_new_address(request):
    """Create a new delivery address using ``DeliveryAddressForm``."""
    if not request.user.is_authenticated:
        return redirect("login")
    has_existing = DeliveryAddress.objects.filter(user=request.user).exists()

    if request.method == "POST":
        form = DeliveryAddressForm(request.POST)
        make_default = request.POST.get("is_default") == "on" or not has_existing
        if not form.is_valid():
            messages.error(request, "Please fill in all required address fields.")
            return render(
                request,
                "add_new_address.html",
                {
                    "page": "Add New Address",
                    "form": form,
                    "default_checked": make_default,
                },
            )
        address = form.save(commit=False)
        address.user = request.user
        address.is_default = make_default
        if make_default:
            DeliveryAddress.objects.filter(user=request.user).update(is_default=False)
        address.save()
        messages.success(request, "Delivery address saved successfully.")
        return redirect("change_address")

    return render(
        request,
        "add_new_address.html",
        {
            "page": "Add New Address",
            "form": DeliveryAddressForm(),
            "default_checked": not has_existing,
        },
    )


def make_default_address(request, id):
    """Promote one of the user's saved delivery addresses to default."""
    if not request.user.is_authenticated:
        return redirect("login")
    address = get_object_or_404(DeliveryAddress, id=id, user=request.user)
    set_default_address(request.user, address)
    messages.success(request, "Default delivery address updated.")
    return redirect("change_address")


def update_address(request, id):
    """Edit an existing delivery address owned by the current user."""
    if not request.user.is_authenticated:
        return redirect("login")
    address = get_object_or_404(DeliveryAddress, id=id, user=request.user)

    if request.method == "POST":
        form = DeliveryAddressForm(request.POST, instance=address)
        if not form.is_valid():
            messages.error(request, "Please fill in all required address fields.")
            return render(
                request,
                "update_address.html",
                {
                    "page": "Update Address",
                    "form": form,
                    "address": address,
                },
            )
        form.save()
        messages.success(request, "Delivery address updated.")
        return redirect("change_address")

    return render(
        request,
        "update_address.html",
        {
            "page": "Update Address",
            "form": DeliveryAddressForm(instance=address),
            "address": address,
        },
    )


def order_tracking(request, id):
    """Display live delivery progress for an order owned by the current user."""
    if not request.user.is_authenticated:
        return redirect("login")
    order = get_object_or_404(
        Order.objects.select_related("restaurant", "address").prefetch_related(
            "order_items__product"
        ),
        id=id,
        user=request.user,
    )
    return render(
        request,
        "order_tracking.html",
        {
            "page": "Tracking Order",
            "order": order,
        },
    )


def cancel_order(request, id):
    """Cancel an unpaid Pending or Preparing order belonging to the current user."""
    if not request.user.is_authenticated:
        return redirect("login")
    order = get_object_or_404(Order, id=id, user=request.user)
    allowed, reason = can_cancel_order(order)
    if not allowed:
        if order.is_paid:
            messages.error(request, reason)
        return redirect("/my_orders/")

    order.order_status = "Cancelled"
    order.is_cancelled = True
    order.save(update_fields=["order_status", "is_cancelled"])
    messages.success(request, f"Order #{order.id} has been cancelled.")
    return redirect("/my_orders/")
