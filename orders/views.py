import base64
import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Case, When, Value, IntegerField
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from .models import Cart, CartItem, DeliveryAddress, Order, OrderItem
from review.models import Review

try:
    import razorpay
except ImportError:
    razorpay = None

logger = logging.getLogger(__name__)


def _create_razorpay_order(amount_paise, receipt):
    """Create a Razorpay order via SDK if installed, otherwise via Razorpay REST API (stdlib)."""
    payload = {
        "amount": int(amount_paise),
        "currency": "INR",
        "receipt": str(receipt)[:40],
        "payment_capture": 1,
    }
    if razorpay is not None:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        return client.order.create(payload)

    auth_raw = f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode("utf-8")
    auth_header = base64.b64encode(auth_raw).decode("ascii")
    req = urllib.request.Request(
        "https://api.razorpay.com/v1/orders",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Basic {auth_header}",
            "Content-Type": "application/json",
            "User-Agent": "FoodVerse-Django/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _verify_razorpay_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
    """Verify Razorpay payment signature using HMAC-SHA256."""
    if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
        return False
    if razorpay is not None:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        client.utility.verify_payment_signature({
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": razorpay_payment_id,
            "razorpay_signature": razorpay_signature,
        })
        return True
    message = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    secret = str(settings.RAZORPAY_KEY_SECRET).encode("utf-8")
    expected = hmac.new(secret, message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, str(razorpay_signature))


# Create your views here.

def user_check(request):
    if not request.user.is_authenticated:
        return redirect('login')

def cart_summery(request):
    cart, created = Cart.objects.get_or_create(user=request.user)
    cart_items = CartItem.objects.filter(cart=cart).select_related('product__restaurant', 'product__category')
    subtotal = Decimal('0')
    total_quantity = 0
    for item in cart_items:
        subtotal += item.product.price * item.quantity
        total_quantity += item.quantity
    free_delivery_threshold = Decimal('200')
    delivery_charges = 50
    if subtotal > free_delivery_threshold or subtotal == 0:
        delivery_charges = 0
    free_delivery_remaining = max(Decimal('0'), free_delivery_threshold - subtotal) if subtotal > 0 else Decimal('0')
    tax = subtotal * Decimal('0.05')
    grand_total = subtotal + delivery_charges + tax
    return {
        'cart_items': cart_items,
        'total_quantity': total_quantity,
        'subtotal': subtotal,
        'delivery_charges': delivery_charges,
        'free_delivery_remaining': free_delivery_remaining,
        'free_delivery_pct': min(100, int((subtotal / free_delivery_threshold) * 100)) if subtotal > 0 else 0,
        'tax': tax,
        'grand_total': grand_total,
    }


def _clear_user_cart(request):
    """Delete all cart items for the signed-in user and clear stale payment session keys."""
    CartItem.objects.filter(cart__user=request.user).delete()
    request.session.pop('order_id', None)
    request.session.pop('razorpay_order_id', None)
    request.session.pop('pending_online_order', None)


@never_cache
def cart_page(request):
    if not request.user.is_authenticated:
        return redirect('login')
    context = cart_summery(request)
    context['page'] = 'Cart'
    return render(request, 'cart.html', context)

def increase_quantity(request, id):
    if request.user.is_authenticated:
        cart_items = get_object_or_404(CartItem, id = id, cart__user=request.user)
        cart_items.quantity += 1
        cart_items.save()
    return redirect('cart_page')

def decrease_quantity(request, id):
    if request.user.is_authenticated:
        cart_items = get_object_or_404(CartItem, id = id, cart__user=request.user)
        if cart_items.quantity > 1:
            cart_items.quantity -= 1
            cart_items.save()
        else:
            cart_items.delete()
    return redirect('cart_page')

def remove_item(request, id):
    if request.user.is_authenticated:
        cart_items = get_object_or_404(CartItem, id = id, cart__user=request.user)
        cart_items.delete()
    return redirect('cart_page')

@never_cache
def checkout(request):
    if not request.user.is_authenticated:
        return redirect('login')
    context = cart_summery(request)
    if not context['cart_items'].exists():
        messages.info(request, 'Your cart is empty. Add items before checking out.')
        return redirect('cart_page')
    address = DeliveryAddress.objects.filter(user=request.user, is_default=True).first()
    context['page'] = 'Checkout'
    context['address'] = address
    return render(request, 'checkout.html', context)


@never_cache
def place_order(request):
    if not request.user.is_authenticated:
        return redirect('login')
    user = request.user

    if request.method == 'POST':
        payment_method = request.POST.get('payment', 'COD').upper()
        cart, _ = Cart.objects.get_or_create(user=user)
        cart_items = list(CartItem.objects.filter(cart=cart).select_related('product__restaurant'))

        if not cart_items:
            messages.info(request, 'Your cart is empty. Add items before placing an order.')
            return redirect('cart_page')

        address = DeliveryAddress.objects.filter(user=user, is_default=True).first()
        if not address:
            messages.warning(request, 'Please select or add a delivery address before placing your order.')
            return redirect('change_address')

        cart_data = cart_summery(request)
        grand_total = cart_data['grand_total'].quantize(Decimal('0.01'))
        delivery_fee = Decimal(str(cart_data['delivery_charges'])).quantize(Decimal('0.01'))
        restaurant = cart_items[0].product.restaurant

        # Cash On Delivery: create Order immediately and clear cart
        if payment_method == "COD":
            with transaction.atomic():
                order = Order.objects.create(
                    user=user,
                    restaurant=restaurant,
                    address=address,
                    total_amount=grand_total,
                    delivery_fee=delivery_fee,
                    payment_method='COD',
                    is_paid=False,
                )
                for item in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        quantity=item.quantity,
                        price=item.product.price,
                    )
                _clear_user_cart(request)
            messages.success(request, f'Order #{order.id} placed successfully with Cash On Delivery!')
            return redirect('order_success', id=order.id)

        # Online Payment (Razorpay): DO NOT create Order or clear cart until payment is verified!
        amount_paise = int((grand_total * 100).quantize(Decimal('1')))
        is_test_mode = settings.DEBUG or str(settings.RAZORPAY_KEY_ID).startswith('rzp_test_')
        razorpay_fallback = False
        razorpay_error = ''
        receipt = f"fv_{user.id}_{int(amount_paise)}"

        try:
            payment = _create_razorpay_order(amount_paise, receipt)
        except Exception as exc:
            logger.exception('Razorpay order creation failed for user %s', user.id)
            if is_test_mode:
                razorpay_fallback = True
                razorpay_error = str(exc)
                payment = {
                    "id": f"order_TEST_{user.id}_{amount_paise}",
                    "amount": amount_paise,
                    "currency": "INR",
                }
            else:
                messages.error(request, 'Unable to initiate online payment right now. Please try again.')
                return redirect('checkout')

        items_snapshot = [
            {
                'product_id': item.product.id,
                'name': item.product.name,
                'quantity': item.quantity,
                'price': str(item.product.price),
                'line_total': str((item.product.price * item.quantity).quantize(Decimal('0.01'))),
            }
            for item in cart_items
        ]

        # Store pending snapshot in session — DB Order is created ONLY after verify_payment succeeds
        request.session['pending_online_order'] = {
            'user_id': user.id,
            'restaurant_id': restaurant.id,
            'address_id': address.id,
            'subtotal': str(cart_data['subtotal'].quantize(Decimal('0.01'))),
            'delivery_charges': str(delivery_fee),
            'tax': str(cart_data['tax'].quantize(Decimal('0.01'))),
            'grand_total': str(grand_total),
            'amount_paise': amount_paise,
            'razorpay_order_id': payment['id'],
            'razorpay_fallback': razorpay_fallback,
            'items': items_snapshot,
        }
        request.session['razorpay_order_id'] = payment['id']

        context = {
            'page': 'Complete Payment',
            'payment': payment,
            'razorpay_key': settings.RAZORPAY_KEY_ID,
            'amount': grand_total,
            'subtotal': cart_data['subtotal'],
            'delivery_charges': delivery_fee,
            'tax': cart_data['tax'],
            'items_snapshot': items_snapshot,
            'restaurant': restaurant,
            'address': address,
            'is_test_mode': is_test_mode,
            'razorpay_fallback': razorpay_fallback,
            'razorpay_error': razorpay_error,
        }
        return render(request, 'razorpay_payment.html', context)

    return redirect('cart_page')


