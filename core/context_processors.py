"""Template context processors and shared presentation helpers for FoodVerse."""

from typing import Dict, Iterable, List

from orders.models import Cart, CartItem

from .content import (
    APP_STORE_BADGES,
    DELIVERY_FREE_THRESHOLD_INR,
    FOOTER_COLUMNS,
    FOOTER_CONTACT_ITEMS,
    SOCIAL_LINKS,
    SUPPORT_EMAIL,
)


CATEGORY_EMOJIS: Dict[str, str] = {
    "pizza": "🍕",
    "burger": "🍔",
    "burgers": "🍔",
    "biryani": "🍛",
    "chinese": "🥡",
    "noodles": "🍜",
    "sushi": "🍣",
    "salad": "🥗",
    "salads": "🥗",
    "pasta": "🍝",
    "dessert": "🍰",
    "desserts": "🍰",
    "drinks": "🥤",
    "beverages": "🥤",
    "sandwich": "🥪",
    "sandwiches": "🥪",
    "tacos": "🌮",
    "indian": "🍛",
    "south indian": "🥘",
}

DEFAULT_CATEGORY_EMOJI = "🍽️"


def get_category_emoji(category_name: str) -> str:
    """Return a matching display emoji for a category name."""
    if not category_name:
        return DEFAULT_CATEGORY_EMOJI
    return CATEGORY_EMOJIS.get(category_name.strip().lower(), DEFAULT_CATEGORY_EMOJI)


def attach_category_emojis(categories: Iterable) -> List:
    """Attach an ``emoji`` attribute to each category object in place."""
    result = []
    for category in categories:
        category.emoji = get_category_emoji(category.name)
        result.append(category)
    return result


def get_user_cart_count(user) -> int:
    """Return the number of distinct cart items belonging to ``user``."""
    if not user or not user.is_authenticated:
        return 0
    cart, _ = Cart.objects.get_or_create(user=user)
    return CartItem.objects.filter(cart=cart).select_related("product").count()


def global_data(request) -> Dict[str, object]:
    """Provide global cart count and shared footer/site metadata to templates."""
    return {
        "number_of_cart_items": get_user_cart_count(request.user),
        "footer_columns": FOOTER_COLUMNS,
        "footer_contact_items": FOOTER_CONTACT_ITEMS,
        "social_links": SOCIAL_LINKS,
        "app_store_badges": APP_STORE_BADGES,
        "support_email": SUPPORT_EMAIL,
        "free_delivery_threshold": DELIVERY_FREE_THRESHOLD_INR,
    }
