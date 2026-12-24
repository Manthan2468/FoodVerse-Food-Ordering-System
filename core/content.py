"""Structured static content for FoodVerse pages and shared layout components.

Keeping page copy, legal sections, contact metadata, and navigation links in
Python lets templates stay concise and loop-driven while ensuring links and
business constants (delivery thresholds, contact details) live in one place.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class LegalSection:
    """Single numbered clause on Terms & Conditions or Privacy Policy pages."""

    number: str
    title: str
    paragraphs: Tuple[str, ...] = ()
    bullets: Tuple[str, ...] = ()
    include_contact_links: bool = False


@dataclass(frozen=True)
class ContactItem:
    """Single contact detail card displayed on Contact Us and footer."""

    icon: str
    label: str
    value: str
    href: Optional[str] = None
    title: Optional[str] = None
    external: bool = False


@dataclass(frozen=True)
class FooterLink:
    """Navigation link inside a footer column."""

    label: str
    url: str


@dataclass(frozen=True)
class FooterColumn:
    """Titled group of links displayed in the site footer."""

    heading: str
    links: Tuple[FooterLink, ...]


@dataclass(frozen=True)
class FeatureItem:
    """Service highlight card for the About Us page."""

    icon: str
    title: str
    description: str


@dataclass(frozen=True)
class TeamMember:
    """Team profile card displayed on the About Us page."""

    name: str
    role: str
    image_path: str
    alt_text: str


@dataclass(frozen=True)
class StatItem:
    """Key platform metric displayed on the About Us page."""

    value: str
    label: str


@dataclass(frozen=True)
class LegalPageMeta:
    """Hero and call-to-action metadata for legal documentation pages."""

    badge: str
    title_prefix: str
    title_accent: str
    subtitle: str
    updated_label: str
    active_tab: str
    cta_heading: str
    cta_description: str
    sections: List[LegalSection] = field(default_factory=list)


SUPPORT_EMAIL = "food.verse.india.official@gmail.com"
SUPPORT_PHONE_DISPLAY = "+91 7990146809"
SUPPORT_PHONE_HREF = "tel:+917990146809"
SUPPORT_LOCATION = "Surat, Gujarat, India"
SUPPORT_MAPS_URL = (
    "https://www.google.com/maps/search/?api=1&query=Surat,+Gujarat,+India"
)
SUPPORT_HOURS = "Mon – Sun, 9:00 AM – 11:00 PM"
CONTACT_MAP_EMBED_URL = (
    "https://maps.google.com/maps?q=Surat&t=&z=13&ie=UTF8&iwloc=&output=embed"
)

DELIVERY_FREE_THRESHOLD_INR = 200
STANDARD_DELIVERY_FEE_INR = 50


CONTACT_ITEMS: Tuple[ContactItem, ...] = (
    ContactItem(
        icon="📍",
        label="Address",
        value=SUPPORT_LOCATION,
        href=SUPPORT_MAPS_URL,
        title="Open location in Google Maps",
        external=True,
    ),
    ContactItem(
        icon="📞",
        label="Phone",
        value=SUPPORT_PHONE_DISPLAY,
        href=SUPPORT_PHONE_HREF,
        title=f"Call {SUPPORT_PHONE_DISPLAY}",
    ),
    ContactItem(
        icon="📧",
        label="Email",
        value=SUPPORT_EMAIL,
        href=f"mailto:{SUPPORT_EMAIL}",
        title=f"Send email to {SUPPORT_EMAIL}",
    ),
    ContactItem(
        icon="⏰",
        label="Support Hours",
        value=SUPPORT_HOURS,
    ),
)


FOOTER_COLUMNS: Tuple[FooterColumn, ...] = (
    FooterColumn(
        heading="Quick Links",
        links=(
            FooterLink("Home", "/"),
            FooterLink("Menu", "/menu/"),
            FooterLink("Restaurants", "/restaurant/"),
            FooterLink("My Orders", "/my_orders/"),
        ),
    ),
    FooterColumn(
        heading="Support",
        links=(
            FooterLink("My Reviews", "/review_list"),
            FooterLink("Contact Us", "/contact/"),
            FooterLink("FAQs", "/faqs/"),
            FooterLink("Delivery Zones", "/delivery-zones/"),
        ),
    ),
    FooterColumn(
        heading="Company",
        links=(
            FooterLink("About Us", "/about/"),
            FooterLink("Terms & Conditions", "/terms-and-conditions/"),
            FooterLink("Privacy Policy", "/privacy-policy/"),
        ),
    ),
)

FOOTER_CONTACT_ITEMS: Tuple[ContactItem, ...] = (
    ContactItem(
        icon="📍",
        label="Address",
        value=SUPPORT_LOCATION,
        href=SUPPORT_MAPS_URL,
        external=True,
    ),
    ContactItem(
        icon="📞",
        label="Phone",
        value=SUPPORT_PHONE_DISPLAY,
        href=SUPPORT_PHONE_HREF,
    ),
    ContactItem(
        icon="✉️",
        label="Email",
        value=SUPPORT_EMAIL,
        href=f"mailto:{SUPPORT_EMAIL}",
    ),
)

SOCIAL_LINKS: Tuple[Dict[str, str], ...] = (
    {"label": "X", "icon": "𝕏", "url": "#"},
    {"label": "Facebook", "icon": "📘", "url": "#"},
    {"label": "Instagram", "icon": "📷", "url": "#"},
    {"label": "YouTube", "icon": "▶️", "url": "#"},
)

APP_STORE_BADGES: Tuple[Dict[str, str], ...] = (
    {
        "label": "Google Play",
        "url": "#",
        "image": (
            "https://upload.wikimedia.org/wikipedia/commons/7/78/"
            "Google_Play_Store_badge_EN.svg"
        ),
    },
    {
        "label": "App Store",
        "url": "#",
        "image": (
            "https://upload.wikimedia.org/wikipedia/commons/3/3c/"
            "Download_on_the_App_Store_Badge.svg"
        ),
    },
)


LEGAL_TABS: Tuple[Dict[str, str], ...] = (
    {"key": "terms", "label": "Terms & Conditions", "url_name": "terms"},
    {"key": "privacy", "label": "Privacy Policy", "url_name": "privacy_policy"},
    {"key": "faqs", "label": "FAQs", "url_name": "faqs"},
)


TERMS_PAGE = LegalPageMeta(
    badge="📜 Legal",
    title_prefix="Terms &",
    title_accent="Conditions",
    subtitle=(
        "Please read these terms carefully before using FoodVerse to order food "
        "from our partner restaurants."
    ),
    updated_label="Last updated: December 2026",
    active_tab="terms",
    cta_heading="Need Clarification?",
    cta_description=(
        "Our support team is happy to help with any questions regarding your "
        "orders or these terms."
    ),
    sections=[
        LegalSection(
            number="01",
            title="Acceptance of Terms",
            paragraphs=(
                (
                    "By accessing or placing an order through FoodVerse, you agree "
                    "to be bound by these Terms & Conditions and our Privacy Policy. "
                    "If you do not agree, please discontinue using the platform."
                ),
            ),
        ),
        LegalSection(
            number="02",
            title="User Accounts",
            paragraphs=(
                (
                    "You are responsible for maintaining the confidentiality of "
                    "your account credentials and for all activities under your "
                    "account. Please ensure your name, phone number, email, and "
                    "delivery addresses remain accurate and up to date."
                ),
            ),
        ),
        LegalSection(
            number="03",
            title="Orders, Pricing & Delivery",
            bullets=(
                (
                    "All menu prices displayed on FoodVerse are in Indian Rupees "
                    "(INR) and include applicable taxes at checkout."
                ),
                (
                    f"Delivery is free on orders above ₹{DELIVERY_FREE_THRESHOLD_INR}; "
                    f"a flat ₹{STANDARD_DELIVERY_FEE_INR} delivery fee applies to "
                    f"orders of ₹{DELIVERY_FREE_THRESHOLD_INR} or below."
                ),
                (
                    "Estimated delivery times depend on restaurant preparation, "
                    "traffic, and your delivery zone."
                ),
                (
                    "Menu availability is controlled by each partner restaurant "
                    "and may change without notice."
                ),
            ),
        ),
        LegalSection(
            number="04",
            title="Payments",
            paragraphs=(
                (
                    "FoodVerse supports Cash On Delivery (COD) and secure Online "
                    "Payment processed via Razorpay (UPI, cards, wallets, and net "
                    "banking). FoodVerse does not store your card numbers, CVV, or "
                    "banking passwords on its servers."
                ),
            ),
        ),
        LegalSection(
            number="05",
            title="Cancellations & Refunds",
            paragraphs=(
                (
                    "Unpaid Cash On Delivery orders may be cancelled from My Orders "
                    "or Track Your Order while the order status is Pending or "
                    "Preparing. Once an online payment is completed, the order is "
                    "confirmed immediately and cannot be cancelled through the website."
                ),
            ),
        ),
        LegalSection(
            number="06",
            title="Customer Reviews & Content",
            paragraphs=(
                (
                    "Reviews may only be submitted for orders marked Delivered. By "
                    "posting a review or uploading food photos, you confirm the "
                    "content is truthful, respectful, and free from abusive or "
                    "unlawful material. We reserve the right to hide or remove "
                    "inappropriate reviews."
                ),
            ),
        ),
        LegalSection(
            number="07",
            title="Limitation of Liability",
            paragraphs=(
                (
                    "FoodVerse acts as an ordering platform connecting customers "
                    "with independent restaurants. While we strive for timely "
                    "delivery and quality service, restaurants remain responsible "
                    "for food preparation, ingredients, and allergen information."
                ),
            ),
        ),
        LegalSection(
            number="08",
            title="Changes & Contact",
            paragraphs=(
                (
                    "We may update these terms occasionally to reflect platform "
                    "improvements. Questions about these Terms & Conditions can be "
                    "sent to"
                ),
            ),
            include_contact_links=True,
        ),
    ],
)


PRIVACY_PAGE = LegalPageMeta(
    badge="🔒 Your Privacy",
    title_prefix="Privacy",
    title_accent="Policy",
    subtitle=(
        "We respect your privacy and are committed to keeping your personal "
        "information safe and transparent."
    ),
    updated_label="Last updated: December 2026",
    active_tab="privacy",
    cta_heading="Have a Privacy Question?",
    cta_description="Reach out to our team anytime and we'll be glad to assist you.",
    sections=[
        LegalSection(
            number="01",
            title="Information We Collect",
            bullets=(
                "Account Details: Username, name, and email address provided during registration.",
                "Delivery Information: Full name, phone number, address, city, state, and pincode saved for orders.",
                "Order & Review Activity: Items ordered, payment method, delivery status, ratings, review messages, and uploaded photos.",
                "Contact Inquiries: Name, email, and message submitted through the Contact Us form.",
            ),
        ),
        LegalSection(
            number="02",
            title="How We Use Your Information",
            bullets=(
                "To process, prepare, and deliver your food orders accurately.",
                "To provide live order tracking and communicate order updates.",
                "To display customer reviews and improve restaurant quality.",
                "To respond promptly to support requests and improve the FoodVerse experience.",
            ),
        ),
        LegalSection(
            number="03",
            title="Payment Security",
            paragraphs=(
                (
                    "Online payments are handled securely through Razorpay using "
                    "encrypted connections. FoodVerse never stores sensitive "
                    "payment information such as your card number, CVV, UPI PIN, "
                    "or bank password."
                ),
            ),
        ),
        LegalSection(
            number="04",
            title="Cookies & Sessions",
            paragraphs=(
                (
                    "We use essential session cookies strictly to keep you signed "
                    "in, preserve your shopping cart items, and protect form "
                    "submissions against unauthorized requests (CSRF protection)."
                ),
            ),
        ),
        LegalSection(
            number="05",
            title="Information Sharing",
            paragraphs=(
                (
                    "We do not sell or rent your personal data. Necessary order "
                    "details (such as your name, address, phone number, and items) "
                    "are shared only with partner restaurants and delivery personnel "
                    "to fulfill your order, or when required by law."
                ),
            ),
        ),
        LegalSection(
            number="06",
            title="Your Rights & Choices",
            paragraphs=(
                (
                    "You can manage your delivery addresses anytime from checkout, "
                    "and edit or delete your submitted reviews from the Reviews "
                    "page. To request account updates or data removal, please "
                    "contact us directly."
                ),
            ),
        ),
        LegalSection(
            number="07",
            title="Data Protection",
            paragraphs=(
                (
                    "We follow standard security practices including hashed "
                    "password storage, authenticated access controls, and encrypted "
                    "payment processing to safeguard your data."
                ),
            ),
        ),
        LegalSection(
            number="08",
            title="Contact Us About Privacy",
            paragraphs=(
                (
                    "If you have any questions regarding this Privacy Policy, "
                    "email us at"
                ),
            ),
            include_contact_links=True,
        ),
    ],
)


ABOUT_STORY_PARAGRAPHS: Tuple[str, ...] = (
    (
        "Started with a simple idea — making food ordering effortless and enjoyable. "
        "FoodVerse connects food lovers with their favorite local restaurants, "
        "delivering great flavors and happiness every single day."
    ),
    (
        "Whether you're craving a quick lunch, a family feast, or a late-night treat, "
        "we partner with trusted kitchens so every bite arrives just the way it should."
    ),
)

ABOUT_STATS: Tuple[StatItem, ...] = (
    StatItem("500+", "Partner Restaurants"),
    StatItem("10K+", "Happy Customers"),
    StatItem("30K+", "Orders Delivered"),
    StatItem("4.9★", "Average Rating"),
)

ABOUT_FEATURES: Tuple[FeatureItem, ...] = (
    FeatureItem(
        icon="⚡",
        title="Quick Delivery",
        description=(
            "Lightning-fast delivery from your favorite restaurants straight "
            "to your doorstep."
        ),
    ),
    FeatureItem(
        icon="🍔",
        title="Best Quality",
        description=(
            "Fresh, carefully prepared, and hygienic meals from top-rated kitchens."
        ),
    ),
    FeatureItem(
        icon="📱",
        title="Easy Ordering",
        description=(
            "Simple, smooth ordering with live tracking and secure payments."
        ),
    ),
)

ABOUT_TEAM: Tuple[TeamMember, ...] = (
    TeamMember(
        name="Manthan",
        role="Founder",
        image_path="Images/Photo.png",
        alt_text="Manthan - Founder",
    ),
    TeamMember(
        name="Developer",
        role="Backend Expert",
        image_path="Images/Photo.png",
        alt_text="Developer - Backend Expert",
    ),
    TeamMember(
        name="Designer",
        role="UI/UX Designer",
        image_path="Images/Photo.png",
        alt_text="Designer - UI/UX Designer",
    ),
)

ABOUT_HERO = {
    "badge": "✨ About FoodVerse",
    "title_prefix": "We Serve",
    "title_accent": "Taste",
    "title_suffix": ", Not Just Food",
    "description": (
        "From local favorites to trending kitchens, FoodVerse brings your favorite "
        "meals straight to your doorstep — fast, fresh, and hot."
    ),
    "image_url": (
        "https://images.unsplash.com/photo-1600891964599-f61ba0e24092"
        "?auto=format&fit=crop&w=900&q=80"
    ),
    "image_alt": "Delicious food served fresh by FoodVerse",
}

ABOUT_CTA = {
    "heading": "Hungry Already?",
    "description": (
        "Browse delicious dishes from the best restaurants near you and order "
        "in seconds."
    ),
    "button_label": "Order Now",
    "url_name": "menu",
}


AUTH_PERKS: Tuple[str, ...] = (
    "⚡ Fast Delivery",
    "🍽 Top Restaurants",
    "🔒 Secure Pay",
)
