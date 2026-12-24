"""Reusable query selectors for categories, dishes, and restaurants."""

from typing import List, Optional, Tuple

from django.db.models import Q, QuerySet

from products.models import Category, Product, Restaurant


DEFAULT_CATEGORY_LIMIT = 5
DEFAULT_SUGGESTION_LIMIT = 5
DEFAULT_POPULAR_LIMIT = 12


def get_featured_categories(limit: int = DEFAULT_CATEGORY_LIMIT) -> QuerySet[Category]:
    """Return top categories ordered by primary key for navigation pills."""
    return Category.objects.all().order_by("id")[:limit]


def get_available_products() -> QuerySet[Product]:
    """Return available products with related category and restaurant loaded."""
    return Product.objects.filter(is_available=True).select_related(
        "category",
        "restaurant",
    )


def get_suggested_products(limit: int = DEFAULT_SUGGESTION_LIMIT) -> QuerySet[Product]:
    """Return fallback popular dishes when a filter or search returns empty."""
    return get_available_products().order_by("-is_popular", "-rating")[:limit]


def resolve_category_filter(category_param: str) -> Tuple[Optional[int], str]:
    """Parse a raw category GET param into ``(category_id, category_name)``."""
    cleaned = (category_param or "").strip()
    if not cleaned.isdigit():
        return None, ""
    category_id = int(cleaned)
    category_obj = Category.objects.filter(id=category_id).first()
    return category_id, (category_obj.name if category_obj else "")


def search_restaurants(query: str) -> QuerySet[Restaurant]:
    """Filter restaurants by name, location, or description."""
    qs = Restaurant.objects.all().order_by("-rating")
    cleaned = (query or "").strip()
    if cleaned:
        qs = qs.filter(
            Q(name__icontains=cleaned)
            | Q(location__icontains=cleaned)
            | Q(restaurant_description__icontains=cleaned)
        )
    return qs


def filter_popular_dishes(category_param: str, limit: int = DEFAULT_POPULAR_LIMIT):
    """Return popular dishes, active category metadata, and fallback suggestions."""
    dishes = get_available_products()
    active_category, active_category_name = resolve_category_filter(category_param)
    if active_category is not None:
        dishes = dishes.filter(category_id=active_category)
    dishes = dishes.order_by("-is_popular", "-rating")[:limit]
    suggested = [] if dishes.exists() else list(get_suggested_products())
    return dishes, active_category, active_category_name, suggested


def filter_menu_items(query: str, category_param: str):
    """Filter menu products and matching restaurants for the menu search page."""
    cleaned_query = (query or "").strip()
    menus = get_available_products().order_by("-rating")
    active_category, active_category_name = resolve_category_filter(category_param)

    if active_category is not None:
        menus = menus.filter(category_id=active_category)

    matched_restaurants = Restaurant.objects.none()
    if cleaned_query:
        menus = menus.filter(
            Q(name__icontains=cleaned_query)
            | Q(description__icontains=cleaned_query)
            | Q(category__name__icontains=cleaned_query)
            | Q(restaurant__name__icontains=cleaned_query)
            | Q(restaurant__location__icontains=cleaned_query)
        )
        matched_restaurants = search_restaurants(cleaned_query)

    suggested: List[Product] = []
    if not menus.exists() and not matched_restaurants.exists():
        suggested = list(get_suggested_products())

    return {
        "menu": menus,
        "matched_restaurants": matched_restaurants,
        "query": cleaned_query,
        "active_category": active_category,
        "active_category_name": active_category_name,
        "suggested_products": suggested,
    }
