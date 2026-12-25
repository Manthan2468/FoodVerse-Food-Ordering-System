import base64
import hashlib
import hmac
import json
import logging
import urllib.request
from decimal import Decimal
from typing import Any, Dict, List, Tuple
from django.conf import settings
from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from core.content import DELIVERY_FREE_THRESHOLD_INR, STANDARD_DELIVERY_FEE_INR
from orders.models import Cart, CartItem, DeliveryAddress, Order, OrderItem
from review.models import Review

try:
    import razorpay
except ImportError:
    razorpay = None


logger = logging.getLogger(__name__)

FREE_DELIVERY_THRESHOLD = Decimal(str(DELIVERY_FREE_THRESHOLD_INR))
STANDARD_DELIVERY_FEE = Decimal(str(STANDARD_DELIVERY_FEE_INR))
TAX_RATE = Decimal("0.05")
CANCELLABLE_STATUSES = ("Pending", "Preparing")
RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"


def is_razorpay_test_mode() -> bool:
    return bool(settings.DEBUG or str(settings.RAZORPAY_KEY_ID).startswith("rzp_test_"))


def calculate_delivery_fee(subtotal: Decimal) -> Decimal:
    if subtotal <= 0 or subtotal > FREE_DELIVERY_THRESHOLD:
        return Decimal("0")
    return STANDARD_DELIVERY_FEE


def calculate_cart_totals(subtotal: Decimal) -> Dict[str, Any]:
    delivery_charges = calculate_delivery_fee(subtotal)
    remaining = (
        max(Decimal("0"), FREE_DELIVERY_THRESHOLD - subtotal)
        if subtotal > 0
        else Decimal("0")
    )
    pct = (
        min(100, int((subtotal / FREE_DELIVERY_THRESHOLD) * 100))
        if subtotal > 0
        else 0
    )
    tax = subtotal * TAX_RATE
    grand_total = subtotal + delivery_charges + tax
    return {
        "subtotal": subtotal,
        "delivery_charges": int(delivery_charges) if delivery_charges == int(delivery_charges) else delivery_charges,
        "free_delivery_remaining": remaining,
        "free_delivery_pct": pct,
        "tax": tax,
        "grand_total": grand_total,
    }


def build_cart_summary(user) -> Dict[str, Any]:
    cart, _ = Cart.objects.get_or_create(user=user)
    cart_items = CartItem.objects.filter(cart=cart).select_related(
        "product__restaurant",
        "product__category",
    )
    subtotal = Decimal("0")
    total_quantity = 0
    for item in cart_items:
        subtotal += item.product.price * item.quantity
        total_quantity += item.quantity

    summary = calculate_cart_totals(subtotal)
    summary["cart_items"] = cart_items
    summary["total_quantity"] = total_quantity
    return summary


def build_items_snapshot(cart_items: List[CartItem]) -> List[Dict[str, Any]]:
    return [
        {
            "product_id": item.product.id,
            "name": item.product.name,
            "quantity": item.quantity,
            "price": str(item.product.price),
            "line_total": str((item.product.price * item.quantity).quantize(Decimal("0.01"))),
        }
        for item in cart_items
    ]


def clear_user_cart_and_payment_session(request) -> None:
    CartItem.objects.filter(cart__user=request.user).delete()
    request.session.pop("order_id", None)
    request.session.pop("razorpay_order_id", None)
    request.session.pop("pending_online_order", None)


def create_razorpay_order(amount_paise: int, receipt: str) -> Dict[str, Any]:
    payload = {
        "amount": int(amount_paise),
        "currency": "INR",
        "receipt": str(receipt)[:40],
        "payment_capture": 1,
    }
    if razorpay is not None:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        return client.order.create(payload)

    auth_raw = f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode("utf-8")
    auth_header = base64.b64encode(auth_raw).decode("ascii")
    req = urllib.request.Request(
        RAZORPAY_ORDERS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Basic {auth_header}",
            "Content-Type": "application/json",
            "User-Agent": "FoodVerse-Django/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def verify_razorpay_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
        return False
    if razorpay is not None:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        client.utility.verify_payment_signature(
            {
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": razorpay_signature,
            }
        )
        return True
    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    secret = str(settings.RAZORPAY_KEY_SECRET).encode("utf-8")
    expected = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(razorpay_signature))


def create_order_from_cart(
    user,
    restaurant_id: int,
    address: DeliveryAddress,
    cart_items: List[CartItem],
    total_amount: Decimal,
    delivery_fee: Decimal,
    payment_method: str,
    is_paid: bool,
) -> Order:
    with transaction.atomic():
        order = Order.objects.create(
            user=user,
            restaurant_id=restaurant_id,
            address=address,
            total_amount=total_amount,
            delivery_fee=delivery_fee,
            payment_method=payment_method,
            is_paid=is_paid,
            order_status="Pending",
        )
        order_items = [
            OrderItem(
                order=order,
                product=item.product,
                quantity=item.quantity,
                price=item.product.price,
            )
            for item in cart_items
        ]
        OrderItem.objects.bulk_create(order_items)
    return order


def get_orders_with_review_flags(user) -> List[Order]:
    orders = list(
        Order.objects.filter(user=user)
        .select_related("restaurant")
        .prefetch_related("order_items__product")
        .annotate(
            cancelled_sort=Case(
                When(order_status="Cancelled", then=Value(1)),
                When(is_cancelled=True, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        .order_by("cancelled_sort", "-id")
    )
    user_reviews = dict(Review.objects.filter(user=user).values_list("order_id", "id"))
    for order in orders:
        review_id = user_reviews.get(order.id)
        order.review_exists = review_id is not None
        order.review_id = review_id
    return orders


def can_cancel_order(order: Order) -> Tuple[bool, str]:
    if order.is_paid:
        return False, "This order has already been paid and cannot be cancelled."
    if order.order_status not in CANCELLABLE_STATUSES:
        return False, "This order can no longer be cancelled."
    return True, ""


def set_default_address(user, address: DeliveryAddress) -> None:
    with transaction.atomic():
        DeliveryAddress.objects.filter(user=user).update(is_default=False)
        address.is_default = True
        address.save(update_fields=["is_default"])
