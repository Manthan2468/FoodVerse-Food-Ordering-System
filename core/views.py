"""Views for FoodVerse public pages: home, about, contact, FAQs, zones, and legal."""

from django.contrib import messages
from django.contrib.auth import logout
from django.db.models import Q
from django.shortcuts import redirect, render

from products.models import Category, Product, Restaurant
from review.models import Review

from .content import (
    ABOUT_CTA,
    ABOUT_FEATURES,
    ABOUT_HERO,
    ABOUT_STATS,
    ABOUT_STORY_PARAGRAPHS,
    ABOUT_TEAM,
    CONTACT_ITEMS,
    CONTACT_MAP_EMBED_URL,
    LEGAL_TABS,
    PRIVACY_PAGE,
    TERMS_PAGE,
)
from .context_processors import (
    CATEGORY_EMOJIS,
    attach_category_emojis as _attach_category_emojis,
    global_data,
)
from .forms import ContactForm
from .models import DeliveryZone, FAQ


__all__ = [
    "CATEGORY_EMOJIS",
    "global_data",
    "home",
    "logout_page",
    "about",
    "contact",
    "faqs",
    "delivery_zones",
    "terms_and_conditions",
    "privacy_policy",
]


def home(request):
    """Render the FoodVerse landing page with featured categories, dishes, and reviews."""
    available_categories = _attach_category_emojis(
        list(Category.objects.all().order_by("id")[:5])
    )
    latest_reviews = (
        Review.objects.filter(is_active=True)
        .select_related("user", "restaurant")
        .order_by("-created_at")[:3]
    )
    context = {
        "page": "Home",
        "hero_categories": available_categories,
        "categories": Category.objects.all()[:5],
        "popular_products": Product.objects.filter(
            is_popular=True,
            is_available=True,
        ).order_by("-rating")[:3],
        "restaurant": Restaurant.objects.all().order_by("-rating")[:3],
        "latest_reviews": latest_reviews,
    }
    Product.objects.filter(rating__gt=4.5).update(is_popular=True)
    return render(request, "home.html", context)


def logout_page(request):
    """Sign out the current user and redirect to the login page."""
    logout(request)
    return redirect("/login/")


def about(request):
    """Render the About Us page backed by structured data in ``core.content``."""
    context = {
        "page": "About Us",
        "hero": ABOUT_HERO,
        "story_paragraphs": ABOUT_STORY_PARAGRAPHS,
        "stats": ABOUT_STATS,
        "features": ABOUT_FEATURES,
        "team": ABOUT_TEAM,
        "cta": ABOUT_CTA,
    }
    return render(request, "about.html", context)


def contact(request):
    """Handle Contact Us form display, validation, and email dispatch."""
    if request.method == "POST":
        form = ContactForm(request.POST)
        if not form.is_valid():
            messages.error(
                request,
                "Please fill in all fields before sending your message.",
            )
            return redirect("contact")

        try:
            form.send_inquiry()
            messages.success(
                request,
                "Thank you for contacting us! Your message has been sent successfully. ❤️",
            )
        except Exception:
            messages.error(
                request,
                "Sorry, we could not send your message right now. Please try again later.",
            )
        return redirect("contact")

    context = {
        "page": "Contact Us",
        "form": ContactForm(),
        "contact_items": CONTACT_ITEMS,
        "map_embed_url": CONTACT_MAP_EMBED_URL,
    }
    return render(request, "contact.html", context)


def faqs(request):
    """Display searchable and category-filterable FAQs."""
    query = request.GET.get("q", "").strip()
    active_category = request.GET.get("category", "").strip()

    faq_qs = FAQ.objects.filter(is_active=True).order_by("order", "id")
    categories = [choice[0] for choice in FAQ.CATEGORY_CHOICES]

    if active_category and active_category in categories:
        faq_qs = faq_qs.filter(category=active_category)
    else:
        active_category = ""

    if query:
        faq_qs = faq_qs.filter(
            Q(question__icontains=query) | Q(answer__icontains=query)
        )

    context = {
        "page": "FAQs",
        "faqs": faq_qs,
        "categories": categories,
        "active_category": active_category,
        "query": query,
    }
    return render(request, "faqs.html", context)


def delivery_zones(request):
    """Display serviceable delivery zones with area, city, and pincode search."""
    query = request.GET.get("q", "").strip()
    zones = DeliveryZone.objects.filter(is_active=True).order_by("city", "area_name")
    checked = bool(query)

    if query:
        zones = zones.filter(
            Q(area_name__icontains=query)
            | Q(city__icontains=query)
            | Q(pincode__icontains=query)
        )

    context = {
        "page": "Delivery Zones",
        "zones": zones,
        "query": query,
        "checked": checked,
        "total_zones": DeliveryZone.objects.filter(is_active=True).count(),
    }
    return render(request, "delivery_zones.html", context)


def terms_and_conditions(request):
    """Render Terms & Conditions from structured clauses in ``core.content``."""
    return render(
        request,
        "terms.html",
        {
            "page": "Terms & Conditions",
            "legal": TERMS_PAGE,
            "legal_tabs": LEGAL_TABS,
        },
    )


def privacy_policy(request):
    """Render Privacy Policy from structured clauses in ``core.content``."""
    return render(
        request,
        "privacy_policy.html",
        {
            "page": "Privacy Policy",
            "legal": PRIVACY_PAGE,
            "legal_tabs": LEGAL_TABS,
        },
    )
