from django.contrib import messages
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect

from orders.models import CartItem, Cart
from products.models import Category, Product, Restaurant
from django.contrib.auth.decorators import login_required

# Create your views here.

@login_required(login_url='/login/')
def product_list(request, id):
    category = get_object_or_404(Category, id=id)
    products = Product.objects.filter(category=category, is_available=True).select_related('category', 'restaurant').order_by('-rating')
    categories = Category.objects.all().order_by('id')[:5]
    suggested_products = []
    if not products.exists():
        suggested_products = (
            Product.objects.filter(is_available=True)
            .select_related('category', 'restaurant')
            .order_by('-is_popular', '-rating')[:5]
        )
    context = {
        'page': category.name,
        'products': products,
        'category_name': category.name,
        'categories': categories,
        'active_category': category.id,
        'suggested_products': suggested_products,
    }
    return render(request, 'product_list.html', context)

@login_required(login_url='/login/')
def category(request):
    categories = Category.objects.all()
    context = {
        'page' : 'Category',
        'categories' : categories,
    }
    return render(request,'category.html', context)

@login_required(login_url='/login/')
def popular_dishes(request):
    category_id = request.GET.get('category', '').strip()
    categories = Category.objects.all().order_by('id')[:5]

    dishes = (
        Product.objects.filter(is_available=True)
        .select_related('category', 'restaurant')
    )

    active_category = None
    active_category_name = ''
    if category_id.isdigit():
        active_category = int(category_id)
        dishes = dishes.filter(category_id=active_category)
        cat_obj = Category.objects.filter(id=active_category).first()
        if cat_obj:
            active_category_name = cat_obj.name

    dishes = dishes.order_by('-is_popular', '-rating')[:12]

    suggested_products = []
    if not dishes.exists():
        suggested_products = (
            Product.objects.filter(is_available=True)
            .select_related('category', 'restaurant')
            .order_by('-is_popular', '-rating')[:5]
        )

    context = {
        'page': 'Popular Dishes',
        'dishes': dishes,
        'categories': categories,
        'active_category': active_category,
        'active_category_name': active_category_name,
        'suggested_products': suggested_products,
    }
    return render(request, 'popular_dishes.html', context)


@login_required(login_url='/login/')
def restaurant(request):
    query = request.GET.get('q', '').strip()
    restaurants = Restaurant.objects.all().order_by('-rating')
    if query:
        restaurants = restaurants.filter(
            Q(name__icontains=query)
            | Q(location__icontains=query)
            | Q(restaurant_description__icontains=query)
        )
    context = {
        'page': 'Restaurants',
        'restaurant': restaurants,
        'query': query,
    }
    return render(request, 'restaurants.html', context)


@login_required(login_url='/login/')
def menu(request):
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()

    menus = Product.objects.filter(is_available=True).select_related('category', 'restaurant').order_by('-rating')
    categories = Category.objects.all().order_by('id')[:5]

    active_category = None
    active_category_name = ''
    if category_id.isdigit():
        active_category = int(category_id)
        menus = menus.filter(category_id=active_category)
        cat_obj = Category.objects.filter(id=active_category).first()
        if cat_obj:
            active_category_name = cat_obj.name

    matched_restaurants = Restaurant.objects.none()
    if query:
        menus = menus.filter(
            Q(name__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
            | Q(restaurant__name__icontains=query)
            | Q(restaurant__location__icontains=query)
        )
        matched_restaurants = Restaurant.objects.filter(
            Q(name__icontains=query)
            | Q(location__icontains=query)
            | Q(restaurant_description__icontains=query)
        ).order_by('-rating')

    suggested_products = []
    if not menus.exists() and not matched_restaurants.exists():
        suggested_products = (
            Product.objects.filter(is_available=True)
            .select_related('category', 'restaurant')
            .order_by('-is_popular', '-rating')[:5]
        )

    context = {
        'page': 'Menu',
        'menu': menus,
        'matched_restaurants': matched_restaurants,
        'categories': categories,
        'query': query,
        'active_category': active_category,
        'active_category_name': active_category_name,
        'suggested_products': suggested_products,
    }
    return render(request, 'menu.html', context)


@login_required(login_url='/login/')
def view_menu(request, id):
    restaurants_data = get_object_or_404(Restaurant, id=id)
    menu_data = Product.objects.filter(
        restaurant=restaurants_data, is_available=True
    ).select_related('category').order_by('-rating')
    context = {
        'page': restaurants_data.name,
        'restaurant': restaurants_data,
        'menu': menu_data,
    }
    return render(request, 'view_menu.html', context)

@login_required(login_url='/login/')
def add_item_cart(request, id):
    product_data = get_object_or_404(Product, id=id)

    if not product_data.is_available:
        messages.error(request, 'Sorry, this product is currently unavailable.')
        return redirect(request.META.get('HTTP_REFERER') or 'menu')

    cart, _ = Cart.objects.get_or_create(user=request.user)
    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product_data)

    if not created:
        cart_item.quantity += 1
        cart_item.save()

    messages.success(request, f'Added {product_data.name} to your cart.')
    referer = request.META.get('HTTP_REFERER')
    if referer and request.get_host() in referer:
        return redirect(referer)
    return redirect(f'/product_list/{product_data.category.id}')
