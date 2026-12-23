import logging
import re
from django.conf import settings
from django.contrib.auth import authenticate, login as log
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.shortcuts import render, redirect
from django.contrib import messages
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.cache import never_cache
from accounts.models import *

logger = logging.getLogger(__name__)
REGISTRATION_TOKEN_SALT = 'foodverse-registration-email-verify'


def _dispatch_verification_email(username, to_email, verify_url):
    """Render and send the HTML + plain-text verification email."""
    subject = 'Verify your FoodVerse account'
    from_email = settings.DEFAULT_FROM_EMAIL
    plain_body = (
        f'Hi {username},\n\n'
        f'Welcome to FoodVerse! Please verify your email address to activate and create your account:\n\n'
        f'{verify_url}\n\n'
        f'This link expires in 24 hours. No account is saved until you verify.\n'
        f'If you did not request this, you can safely ignore this email.\n\n'
        f'— Team FoodVerse ({from_email})'
    )
    html_body = render_to_string('emails/verify_email.html', {
        'username': username,
        'verify_url': verify_url,
        'sender_email': from_email,
    })

    try:
        email_msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_body,
            from_email=from_email,
            to=[to_email],
        )
        email_msg.attach_alternative(html_body, 'text/html')
        email_msg.send(fail_silently=False)
        return True
    except Exception as exc:
        print(f'[FoodVerse Email Error] Could not send verification email to {to_email}: {exc}', flush=True)
        logger.exception('Failed to send verification email to %s', to_email)
        return False


def _send_pending_registration_email(request, pending_data):
    """Sign pending registration data (with hashed password) and email the verification link."""
    token = signing.dumps(pending_data, salt=REGISTRATION_TOKEN_SALT, compress=True)
    verify_path = reverse('verify_email_registration', kwargs={'token': token})
    verify_url = request.build_absolute_uri(verify_path)
    return _dispatch_verification_email(pending_data['username'], pending_data['email'], verify_url)


