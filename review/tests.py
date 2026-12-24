"""Tests for customer review eligibility, forms, CRUD views, and ownership."""

import shutil
import tempfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from orders.models import DeliveryAddress, Order
from products.models import Category, Restaurant
from review.forms import ReviewForm
from review.models import Review
from review.services import check_review_eligibility


def _dummy_image(name: str = "r.gif") -> SimpleUploadedFile:
    content = (
        b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00"
        b"\xff\xff\xff!\xf9\x04\x01\x00\x00\x00\x00,\x00"
        b"\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
    )
    return SimpleUploadedFile(name, content, content_type="image/gif")


_TEST_MEDIA_DIR = tempfile.mkdtemp(prefix="fv_review_test_")


@override_settings(MEDIA_ROOT=_TEST_MEDIA_DIR)
class ReviewWorkflowTests(TestCase):
    """Test review form validation, eligibility checks, and CRUD permissions."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_TEST_MEDIA_DIR, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(
            username="reviewer",
            email="reviewer@example.com",
            password="Password1",
        )
        self.other_user = User.objects.create_user(
            username="stranger",
            email="stranger@example.com",
            password="Password1",
        )
        self.category = Category.objects.create(name="Pasta", image=_dummy_image("c.gif"))
        self.restaurant = Restaurant.objects.create(
            name="Pasta House",
            location="Surat",
            restaurant_description="Fresh handmade pasta",
            rating=4.5,
            image=_dummy_image("rest.gif"),
            time_to_deliver="25 min",
            opening_hours="11 AM",
            closed_hours="10 PM",
        )
        self.address = DeliveryAddress.objects.create(
            user=self.user,
            full_name="Reviewer",
            phone="9876543210",
            address="55 Main St",
            city="Surat",
            state="Gujarat",
            pincode="395007",
            is_default=True,
        )
        self.pending_order = Order.objects.create(
            user=self.user,
            restaurant=self.restaurant,
            address=self.address,
            total_amount=Decimal("250.00"),
            delivery_fee=Decimal("0.00"),
            order_status="Pending",
        )
        self.delivered_order = Order.objects.create(
            user=self.user,
            restaurant=self.restaurant,
            address=self.address,
            total_amount=Decimal("320.00"),
            delivery_fee=Decimal("0.00"),
            order_status="Delivered",
        )

    def test_review_form_validation(self):
        self.assertTrue(ReviewForm(data={"rating": 5, "review_message": "Delicious!"}).is_valid())
        self.assertFalse(ReviewForm(data={"rating": 9, "review_message": "Invalid"}).is_valid())
        self.assertFalse(ReviewForm(data={"rating": 4, "review_message": "   "}).is_valid())

    def test_review_eligibility_rules(self):
        eligible, target, _ = check_review_eligibility(self.user, self.pending_order)
        self.assertFalse(eligible)
        self.assertEqual(target, "my_orders")

        eligible, _, _ = check_review_eligibility(self.user, self.delivered_order)
        self.assertTrue(eligible)

        Review.objects.create(
            user=self.user,
            order=self.delivered_order,
            restaurant=self.restaurant,
            rating=5,
            review_message="Loved it!",
        )
        eligible, target, _ = check_review_eligibility(self.user, self.delivered_order)
        self.assertFalse(eligible)
        self.assertEqual(target, "review_list")

    def test_add_edit_delete_review_flow(self):
        self.client.force_login(self.user)

        add_url = reverse("add_review", kwargs={"id": self.delivered_order.id})
        resp = self.client.post(add_url, {"rating": 5, "review_message": "Amazing food!"})
        self.assertRedirects(resp, reverse("review_list"))
        review = Review.objects.get(order=self.delivered_order, user=self.user)
        self.assertFalse(review.is_edited)

        edit_url = reverse("edit_review", kwargs={"id": review.id})
        edit_resp = self.client.post(edit_url, {"rating": 4, "review_message": "Still great!"})
        self.assertRedirects(edit_resp, reverse("review_list"))
        review.refresh_from_db()
        self.assertEqual(review.rating, 4)
        self.assertTrue(review.is_edited)

        # Ownership protection
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("delete_review", kwargs={"id": review.id})).status_code,
            404,
        )

        # Owner can delete
        self.client.force_login(self.user)
        del_resp = self.client.get(reverse("delete_review", kwargs={"id": review.id}))
        self.assertRedirects(del_resp, reverse("review_list"))
        self.assertFalse(Review.objects.filter(id=review.id).exists())
