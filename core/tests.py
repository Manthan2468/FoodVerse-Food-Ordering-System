"""Comprehensive unit and view tests for the FoodVerse ``core`` app."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.template import Context, Template
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from core.content import (
    ABOUT_FEATURES,
    ABOUT_STATS,
    ABOUT_TEAM,
    CONTACT_ITEMS,
    FOOTER_COLUMNS,
    LEGAL_TABS,
    PRIVACY_PAGE,
    TERMS_PAGE,
)
from core.context_processors import (
    DEFAULT_CATEGORY_EMOJI,
    get_category_emoji,
    global_data,
)
from core.forms import ContactForm
from core.models import DeliveryZone, FAQ
from core.templatetags.foodverse_tags import (
    alert_variant,
    format_currency,
    order_step,
    star_icons,
    status_class,
)


class CoreContentStructureTests(TestCase):
    """Ensure structured content definitions remain complete and valid."""

    def test_legal_pages_contain_numbered_sections(self):
        for page in (TERMS_PAGE, PRIVACY_PAGE):
            self.assertEqual(len(page.sections), 8)
            numbers = [sec.number for sec in page.sections]
            self.assertEqual(numbers, [f"{i:02d}" for i in range(1, 9)])
            self.assertTrue(page.sections[-1].include_contact_links)

    def test_legal_tabs_match_expected_route_names(self):
        url_names = [tab["url_name"] for tab in LEGAL_TABS]
        self.assertEqual(url_names, ["terms", "privacy_policy", "faqs"])
        for name in url_names:
            self.assertTrue(reverse(name))

    def test_about_and_contact_metadata_populated(self):
        self.assertGreaterEqual(len(ABOUT_STATS), 4)
        self.assertGreaterEqual(len(ABOUT_FEATURES), 3)
        self.assertGreaterEqual(len(ABOUT_TEAM), 3)
        self.assertGreaterEqual(len(CONTACT_ITEMS), 4)
        self.assertEqual(len(FOOTER_COLUMNS), 3)


class CoreHelperAndTemplateTagTests(TestCase):
    """Verify category emoji lookup, formatting filters, and template tags."""

    def test_category_emoji_lookup(self):
        self.assertEqual(get_category_emoji("Pizza"), "🍕")
        self.assertEqual(get_category_emoji("  burgers "), "🍔")
        self.assertEqual(get_category_emoji("Unknown Cuisine"), DEFAULT_CATEGORY_EMOJI)
        self.assertEqual(get_category_emoji(""), DEFAULT_CATEGORY_EMOJI)

    def test_currency_filter(self):
        self.assertEqual(format_currency(Decimal("250.00")), "₹250")
        self.assertEqual(format_currency(Decimal("199.50")), "₹199.50")
        self.assertEqual(format_currency("invalid"), "₹0")
        self.assertEqual(format_currency(42, symbol="$"), "$42")

    def test_status_and_step_filters(self):
        self.assertEqual(status_class("Delivered"), "status-delivered")
        self.assertEqual(status_class("Cancelled"), "status-cancelled")
        self.assertEqual(status_class("SomethingElse"), "status-pending")
        self.assertEqual(order_step("Pending"), 1)
        self.assertEqual(order_step("Preparing"), 2)
        self.assertEqual(order_step("Out for Delivery"), 3)
        self.assertEqual(order_step("Delivered"), 4)
        self.assertEqual(order_step("Cancelled"), 0)

    def test_star_icons_clamping(self):
        self.assertEqual(star_icons(5), "★★★★★")
        self.assertEqual(star_icons(3), "★★★☆☆")
        self.assertEqual(star_icons(0), "☆☆☆☆☆")
        self.assertEqual(star_icons(9), "★★★★★")
        self.assertEqual(star_icons("bad"), "☆☆☆☆☆")

    def test_alert_variant_normalization(self):
        self.assertEqual(alert_variant("error"), "is-error")
        self.assertEqual(alert_variant("debug success"), "is-success")
        self.assertEqual(alert_variant("warning"), "is-warning")
        self.assertEqual(alert_variant("info"), "is-info")
        self.assertEqual(alert_variant(""), "is-info")

    def test_query_string_tag_preserves_and_overrides_params(self):
        factory = RequestFactory()
        request = factory.get("/faqs/?q=delivery&category=Orders")
        tpl = Template("{% load foodverse_tags %}{% query_string category='Payments' %}")
        rendered = tpl.render(Context({"request": request}))
        self.assertIn("q=delivery", rendered)
        self.assertIn("category=Payments", rendered)


class ContactFormTests(TestCase):
    """Validate contact form fields and email formatting."""

    def test_valid_contact_form(self):
        form = ContactForm(
            data={
                "name": "  Aarav Mehta  ",
                "email": "aarav@example.com",
                "message": "Great service and fast delivery!",
            }
        )
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["name"], "Aarav Mehta")
        subject, body = form.build_email_payload()
        self.assertIn("Aarav Mehta", subject)
        self.assertIn("aarav@example.com", body)
        self.assertIn("Great service", body)

    def test_blank_whitespace_contact_form_fails(self):
        form = ContactForm(
            data={
                "name": "   ",
                "email": "not-an-email",
                "message": "   ",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)
        self.assertIn("email", form.errors)
        self.assertIn("message", form.errors)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="sender@foodverse.test",
        CONTACT_RECIPIENT_EMAIL="inbox@foodverse.test",
    )
    def test_send_inquiry_dispatches_email(self):
        form = ContactForm(
            data={
                "name": "Priya Patel",
                "email": "priya@example.com",
                "message": "Do you deliver late night?",
            }
        )
        self.assertTrue(form.is_valid())
        form.send_inquiry()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["inbox@foodverse.test"])
        self.assertIn("Priya Patel", mail.outbox[0].subject)


class CoreViewTests(TestCase):
    """Integration tests for public FoodVerse core views."""

    def setUp(self):
        self.faq_orders = FAQ.objects.create(
            question="How do I cancel an order?",
            answer="Open My Orders and click cancel.",
            category="Orders",
            order=1,
            is_active=True,
        )
        self.faq_delivery = FAQ.objects.create(
            question="What is the delivery fee?",
            answer="Free above 200 INR, otherwise 50 INR.",
            category="Delivery",
            order=2,
            is_active=True,
        )
        self.faq_hidden = FAQ.objects.create(
            question="Internal hidden FAQ?",
            answer="Should not appear.",
            category="General",
            order=3,
            is_active=False,
        )
        self.zone_vesu = DeliveryZone.objects.create(
            area_name="Vesu",
            city="Surat",
            pincode="395007",
            estimated_time="25-35 min",
            delivery_fee=Decimal("50.00"),
            free_delivery_above=Decimal("200.00"),
            is_active=True,
        )
        self.zone_adajan = DeliveryZone.objects.create(
            area_name="Adajan",
            city="Surat",
            pincode="395009",
            estimated_time="30-40 min",
            delivery_fee=Decimal("50.00"),
            free_delivery_above=Decimal("200.00"),
            is_active=True,
        )
        self.zone_inactive = DeliveryZone.objects.create(
            area_name="Inactive Area",
            city="Surat",
            pincode="395099",
            is_active=False,
        )

    def test_about_page_renders_structured_content(self):
        response = self.client.get(reverse("about"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Our Story")
        self.assertContains(response, "Quick Delivery")
        self.assertContains(response, "Manthan")

    def test_terms_and_privacy_pages_render_all_clauses(self):
        terms_resp = self.client.get(reverse("terms"))
        self.assertEqual(terms_resp.status_code, 200)
        self.assertContains(terms_resp, "Acceptance of Terms")
        self.assertContains(terms_resp, "free on orders above ₹200")

        privacy_resp = self.client.get(reverse("privacy_policy"))
        self.assertEqual(privacy_resp.status_code, 200)
        self.assertContains(privacy_resp, "Information We Collect")
        self.assertContains(privacy_resp, "Razorpay")

    def test_faqs_filter_by_category_and_query(self):
        all_resp = self.client.get(reverse("faqs"))
        self.assertEqual(all_resp.status_code, 200)
        self.assertContains(all_resp, self.faq_orders.question)
        self.assertContains(all_resp, self.faq_delivery.question)
        self.assertNotContains(all_resp, self.faq_hidden.question)

        cat_resp = self.client.get(reverse("faqs"), {"category": "Orders"})
        self.assertContains(cat_resp, self.faq_orders.question)
        self.assertNotContains(cat_resp, self.faq_delivery.question)

        search_resp = self.client.get(reverse("faqs"), {"q": "200 INR"})
        self.assertContains(search_resp, self.faq_delivery.question)
        self.assertNotContains(search_resp, self.faq_orders.question)

    def test_delivery_zones_search_and_counts(self):
        resp = self.client.get(reverse("delivery_zones"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["total_zones"], 2)
        self.assertNotContains(resp, "Inactive Area")

        pin_resp = self.client.get(reverse("delivery_zones"), {"q": "395007"})
        self.assertTrue(pin_resp.context["checked"])
        self.assertContains(pin_resp, "Vesu")
        self.assertNotContains(pin_resp, "Adajan")

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="noreply@foodverse.test",
        CONTACT_RECIPIENT_EMAIL="support@foodverse.test",
    )
    def test_contact_post_valid_and_invalid(self):
        bad_resp = self.client.post(
            reverse("contact"),
            {"name": "", "email": "bad", "message": ""},
            follow=True,
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

        ok_resp = self.client.post(
            reverse("contact"),
            {
                "name": "Dev",
                "email": "dev@example.com",
                "message": "Love FoodVerse!",
            },
            follow=True,
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_logout_redirects_to_login(self):
        user = User.objects.create_user(username="u1", email="u1@test.com", password="Password1")
        self.client.force_login(user)
        resp = self.client.get(reverse("logout"))
        self.assertRedirects(resp, "/login/", fetch_redirect_response=False)

    def test_global_data_context_processor_anonymous(self):
        request = RequestFactory().get("/")
        request.user = None
        ctx = global_data(request)
        self.assertEqual(ctx["number_of_cart_items"], 0)
        self.assertIn("footer_columns", ctx)
