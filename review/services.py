"""Service helpers for review eligibility, persistence, and image attachments."""

from typing import Iterable, Tuple

from django.db import transaction

from orders.models import Order
from review.models import Review, ReviewImage


def check_review_eligibility(user, order: Order) -> Tuple[bool, str, str]:
    """Check whether ``user`` can submit a review for ``order``.

    Returns ``(eligible, redirect_url_name, message)``.
    """
    if order.order_status != "Delivered":
        return (
            False,
            "my_orders",
            "You cannot add a review for this order at this time.",
        )
    if Review.objects.filter(order=order, user=user).exists():
        return (
            False,
            "review_list",
            "You have already reviewed this order.",
        )
    return True, "", ""


def create_review_with_images(
    user,
    order: Order,
    rating: int,
    review_message: str,
    images: Iterable,
) -> Review:
    """Atomically save a new ``Review`` and attach any uploaded image files."""
    with transaction.atomic():
        review = Review.objects.create(
            user=user,
            order=order,
            restaurant=order.restaurant,
            rating=int(rating),
            review_message=review_message,
        )
        for img in images:
            ReviewImage.objects.create(review=review, image=img)
    return review


def update_review_with_images(
    review: Review,
    rating: int,
    review_message: str,
    images: Iterable,
) -> Review:
    """Atomically update an existing ``Review`` and append newly uploaded images."""
    with transaction.atomic():
        review.rating = int(rating)
        review.review_message = review_message
        review.is_edited = True
        review.save(update_fields=["rating", "review_message", "is_edited", "updated_at"])
        for img in images:
            ReviewImage.objects.create(review=review, image=img)
    return review


def get_user_reviews(user):
    """Return active reviews authored by ``user`` with related objects prefetched."""
    return (
        Review.objects.filter(user=user, is_active=True)
        .select_related("restaurant", "order", "user")
        .prefetch_related("review_images")
        .order_by("-created_at")
    )
