"""Views for browsing categories, restaurants, menus, and adding items to cart."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from orders.models import Cart, CartItem
from products.models import Category, Product, Restaurant

from .selectors import (
    filter_menu_items,
    filter_popular_dishes,
    get_available_products,
    get_featured_categories,
    get_suggested_products,
    search_restaurants,
)


@login_required(login_url="/login/")
def product_list(request, id):
    """Show available dishes belonging to a selected category."""
    cat = get_object_or_404(Category, id=id)
    products = get_available_products().filter(category=cat).order_by("-rating")
    suggested_products = [] if products.exists() else list(get_suggested_products())
    return render(
        request,
        "product_list.html",
        {
            "page": cat.name,
            "products": products,
            "category_name": cat.name,
            "categories": get_featured_categories(),
            "active_category": cat.id,
            "suggested_products": suggested_products,
        },
    )


@login_required(login_url="/login/")
def category(request):
    """Display the full list of food categories."""
    return render(
        request,
        "category.html",
        {
            "page": "Category",
            "categories": Category.objects.all(),
        },
    )


@login_required(login_url="/login/")
def popular_dishes(request):
    """List top-rated popular dishes with optional category filtering."""
    category_param = request.GET.get("category", "")
    dishes, active_cat, active_cat_name, suggested = filter_popular_dishes(category_param)
    return render(
        request,
        "popular_dishes.html",
        {
            "page": "Popular Dishes",
            "dishes": dishes,
            "categories": get_featured_categories(),
            "active_category": active_cat,
            "active_category_name": active_cat_name,
            "suggested_products": suggested,
        },
    )


@login_required(login_url="/login/")
def restaurant(request):
    """List and search partner restaurants ordered by rating."""
    query = request.GET.get("q", "").strip()
    return render(
        request,
        "restaurants.html",
        {
            "page": "Restaurants",
            "restaurant": search_restaurants(query),
            "query": query,
        },
    )


@login_required(login_url="/login/")
def menu(request):
    """Display the full searchable menu with category filtering."""
    result = filter_menu_items(
        query=request.GET.get("q", ""),
        category_param=request.GET.get("category", ""),
    )
    result["page"] = "Menu"
    result["categories"] = get_featured_categories()
    return render(request, "menu.html", result)


@login_required(login_url="/login/")
def view_menu(request, id):
    """Show available menu items offered by a specific restaurant."""
    restaurant_obj = get_object_or_404(Restaurant, id=id)
    menu_data = (
        Product.objects.filter(restaurant=restaurant_obj, is_available=True)
        .select_related("category")
        .order_by("-rating")
    )
    return render(
        request,
        "view_menu.html",
        {
            "page": restaurant_obj.name,
            "restaurant": restaurant_obj,
            "menu": menu_data,
        },
    )


@login_required(login_url="/login/")
def add_item_cart(request, id):
    """Add an available product to the signed-in user's cart or increment qty."""
    product_data = get_object_or_404(Product, id=id)
    if not product_data.is_available:
        messages.error(request, "Sorry, this product is currently unavailable.")
        return redirect(request.META.get("HTTP_REFERER") or "menu")

    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product_data)
    if not created:
        cart_item.quantity += 1
        cart_item.save(update_fields=["quantity"])

    messages.success(request, f"Added {product_data.name} to your cart.")
    referer = request.META.get("HTTP_REFERER")
    if referer and request.get_host() in referer:
        return redirect(referer)
    return redirect(f"/product_list/{product_data.category.id}")
