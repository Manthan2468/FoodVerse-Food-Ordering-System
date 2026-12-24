"""Reusable Django template tags and filters for FoodVerse."""

from decimal import Decimal, InvalidOperation
from typing import Dict
from urllib.parse import urlencode

from django import template

from core.context_processors import get_category_emoji


register = template.Library()

ORDER_STATUS_CLASSES: Dict[str, str] = {
    "Pending": "status-pending",
    "Preparing": "status-preparing",
    "Out for Delivery": "status-out",
    "Delivered": "status-delivered",
    "Cancelled": "status-cancelled",
}

ORDER_PROGRESS_STEPS: Dict[str, int] = {
    "Pending": 1,
    "Preparing": 2,
    "Out for Delivery": 3,
    "Delivered": 4,
    "Cancelled": 0,
}


@register.filter(name="currency")
def format_currency(value, symbol: str = "₹") -> str:
    """Format a numeric amount as Indian Rupees (e.g. ``₹249.00`` or ``₹249``)."""
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return f"{symbol}0"
    if amount == amount.to_integral_value():
        return f"{symbol}{int(amount)}"
    return f"{symbol}{amount}"


@register.filter(name="category_emoji")
def category_emoji(name: str) -> str:
    """Return an emoji representing the provided food category name."""
    return get_category_emoji(name)


@register.filter(name="status_class")
def status_class(order_status: str) -> str:
    """Map an order status string to its corresponding CSS modifier class."""
    return ORDER_STATUS_CLASSES.get(order_status, "status-pending")


@register.filter(name="order_step")
def order_step(order_status: str) -> int:
    """Return the 1-based tracking progress step index for an order status."""
    return ORDER_PROGRESS_STEPS.get(order_status, 0)


@register.filter(name="star_icons")
def star_icons(rating: int) -> str:
    """Render filled and empty star characters for a 1–5 integer rating."""
    try:
        value = max(0, min(5, int(rating)))
    except (TypeError, ValueError):
        value = 0
    return "★" * value + "☆" * (5 - value)


@register.filter(name="alert_variant")
def alert_variant(message_tags: str) -> str:
    """Normalize Django message tags into an auth alert modifier class."""
    tags = str(message_tags or "")
    for key in ("error", "success", "warning"):
        if key in tags:
            return f"is-{key}"
    return "is-info"


@register.simple_tag(takes_context=True)
def query_string(context, **updates) -> str:
    """Build a URL query string preserving current GET params with overrides."""
    request = context.get("request")
    params = request.GET.copy() if request else {}
    for key, value in updates.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    encoded = urlencode(params, doseq=True)
    return f"?{encoded}" if encoded else ""
