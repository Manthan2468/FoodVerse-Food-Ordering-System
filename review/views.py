from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from orders.models import Order
from review.models import Review, ReviewImage


@login_required(login_url='/login/')
def add_review(request, id):
    order = get_object_or_404(Order, id=id, user=request.user)

    if order.order_status != 'Delivered':
        messages.error(request, 'You cannot add a review for this order at this time.')
        return redirect('my_orders')

    already_reviewed = Review.objects.filter(order=order, user=request.user).exists()

    if already_reviewed:
        messages.info(request, 'You have already reviewed this order.')
        return redirect('review_list')

    if request.method == 'POST':
        rating = request.POST.get('rating')
        review_message = request.POST.get('review_message', '').strip()
        review_images = request.FILES.getlist('review_image')

        if not rating or not rating.isdigit() or int(rating) not in range(1, 6):
            messages.error(request, 'Please select a valid star rating (1 to 5).')
            return render(request, 'add_review.html', {'page': 'Add Review', 'order': order})

        if not review_message:
            messages.error(request, 'Please write your review message.')
            return render(request, 'add_review.html', {'page': 'Add Review', 'order': order})

        review = Review.objects.create(
            user=request.user,
            order=order,
            restaurant=order.restaurant,
            rating=int(rating),
            review_message=review_message,
        )

        for img in review_images:
            ReviewImage.objects.create(review=review, image=img)

        messages.success(request, 'Review added successfully! Thank you for your feedback ❤️')
        return redirect('review_list')

    context = {
        'page': 'Add Review',
        'order': order,
    }
    return render(request, 'add_review.html', context)


@login_required(login_url='/login/')
def edit_review(request, id):
    review = get_object_or_404(Review, id=id, user=request.user)

    if request.method == 'POST':
        rating = request.POST.get('rating')
        review_message = request.POST.get('review_message', '').strip()
        uploaded_images = request.FILES.getlist('review_images') or request.FILES.getlist('review_image')

        if not rating or not rating.isdigit() or int(rating) not in range(1, 6):
            messages.error(request, 'Please select a valid star rating (1 to 5).')
            return render(request, 'edit_review.html', {'page': 'Edit Review', 'review': review})

        if not review_message:
            messages.error(request, 'Please write your review message.')
            return render(request, 'edit_review.html', {'page': 'Edit Review', 'review': review})

        review.rating = int(rating)
        review.review_message = review_message
        review.is_edited = True
        review.save()

        for img in uploaded_images:
            ReviewImage.objects.create(review=review, image=img)

        messages.success(request, 'Review updated successfully! ❤️')
        return redirect('review_list')

    context = {
        'page': 'Edit Review',
        'review': review,
    }
    return render(request, 'edit_review.html', context)


@login_required(login_url='/login/')
def delete_review(request, id):
    review = get_object_or_404(Review, id=id, user=request.user)
    review.delete()
    messages.success(request, 'Review deleted successfully.')
    return redirect('review_list')


@login_required(login_url='/login/')
def review_list(request):
    reviews = (
        Review.objects.filter(user=request.user, is_active=True)
        .select_related('restaurant', 'order', 'user')
        .prefetch_related('review_images')
        .order_by('-created_at')
    )

    context = {
        'page': 'My Reviews',
        'reviews': reviews,
    }
    return render(request, 'review_list.html', context)