def verify_payment(request):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'failed', 'error': 'Authentication required'}, status=401)

    if request.method != 'POST':
        return JsonResponse({'status': 'failed', 'error': 'Invalid request method'}, status=405)

    try:
        data = json.loads(request.body)
    except (ValueError, TypeError):
        return JsonResponse({'status': 'failed', 'error': 'Invalid JSON payload'}, status=400)

    pending = request.session.get('pending_online_order')
    if not pending or pending.get('user_id') != request.user.id:
        return JsonResponse({'status': 'failed', 'error': 'No pending online payment found. Please try checkout again.'}, status=400)

    is_test_mode = settings.DEBUG or str(settings.RAZORPAY_KEY_ID).startswith('rzp_test_')
    expected_rzp_order_id = pending.get('razorpay_order_id')

    verified = False
    if data.get('test_mode') and is_test_mode and pending.get('razorpay_fallback'):
        verified = True
    else:
        rzp_order_id = data.get('razorpay_order_id', '')
        rzp_payment_id = data.get('razorpay_payment_id', '')
        rzp_signature = data.get('razorpay_signature', '')

        if not rzp_order_id or rzp_order_id != expected_rzp_order_id:
            return JsonResponse({'status': 'failed', 'error': 'Order reference mismatch. Payment not verified.'}, status=400)

        try:
            verified = _verify_razorpay_signature(rzp_order_id, rzp_payment_id, rzp_signature)
        except Exception as exc:
            logger.exception('Razorpay signature verification failed for user %s', request.user.id)
            return JsonResponse({'status': 'failed', 'error': str(exc)}, status=400)

    if not verified:
        return JsonResponse({'status': 'failed', 'error': 'Payment signature verification failed.'}, status=400)

    # Create Order + OrderItems and clear Cart ONLY NOW that payment is verified!
    try:
        with transaction.atomic():
            address = DeliveryAddress.objects.get(id=pending['address_id'], user=request.user)
            cart_items = list(CartItem.objects.filter(cart__user=request.user).select_related('product__restaurant'))
            if not cart_items:
                return JsonResponse({'status': 'failed', 'error': 'Your cart is already empty.'}, status=400)

            restaurant_id = pending.get('restaurant_id') or cart_items[0].product.restaurant_id
            order = Order.objects.create(
                user=request.user,
                restaurant_id=restaurant_id,
                address=address,
                total_amount=Decimal(pending['grand_total']),
                delivery_fee=Decimal(pending['delivery_charges']),
                payment_method='Online',
                is_paid=True,
                order_status='Pending',
            )
            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    quantity=item.quantity,
                    price=item.product.price,
                )
            _clear_user_cart(request)
    except DeliveryAddress.DoesNotExist:
        return JsonResponse({'status': 'failed', 'error': 'Delivery address no longer exists.'}, status=400)

    messages.success(request, f'Payment successful! Order #{order.id} has been placed.')
    return JsonResponse({'status': 'success', 'order_id': order.id})