def _send_verification_email(request, user):
    """Send a verification email for a legacy inactive User record already in the DB."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    verify_path = reverse('verify_email', kwargs={'uidb64': uid, 'token': token})
    verify_url = request.build_absolute_uri(verify_path)
    return _dispatch_verification_email(user.username, user.email, verify_url)


# Create your views here.

@never_cache
def register(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        phone_raw = request.POST.get('phone_number', '').strip()
        phone_number = re.sub(r'[\s\-]+', '', phone_raw)
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        errors = {}

        # Email validation
        if not email:
            errors['email'] = 'Email address is required.'
        else:
            try:
                validate_email(email)
            except ValidationError:
                errors['email'] = 'Please enter a valid email address.'
            else:
                if User.objects.filter(email__iexact=email).exists():
                    errors['email'] = 'An account with this email already exists.'

        # Phone number validation (stored in Profile.phone_number max_length=11)
        if not phone_number:
            errors['phone_number'] = 'Phone number is required.'
        elif not re.fullmatch(r'\d{10}', phone_number):
            errors['phone_number'] = 'Enter a valid 10-digit phone number (digits only).'
        elif Profile.objects.filter(phone_number=phone_number).exists():
            errors['phone_number'] = 'This phone number is already registered.'

        # Username validation
        if not username:
            errors['username'] = 'Username is required.'
        elif len(username) < 3 or len(username) > 30:
            errors['username'] = 'Username must be between 3 and 30 characters.'
        elif not re.fullmatch(r'[A-Za-z0-9_]+', username):
            errors['username'] = 'Use only letters, numbers, and underscores.'
        elif User.objects.filter(username__iexact=username).exists():
            errors['username'] = 'This username is already taken.'

        # Password validation
        if not password:
            errors['password'] = 'Password is required.'
        elif len(password) < 8:
            errors['password'] = 'Password must be at least 8 characters long.'
        elif not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            errors['password'] = 'Password must include at least one letter and one number.'
        elif username and password.lower() == username.lower():
            errors['password'] = 'Password cannot be the same as your username.'
        elif email and password.lower() == email.lower():
            errors['password'] = 'Password cannot be the same as your email.'

        # Confirm password validation
        if not confirm_password:
            errors['confirm_password'] = 'Please confirm your password.'
        elif password and confirm_password != password:
            errors['confirm_password'] = 'Passwords do not match.'

        form_data = {
            'email': email,
            'phone_number': phone_number,
            'username': username,
        }

        if errors:
            messages.error(request, f'Please fix {len(errors)} error{"s" if len(errors) != 1 else ""} highlighted below.')
            return render(request, 'register.html', {
                'page': 'Register',
                'errors': errors,
                'form_data': form_data,
            })

        # Do NOT create DB records until the email address is verified.
        # Hash password immediately so plaintext is never stored in session or token.
        pending_data = {
            'email': email,
            'phone_number': phone_number,
            'username': username,
            'password_hash': make_password(password),
        }

        email_sent = _send_pending_registration_email(request, pending_data)
        request.session['pending_registration'] = pending_data
        request.session['pending_verification_email'] = email
        request.session['verification_email_sent'] = email_sent

        if email_sent:
            messages.success(
                request,
                f'Verification link sent to {email}! Your account will be created once you verify your email.'
            )
        else:
            messages.warning(
                request,
                f'We could not send the verification email to {email} right now. Your account has not been created yet — please fix email settings and try resending.'
            )
        return redirect('verification_sent')

    context = {
        'page': 'Register',
    }
    return render(request, 'register.html', context)


def verification_sent(request):
    email = request.session.get('pending_verification_email', '')
    email_sent = request.session.get('verification_email_sent', True)
    using_console = settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend'
    context = {
        'page': 'Verify Email',
        'email': email,
        'email_sent': email_sent,
        'sender_email': settings.DEFAULT_FROM_EMAIL,
        'using_console': using_console,
    }
    return render(request, 'verify_email_sent.html', context)


def verify_email_registration(request, token):
    """Verify the signed registration link and create User + Profile in DB only now."""
    try:
        data = signing.loads(
            token,
            salt=REGISTRATION_TOKEN_SALT,
            max_age=settings.PASSWORD_RESET_TIMEOUT,
        )
    except signing.SignatureExpired:
        messages.error(request, 'This verification link has expired. Please request a new link below or register again.')
        return redirect('resend_verification')
    except signing.BadSignature:
        messages.error(request, 'Invalid verification link. Please register again.')
        return redirect('register')

    email = data.get('email', '').strip().lower()
    phone_number = data.get('phone_number', '').strip()
    username = data.get('username', '').strip()
    password_hash = data.get('password_hash', '')

    if not all([email, phone_number, username, password_hash]):
        messages.error(request, 'Invalid verification data. Please register again.')
        return redirect('register')

    # If the exact same account was already created & verified (e.g. double-clicked link)
    existing_same = User.objects.filter(email__iexact=email, username__iexact=username).first()
    if existing_same is not None:
        if existing_same.is_active:
            request.session.pop('pending_registration', None)
            request.session.pop('pending_verification_email', None)
            messages.info(request, 'Your email is already verified. Please sign in.')
            return redirect('login')
        existing_same.is_active = True
        existing_same.save(update_fields=['is_active'])
        request.session.pop('pending_registration', None)
        request.session.pop('pending_verification_email', None)
        messages.success(request, f'Email verified! Welcome to FoodVerse, {existing_same.username}. You can now sign in.')
        return redirect('login')

    # Re-check uniqueness right before inserting into the database
    if User.objects.filter(email__iexact=email).exists():
        messages.error(request, 'An account with this email was already registered.')
        return redirect('login')
    if User.objects.filter(username__iexact=username).exists():
        messages.error(request, 'That username was taken before verification completed. Please register with a different username.')
        return redirect('register')
    if Profile.objects.filter(phone_number=phone_number).exists():
        messages.error(request, 'That phone number was already registered before verification completed.')
        return redirect('register')

    try:
        with transaction.atomic():
            # password_hash is already encoded via make_password(), so assign directly to avoid double-hashing
            user = User(
                username=username,
                email=email,
                password=password_hash,
                is_active=True,
            )
            user.save()
            Profile.objects.update_or_create(user=user, defaults={'phone_number': phone_number})
    except IntegrityError:
        messages.error(request, 'Could not complete registration because your email, username, or phone is already in use.')
        return redirect('register')

    request.session.pop('pending_registration', None)
    request.session.pop('pending_verification_email', None)
    request.session.pop('verification_email_sent', None)
    messages.success(request, f'Email verified and account created! Welcome to FoodVerse, {user.username}. You can now sign in.')
    return redirect('login')


def verify_email(request, uidb64, token):
    """Legacy verification handler for any inactive User records created before deferred signup."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is None:
        messages.error(request, 'Invalid verification link. Please request a new one below.')
        return redirect('resend_verification')

    if user.is_active:
        messages.info(request, 'Your email is already verified. Please sign in.')
        return redirect('login')

    if default_token_generator.check_token(user, token):
        user.is_active = True
        user.save(update_fields=['is_active'])
        request.session.pop('pending_verification_email', None)
        messages.success(request, f'Email verified! Welcome to FoodVerse, {user.username}. You can now sign in.')
        return redirect('login')

    request.session['pending_verification_email'] = user.email
    messages.error(request, 'This verification link has expired or is invalid. Please request a new link below.')
    return redirect('resend_verification')


