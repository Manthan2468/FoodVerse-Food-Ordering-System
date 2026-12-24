"""Tests for product selectors, browsing views, search, and cart addition."""

import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from orders.models import CartItem
from products.models import Category, Product, Restaurant
from products.selectors import (
    filter_menu_items,
    filter_popular_dishes,
    resolve_category_filter,
    search_restaurants,
)


def _dummy_image(name: str = "sample.gif") -> SimpleUploadedFile:
    content = (
        b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
        b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00"
        b"\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
    )
    return SimpleUploadedFile(name, content, content_type="image/gif")


_TEST_MEDIA_DIR = tempfile.mkdtemp(prefix="fv_products_test_")


@override_settings(MEDIA_ROOT=_TEST_MEDIA_DIR)
class ProductSelectorAndViewTests(TestCase):
    """Verify product filtering selectors and authenticated catalog views."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_TEST_MEDIA_DIR, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(
            username="foodie",
            email="foodie@example.com",
            password="Password1",
        )
        self.cat_pizza = Category.objects.create(name="Pizza", image=_dummy_image("cat1.gif"))
        self.cat_empty = Category.objects.create(name="Sushi", image=_dummy_image("cat2.gif"))
        self.rest_one = Restaurant.objects.create(
            name="Oven Story",
            location="Vesu, Surat",
            restaurant_description="Artisan wood-fired pizzas.",
            rating=4.7,
            image=_dummy_image("rest1.gif"),
            time_to_deliver="25 min",
            opening_hours="10:00 AM",
            closed_hours="11:00 PM",
        )
        self.rest_two = Restaurant.objects.create(
            name="Spice Route",
            location="Adajan, Surat",
            restaurant_description="Authentic Indian curries.",
            rating=4.3,
            image=_dummy_image("rest2.gif"),
            time_to_deliver="35 min",
            opening_hours="11:00 AM",
            closed_hours="10:30 PM",
        )
        self.pizza = Product.objects.create(
            name="Margherita Pizza",
            category=self.cat_pizza,
            restaurant=self.rest_one,
            price=Decimal("249.00"),
            description="Classic mozzarella and fresh basil.",
            image=_dummy_image("prod1.gif"),
            rating=4.8,
            is_available=True,
            is_popular=True,
        )
        self.unavailable_pizza = Product.objects.create(
            name="Seasonal Truffle Pizza",
            category=self.cat_pizza,
            restaurant=self.rest_one,
            price=Decimal("399.00"),
            description="Limited batch truffle pizza.",
            image=_dummy_image("prod2.gif"),
            rating=4.9,
            is_available=False,
            is_popular=True,
        )

    def test_resolve_category_filter(self):
        self.assertEqual(resolve_category_filter("abc"), (None, ""))
        self.assertEqual(resolve_category_filter(""), (None, ""))
        self.assertEqual(
            resolve_category_filter(str(self.cat_pizza.id)),
            (self.cat_pizza.id, "Pizza"),
        )

    def test_search_restaurants_filters_fields(self):
        self.assertEqual(list(search_restaurants("Vesu")), [self.rest_one])
        self.assertEqual(list(search_restaurants("curries")), [self.rest_two])
        self.assertEqual(list(search_restaurants("")), [self.rest_one, self.rest_two])

    def test_filter_popular_dishes_and_empty_fallback(self):
        dishes, active_id, active_name, suggested = filter_popular_dishes(str(self.cat_pizza.id))
        self.assertEqual(active_id, self.cat_pizza.id)
        self.assertEqual(active_name, "Pizza")
        self.assertEqual(list(dishes), [self.pizza])
        self.assertEqual(suggested, [])

        empty_dishes, _, _, empty_suggested = filter_popular_dishes(str(self.cat_empty.id))
        self.assertEqual(list(empty_dishes), [])
        self.assertEqual(empty_suggested, [self.pizza])

    def test_filter_menu_items_matches_products_and_restaurants(self):
        result = filter_menu_items("Oven", "")
        self.assertIn(self.pizza, list(result["menu"]))
        self.assertIn(self.rest_one, list(result["matched_restaurants"]))

        miss = filter_menu_items("nonexistentdishxyz", "")
        self.assertEqual(list(miss["menu"]), [])
        self.assertEqual(miss["suggested_products"], [self.pizza])

    def test_views_require_authentication(self):
        for url in (
            reverse("menu"),
            reverse("restaurant"),
            reverse("popular_dishes"),
            reverse("Category"),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn("/login/", resp["Location"])

    def test_add_item_cart_creates_and_increments(self):
        self.client.force_login(self.user)
        url = reverse("add_item_cart", kwargs={"id": self.pizza.id})
        self.client.get(url)
        item = CartItem.objects.get(cart__user=self.user, product=self.pizza)
        self.assertEqual(item.quantity, 1)

        self.client.get(url)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)

    def test_add_unavailable_item_does_not_create_cart_item(self):
        self.client.force_login(self.user)
        self.client.get(reverse("add_item_cart", kwargs={"id": self.unavailable_pizza.id}))
        self.assertFalse(
            CartItem.objects.filter(cart__user=self.user, product=self.unavailable_pizza).exists()
        )