def order_success(request, id):
    if not request.user.is_authenticated:
        return redirect('login')
    order = get_object_or_404(Order, id=id, user=request.user)
    _clear_user_cart(request)
    context = {
        'page': 'Order Success',
        'order': order,
    }
    return render(request, 'order_success.html', context)

def my_orders(request):
    if not request.user.is_authenticated:
        return redirect('login')

    orders = (
        Order.objects.filter(user=request.user)
        .select_related('restaurant')
        .prefetch_related('order_items__product')
        .annotate(
            cancelled_sort=Case(
                When(order_status='Cancelled', then=Value(1)),
                When(is_cancelled=True, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        )
        .order_by('cancelled_sort', '-id')
    )

    # Map order_id -> review_id in a single query
    user_reviews = dict(
        Review.objects.filter(user=request.user).values_list('order_id', 'id')
    )

    orders = list(orders)
    for order in orders:
        review_id = user_reviews.get(order.id)
        order.review_exists = review_id is not None
        order.review_id = review_id

    context = {
        'page': 'My Orders',
        'orders': orders,
    }
    return render(request, 'my_orders.html', context)
# Address Data Functions

def change_address(request):
    if not request.user.is_authenticated:
        return redirect('login')
    address = DeliveryAddress.objects.filter(user=request.user).order_by('-is_default')
    context = {
        'page': 'Change Address',
        'addresses': address,
    }
    return render(request,'change_address.html',context)

def add_new_address(request):
    if not request.user.is_authenticated:
        return redirect('login')
    has_existing = DeliveryAddress.objects.filter(user=request.user).exists()
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        street = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        pincode = request.POST.get('pincode', '').strip()
        make_default = request.POST.get('is_default') == 'on' or not has_existing

        if not all([full_name, phone, street, city, state, pincode]):
            messages.error(request, 'Please fill in all required address fields.')
            return render(request, 'add_new_address.html', {
                'page': 'Add New Address',
                'default_checked': make_default,
                'form_data': {
                    'full_name': full_name,
                    'phone': phone,
                    'address': street,
                    'city': city,
                    'state': state,
                    'pincode': pincode,
                },
            })

        if make_default:
            DeliveryAddress.objects.filter(user=request.user).update(is_default=False)

        DeliveryAddress.objects.create(
            user=request.user,
            full_name=full_name,
            phone=phone,
            address=street,
            city=city,
            state=state,
            pincode=pincode,
            is_default=make_default,
        )
        messages.success(request, 'Delivery address saved successfully.')
        return redirect('change_address')
    context = {
        'page': 'Add New Address',
        'default_checked': not has_existing,
    }
    return render(request, 'add_new_address.html', context=context)


def make_default_address(request, id):
    if not request.user.is_authenticated:
        return redirect('login')
    DeliveryAddress.objects.filter(user=request.user).update(is_default=False)
    address = get_object_or_404(DeliveryAddress, id=id, user=request.user)
    address.is_default = True
    address.save()
    messages.success(request, 'Default delivery address updated.')
    return redirect('change_address')


def update_address(request, id):
    if not request.user.is_authenticated:
        return redirect('login')
    address = get_object_or_404(DeliveryAddress, id=id, user=request.user)

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        phone = request.POST.get('phone', '').strip()
        street = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        pincode = request.POST.get('pincode', '').strip()
        if not all([full_name, phone, street, city, state, pincode]):
            messages.error(request, 'Please fill in all required address fields.')
            return render(request, 'update_address.html', {'page': 'Update Address', 'address': address})
        address.full_name = full_name
        address.phone = phone
        address.address = street
        address.city = city
        address.state = state
        address.pincode = pincode
        address.save()
        messages.success(request, 'Delivery address updated.')
        return redirect('change_address')

    context = {
        'page': 'Update Address',
        'address': address,
    }
    return render(request, 'update_address.html', context)


# Order Tracking

def order_tracking(request, id):
    if not request.user.is_authenticated:
        return redirect('login')
    order = get_object_or_404(
        Order.objects.select_related('restaurant', 'address').prefetch_related('order_items__product'),
        id=id,
        user=request.user,
    )

    context = {
        'page': 'Tracking Order',
        'order': order,
    }
    return render(request, 'order_tracking.html', context)


def cancel_order(request, id):
    if not request.user.is_authenticated:
        return redirect('login')
    order = get_object_or_404(Order, id=id, user=request.user)

    if order.is_paid:
        messages.error(request, 'This order has already been paid and cannot be cancelled.')
        return redirect('/my_orders/')

    if order.order_status in ['Pending', 'Preparing']:
        order.order_status = 'Cancelled'
        order.is_cancelled = True
        order.save()
        messages.success(request, f'Order #{order.id} has been cancelled.')

    return redirect('/my_orders/')