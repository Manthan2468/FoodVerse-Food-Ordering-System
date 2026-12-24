"""Comprehensive tests for cart pricing, addresses, orders, and Razorpay verification."""

import hashlib
import hmac
import json
import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from orders.forms import DeliveryAddressForm
from orders.models import Cart, CartItem, DeliveryAddress, Order
from orders.services import (
    calculate_cart_totals,
    calculate_delivery_fee,
    can_cancel_order,
    verify_razorpay_signature,
)
from products.models import Category, Product, Restaurant


def _dummy_image(name: str = "img.gif") -> SimpleUploadedFile:
    content = (
        b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
        b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00"
        b"\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
    )
    return SimpleUploadedFile(name, content, content_type="image/gif")


class PricingAndRazorpayServiceTests(TestCase):
    """Test delivery fees, tax totals, and HMAC signature validation."""

    def test_delivery_fee_thresholds(self):
        self.assertEqual(calculate_delivery_fee(Decimal("0")), Decimal("0"))
        self.assertEqual(calculate_delivery_fee(Decimal("150")), Decimal("50"))
        self.assertEqual(calculate_delivery_fee(Decimal("200")), Decimal("50"))
        self.assertEqual(calculate_delivery_fee(Decimal("200.01")), Decimal("0"))

    def test_cart_totals_calculation(self):
        low = calculate_cart_totals(Decimal("100"))
        self.assertEqual(low["delivery_charges"], 50)
        self.assertEqual(low["free_delivery_remaining"], Decimal("100"))
        self.assertEqual(low["free_delivery_pct"], 50)
        self.assertEqual(low["tax"], Decimal("5.00"))
        self.assertEqual(low["grand_total"], Decimal("155.00"))

        high = calculate_cart_totals(Decimal("300"))
        self.assertEqual(high["delivery_charges"], 0)
        self.assertEqual(high["free_delivery_remaining"], Decimal("0"))
        self.assertEqual(high["free_delivery_pct"], 100)
        self.assertEqual(high["grand_total"], Decimal("315.00"))

    @override_settings(RAZORPAY_KEY_SECRET="test_secret_123")
    def test_verify_razorpay_signature_hmac(self):
        order_id = "order_ABC123"
        payment_id = "pay_XYZ789"
        valid_sig = hmac.new(
            b"test_secret_123",
            f"{order_id}|{payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        self.assertTrue(verify_razorpay_signature(order_id, payment_id, valid_sig))
        self.assertFalse(verify_razorpay_signature(order_id, payment_id, "tampered_sig"))
        self.assertFalse(verify_razorpay_signature("", payment_id, valid_sig))


class DeliveryAddressFormTests(TestCase):
    """Ensure address form rejects blank whitespace and saves valid records."""

    def test_valid_and_invalid_address_form(self):
        valid = DeliveryAddressForm(
            data={
                "full_name": "Rohan Sharma",
                "phone": "9876543210",
                "address": "101 MG Road",
                "city": "Surat",
                "state": "Gujarat",
                "pincode": "395007",
            }
        )
        self.assertTrue(valid.is_valid(), valid.errors)

        invalid = DeliveryAddressForm(
            data={
                "full_name": "   ",
                "phone": "",
                "address": "   ",
                "city": "Surat",
                "state": "Gujarat",
                "pincode": "",
            }
        )
        self.assertFalse(invalid.is_valid())
        self.assertIn("full_name", invalid.errors)
        self.assertIn("pincode", invalid.errors)


_TEST_MEDIA_DIR = tempfile.mkdtemp(prefix="fv_orders_test_")


@override_settings(MEDIA_ROOT=_TEST_MEDIA_DIR)
class OrderFlowIntegrationTests(TestCase):
    """End-to-end tests for cart, address CRUD, COD checkout, cancellation, and authz."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_TEST_MEDIA_DIR, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="Password1",
        )
        self.other_user = User.objects.create_user(
            username="other",
            email="other@example.com",
            password="Password1",
        )
        self.cat = Category.objects.create(name="Biryani", image=_dummy_image("c.gif"))
        self.rest = Restaurant.objects.create(
            name="Royal Biryani",
            location="Surat",
            restaurant_description="Hyderabadi specials",
            rating=4.6,
            image=_dummy_image("r.gif"),
            time_to_deliver="30 min",
            opening_hours="11 AM",
            closed_hours="11 PM",
        )
        self.product = Product.objects.create(
            name="Veg Dum Biryani",
            category=self.cat,
            restaurant=self.rest,
            price=Decimal("220.00"),
            description="Aromatic basmati rice.",
            image=_dummy_image("p.gif"),
            rating=4.6,
            is_available=True,
        )
        self.address = DeliveryAddress.objects.create(
            user=self.user,
            full_name="Buyer One",
            phone="9876543210",
            address="12 Park Lane",
            city="Surat",
            state="Gujarat",
            pincode="395007",
            is_default=True,
        )
        self.cart = Cart.objects.create(user=self.user)
        self.cart_item = CartItem.objects.create(
            cart=self.cart,
            product=self.product,
            quantity=1,
        )

    def test_cart_quantity_controls(self):
        self.client.force_login(self.user)
        self.client.get(reverse("increase_quantity", kwargs={"id": self.cart_item.id}))
        self.cart_item.refresh_from_db()
        self.assertEqual(self.cart_item.quantity, 2)

        self.client.get(reverse("decrease_quantity", kwargs={"id": self.cart_item.id}))
        self.cart_item.refresh_from_db()
        self.assertEqual(self.cart_item.quantity, 1)

        self.client.get(reverse("decrease_quantity", kwargs={"id": self.cart_item.id}))
        self.assertFalse(CartItem.objects.filter(id=self.cart_item.id).exists())

    def test_cod_place_order_creates_order_and_clears_cart(self):
        self.client.force_login(self.user)
        resp = self.client.post(reverse("place_order"), {"payment": "COD"})
        order = Order.objects.get(user=self.user)
        self.assertRedirects(resp, reverse("order_success", kwargs={"id": order.id}))
        self.assertEqual(order.payment_method, "COD")
        self.assertFalse(order.is_paid)
        self.assertEqual(order.order_items.count(), 1)
        self.assertEqual(order.total_amount, Decimal("231.00"))
        self.assertFalse(CartItem.objects.filter(cart=self.cart).exists())

    def test_cancel_order_rules(self):
        cod_order = Order.objects.create(
            user=self.user,
            restaurant=self.rest,
            address=self.address,
            total_amount=Decimal("231.00"),
            delivery_fee=Decimal("0.00"),
            payment_method="COD",
            is_paid=False,
            order_status="Pending",
        )
        self.assertEqual(can_cancel_order(cod_order), (True, ""))

        paid_order = Order.objects.create(
            user=self.user,
            restaurant=self.rest,
            address=self.address,
            total_amount=Decimal("231.00"),
            delivery_fee=Decimal("0.00"),
            payment_method="Online",
            is_paid=True,
            order_status="Pending",
        )
        allowed, reason = can_cancel_order(paid_order)
        self.assertFalse(allowed)
        self.assertIn("paid", reason)

        self.client.force_login(self.user)
        self.client.get(reverse("cancel_order", kwargs={"id": cod_order.id}))
        cod_order.refresh_from_db()
        self.assertEqual(cod_order.order_status, "Cancelled")
        self.assertTrue(cod_order.is_cancelled)

    def test_other_user_cannot_access_foreign_order_or_address(self):
        order = Order.objects.create(
            user=self.user,
            restaurant=self.rest,
            address=self.address,
            total_amount=Decimal("231.00"),
            delivery_fee=Decimal("0.00"),
        )
        self.client.force_login(self.other_user)
        self.assertEqual(
            self.client.get(reverse("order_tracking", kwargs={"id": order.id})).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("update_address", kwargs={"id": self.address.id})).status_code,
            404,
        )

    @override_settings(RAZORPAY_KEY_ID="rzp_test_demo", RAZORPAY_KEY_SECRET="secret_demo")
    def test_verify_payment_rejects_unauthenticated_and_bad_method(self):
        anon = self.client.post(reverse("verify_payment"), data="{}", content_type="application/json")
        self.assertEqual(anon.status_code, 401)

        self.client.force_login(self.user)
        get_resp = self.client.get(reverse("verify_payment"))
        self.assertEqual(get_resp.status_code, 405)

        bad_ref = self.client.post(
            reverse("verify_payment"),
            data=json.dumps({"razorpay_order_id": "wrong"}),
            content_type="application/json",
        )
        self.assertEqual(bad_ref.status_code, 400)
