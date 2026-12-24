"""Views for creating, editing, deleting, and listing customer reviews."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from orders.models import Order
from review.models import Review

from .forms import ReviewForm
from .services import (
    check_review_eligibility,
    create_review_with_images,
    get_user_reviews,
    update_review_with_images,
)


@login_required(login_url="/login/")
def add_review(request, id):
    """Allow customers to review a delivered order once."""
    order = get_object_or_404(Order, id=id, user=request.user)
    eligible, redirect_name, msg = check_review_eligibility(request.user, order)
    if not eligible:
        if redirect_name == "review_list":
            messages.info(request, msg)
        else:
            messages.error(request, msg)
        return redirect(redirect_name)

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if not form.is_valid():
            error_msg = next(iter(form.errors.values()))[0]
            messages.error(request, error_msg)
            return render(
                request,
                "add_review.html",
                {"page": "Add Review", "order": order, "form": form},
            )

        create_review_with_images(
            user=request.user,
            order=order,
            rating=form.cleaned_data["rating"],
            review_message=form.cleaned_data["review_message"],
            images=request.FILES.getlist("review_image"),
        )
        messages.success(
            request,
            "Review added successfully! Thank you for your feedback ❤️",
        )
        return redirect("review_list")

    return render(
        request,
        "add_review.html",
        {"page": "Add Review", "order": order, "form": ReviewForm()},
    )


@login_required(login_url="/login/")
def edit_review(request, id):
    """Allow customers to update an existing review and append more images."""
    review = get_object_or_404(Review, id=id, user=request.user)

    if request.method == "POST":
        form = ReviewForm(request.POST, instance=review)
        if not form.is_valid():
            error_msg = next(iter(form.errors.values()))[0]
            messages.error(request, error_msg)
            return render(
                request,
                "edit_review.html",
                {"page": "Edit Review", "review": review, "form": form},
            )

        uploaded_images = request.FILES.getlist("review_images") or request.FILES.getlist(
            "review_image"
        )
        update_review_with_images(
            review=review,
            rating=form.cleaned_data["rating"],
            review_message=form.cleaned_data["review_message"],
            images=uploaded_images,
        )
        messages.success(request, "Review updated successfully! ❤️")
        return redirect("review_list")

    return render(
        request,
        "edit_review.html",
        {"page": "Edit Review", "review": review, "form": ReviewForm(instance=review)},
    )


@login_required(login_url="/login/")
def delete_review(request, id):
    """Delete a review owned by the signed-in user."""
    review = get_object_or_404(Review, id=id, user=request.user)
    review.delete()
    messages.success(request, "Review deleted successfully.")
    return redirect("review_list")


@login_required(login_url="/login/")
def review_list(request):
    """List all active reviews authored by the signed-in user."""
    return render(
        request,
        "review_list.html",
        {
            "page": "My Reviews",
            "reviews": get_user_reviews(request.user),
        },
    )
