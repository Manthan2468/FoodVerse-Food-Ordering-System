from django.shortcuts import render, redirect
from django.contrib.auth import logout
from django.contrib import messages
from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q
from products.models import *
from orders.models import *
from review.models import Review
from .models import FAQ, DeliveryZone

# Create your views here.

CATEGORY_EMOJIS = {
    'pizza': '🍕',
    'burger': '🍔',
    'burgers': '🍔',
    'biryani': '🍛',
    'chinese': '🥡',
    'noodles': '🍜',
    'sushi': '🍣',
    'salad': '🥗',
    'salads': '🥗',
    'pasta': '🍝',
    'dessert': '🍰',
    'desserts': '🍰',
    'drinks': '🥤',
    'beverages': '🥤',
    'sandwich': '🥪',
    'sandwiches': '🥪',
    'tacos': '🌮',
    'indian': '🍛',
    'south indian': '🥘',
}


def _attach_category_emojis(categories):
    result = []
    for cat in categories:
        cat.emoji = CATEGORY_EMOJIS.get(cat.name.strip().lower(), '🍽️')
        result.append(cat)
    return result


def home(request):
    available_categories = _attach_category_emojis(
        list(Category.objects.all().order_by('id')[:5])
    )
    latest_reviews = (
        Review.objects.filter(is_active=True)
        .select_related('user', 'restaurant')
        .order_by('-created_at')[:3]
    )
    context = {
        'page': 'Home',
        'hero_categories': available_categories,
        'categories': Category.objects.all()[:5],
        'popular_products': Product.objects.filter(is_popular=True, is_available=True).order_by('-rating')[0:3],
        'restaurant': Restaurant.objects.all().order_by('-rating')[0:3],
        'latest_reviews': latest_reviews,
    }
    Product.objects.filter(rating__gt=4.5).update(is_popular=True)
    return render(request, 'home.html', context)

def logout_page(request):
    logout(request)
    return redirect('/login/')

def about(request):
    context = {
        'page': 'About Us',
    }
    return render(request, 'about.html', context)


def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        message = request.POST.get('message', '').strip()

        if not name or not email or not message:
            messages.error(request, 'Please fill in all fields before sending your message.')
            return redirect('contact')

        subject = f'New Contact Message from {name} - FoodVerse'
        body = (
            f'You received a new message from the FoodVerse Contact Us page.\n\n'
            f'Name: {name}\n'
            f'Email: {email}\n\n'
            f'Message:\n{message}\n'
        )

        try:
            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.CONTACT_RECIPIENT_EMAIL],
                fail_silently=False,
            )
            messages.success(request, 'Thank you for contacting us! Your message has been sent successfully. ❤️')
        except Exception:
            messages.error(request, 'Sorry, we could not send your message right now. Please try again later.')

        return redirect('contact')

    context = {
        'page': 'Contact Us',
    }
    return render(request, 'contact.html', context)

def faqs(request):
    query = request.GET.get('q', '').strip()
    active_category = request.GET.get('category', '').strip()

    faq_qs = FAQ.objects.filter(is_active=True).order_by('order', 'id')
    categories = [choice[0] for choice in FAQ.CATEGORY_CHOICES]

    if active_category and active_category in categories:
        faq_qs = faq_qs.filter(category=active_category)
    else:
        active_category = ''

    if query:
        faq_qs = faq_qs.filter(
            Q(question__icontains=query) | Q(answer__icontains=query)
        )

    context = {
        'page': 'FAQs',
        'faqs': faq_qs,
        'categories': categories,
        'active_category': active_category,
        'query': query,
    }
    return render(request, 'faqs.html', context)


def delivery_zones(request):
    query = request.GET.get('q', '').strip()
    zones = DeliveryZone.objects.filter(is_active=True).order_by('city', 'area_name')
    checked = bool(query)

    if query:
        zones = zones.filter(
            Q(area_name__icontains=query)
            | Q(city__icontains=query)
            | Q(pincode__icontains=query)
        )

    context = {
        'page': 'Delivery Zones',
        'zones': zones,
        'query': query,
        'checked': checked,
        'total_zones': DeliveryZone.objects.filter(is_active=True).count(),
    }
    return render(request, 'delivery_zones.html', context)


def terms_and_conditions(request):
    context = {
        'page': 'Terms & Conditions',
    }
    return render(request, 'terms.html', context)


def privacy_policy(request):
    context = {
        'page': 'Privacy Policy',
    }
    return render(request, 'privacy_policy.html', context)


def global_data(request):
    count_data = 0
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
        count_data = CartItem.objects.filter(cart=cart).select_related('product').count()

    return {
        'number_of_cart_items': count_data,
    }