@never_cache
def resend_verification(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        if not email:
            messages.error(request, 'Please enter your registered email address.')
            return render(request, 'resend_verification.html', {'page': 'Resend Verification', 'email': email, 'sender_email': settings.DEFAULT_FROM_EMAIL})

        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, 'Please enter a valid email address.')
            return render(request, 'resend_verification.html', {'page': 'Resend Verification', 'email': email, 'sender_email': settings.DEFAULT_FROM_EMAIL})

        # 1) Pending un-saved registration stored in session
        pending_data = request.session.get('pending_registration')
        if pending_data and pending_data.get('email', '').lower() == email:
            sent = _send_pending_registration_email(request, pending_data)
            request.session['pending_verification_email'] = email
            request.session['verification_email_sent'] = sent
            if sent:
                messages.success(request, f'A new verification link has been sent to {email}.')
                return redirect('verification_sent')
            messages.error(request, 'Could not send verification email right now. Please check your Gmail App Password in .env and try again.')
            return render(request, 'resend_verification.html', {'page': 'Resend Verification', 'email': email, 'sender_email': settings.DEFAULT_FROM_EMAIL})

        # 2) Existing DB user (already active or legacy inactive account)
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            messages.error(request, 'No pending registration or account found for that email. Please register first.')
            return render(request, 'resend_verification.html', {'page': 'Resend Verification', 'email': email, 'sender_email': settings.DEFAULT_FROM_EMAIL})

        if user.is_active:
            messages.info(request, 'This account is already verified. You can sign in now.')
            return redirect('login')

        sent = _send_verification_email(request, user)
        request.session['pending_verification_email'] = user.email
        request.session['verification_email_sent'] = sent
        if sent:
            messages.success(request, f'A new verification link has been sent to {user.email}.')
            return redirect('verification_sent')
        else:
            messages.error(request, 'Could not send verification email right now. Please check your Gmail App Password in .env and try again.')
            return render(request, 'resend_verification.html', {'page': 'Resend Verification', 'email': email, 'sender_email': settings.DEFAULT_FROM_EMAIL})

    prefill = request.GET.get('email', '').strip() or request.session.get('pending_verification_email', '')
    return render(request, 'resend_verification.html', {
        'page': 'Resend Verification',
        'email': prefill,
        'sender_email': settings.DEFAULT_FROM_EMAIL,
    })


@never_cache
def login(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        if not email or not password:
            messages.error(request, 'Please enter both your email and password.')
            return render(request, 'login.html', {'page': 'Login', 'email_value': email})

        user_data = User.objects.filter(email__iexact=email).first()
        if user_data is None:
            messages.error(request, 'Email does not exist.')
            return render(request, 'login.html', {'page': 'Login', 'email_value': email})

        if not user_data.is_active:
            if user_data.check_password(password):
                request.session['pending_verification_email'] = user_data.email
                messages.error(request, 'Please verify your email address before signing in.')
                return render(request, 'login.html', {
                    'page': 'Login',
                    'email_value': email,
                    'unverified_email': user_data.email,
                })
            messages.error(request, 'Invalid email or password.')
            return render(request, 'login.html', {'page': 'Login', 'email_value': email})

        user = authenticate(request, username=user_data.username, password=password)

        if user is None:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'login.html', {'page': 'Login', 'email_value': email})

        log(request, user) # Sets session so request.user is available on subsequent requests
        return redirect('home')

    context = {'page': 'Login'}
    return render(request,'login.html', context)
