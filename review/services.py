from typing import Iterable, Tuple
from django.db import transaction
from orders.models import Order
from review.models import Review, ReviewImage


def check_review_eligibility(user, order: Order) -> Tuple[bool, str, str]:
    if order.order_status != "Delivered":
        return ( False, "my_orders", "You cannot add a review for this order at this time.", )
    if Review.objects.filter(order=order, user=user).exists():
        return ( False, "review_list", "You have already reviewed this order.", )
    
    return True, "", ""


def create_review_with_images(
    user,
    order: Order,
    rating: int,
    review_message: str,
    images: Iterable,
) -> Review:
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
    with transaction.atomic():
        review.rating = int(rating)
        review.review_message = review_message
        review.is_edited = True
        review.save(update_fields=["rating", "review_message", "is_edited", "updated_at"])
        for img in images:
            ReviewImage.objects.create(review=review, image=img)
    return review


def get_user_reviews(user):
    return (
        Review.objects.filter(user=user, is_active=True)
        .select_related("restaurant", "order", "user")
        .prefetch_related("review_images")
        .order_by("-created_at")
    )
