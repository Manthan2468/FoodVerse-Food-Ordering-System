"""Authentication views: deferred email signup, verification, and sign-in."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login as log
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from core.content import AUTH_PERKS

from .forms import LoginForm, RegisterForm, ResendVerificationForm
from .services import (
    build_pending_registration_payload,
    check_registration_conflicts,
    clear_pending_registration_session,
    create_verified_account,
    decode_legacy_user,
    load_registration_payload,
    send_legacy_verification_email,
    send_pending_registration_email,
)


@never_cache
def register(request):
    """Validate signup details and send a verification link before saving to DB."""
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if not form.is_valid():
            errors = form.field_errors_dict()
            suffix = "s" if len(errors) != 1 else ""
            messages.error(
                request,
                f"Please fix {len(errors)} error{suffix} highlighted below.",
            )
            return render(
                request,
                "register.html",
                {
                    "page": "Register",
                    "form": form,
                    "errors": errors,
                    "form_data": form.raw_form_data(),
                    "auth_perks": AUTH_PERKS,
                },
            )

        cleaned = form.cleaned_data
        pending_data = build_pending_registration_payload(
            email=cleaned["email"],
            phone_number=cleaned["phone_number"],
            username=cleaned["username"],
            raw_password=cleaned["password"],
        )
        email_sent = send_pending_registration_email(request, pending_data)
        request.session["pending_registration"] = pending_data
        request.session["pending_verification_email"] = pending_data["email"]
        request.session["verification_email_sent"] = email_sent

        if email_sent:
            messages.success(
                request,
                f"Verification link sent to {pending_data['email']}! "
                "Your account will be created once you verify your email.",
            )
        else:
            messages.warning(
                request,
                f"We could not send the verification email to {pending_data['email']} right now. "
                "Your account has not been created yet — please fix email settings and try resending.",
            )
        return redirect("verification_sent")

    return render(
        request,
        "register.html",
        {
            "page": "Register",
            "form": RegisterForm(),
            "auth_perks": AUTH_PERKS,
        },
    )


def verification_sent(request):
    """Display instructions after a verification link is dispatched."""
    email = request.session.get("pending_verification_email", "")
    email_sent = request.session.get("verification_email_sent", True)
    using_console = settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"
    return render(
        request,
        "verify_email_sent.html",
        {
            "page": "Verify Email",
            "email": email,
            "email_sent": email_sent,
            "sender_email": settings.DEFAULT_FROM_EMAIL,
            "using_console": using_console,
        },
    )


def verify_email_registration(request, token):
    """Verify a signed registration link and create ``User`` + ``Profile`` now."""
    try:
        data = load_registration_payload(token)
    except signing.SignatureExpired:
        messages.error(
            request,
            "This verification link has expired. Please request a new link below or register again.",
        )
        return redirect("resend_verification")
    except signing.BadSignature:
        messages.error(request, "Invalid verification link. Please register again.")
        return redirect("register")

    email = data.get("email", "").strip().lower()
    phone_number = data.get("phone_number", "").strip()
    username = data.get("username", "").strip()
    password_hash = data.get("password_hash", "")

    if not all([email, phone_number, username, password_hash]):
        messages.error(request, "Invalid verification data. Please register again.")
        return redirect("register")

    existing_same = User.objects.filter(
        email__iexact=email,
        username__iexact=username,
    ).first()
    if existing_same is not None:
        clear_pending_registration_session(request.session)
        if existing_same.is_active:
            messages.info(request, "Your email is already verified. Please sign in.")
            return redirect("login")
        existing_same.is_active = True
        existing_same.save(update_fields=["is_active"])
        messages.success(
            request,
            f"Email verified! Welcome to FoodVerse, {existing_same.username}. You can now sign in.",
        )
        return redirect("login")

    conflict_msg = check_registration_conflicts(email, username, phone_number)
    if conflict_msg:
        messages.error(request, conflict_msg)
        target = "login" if "email" in conflict_msg.lower() else "register"
        return redirect(target)

    try:
        user = create_verified_account(
            username=username,
            email=email,
            phone_number=phone_number,
            password_hash=password_hash,
        )
    except IntegrityError:
        messages.error(
            request,
            "Could not complete registration because your email, username, or phone is already in use.",
        )
        return redirect("register")

    clear_pending_registration_session(request.session)
    messages.success(
        request,
        f"Email verified and account created! Welcome to FoodVerse, {user.username}. You can now sign in.",
    )
    return redirect("login")


def verify_email(request, uidb64, token):
    """Legacy verification handler for inactive ``User`` records already in DB."""
    user = decode_legacy_user(uidb64)
    if user is None:
        messages.error(request, "Invalid verification link. Please request a new one below.")
        return redirect("resend_verification")

    if user.is_active:
        messages.info(request, "Your email is already verified. Please sign in.")
        return redirect("login")

    if default_token_generator.check_token(user, token):
        user.is_active = True
        user.save(update_fields=["is_active"])
        request.session.pop("pending_verification_email", None)
        messages.success(
            request,
            f"Email verified! Welcome to FoodVerse, {user.username}. You can now sign in.",
        )
        return redirect("login")

    request.session["pending_verification_email"] = user.email
    messages.error(
        request,
        "This verification link has expired or is invalid. Please request a new link below.",
    )
    return redirect("resend_verification")


@never_cache
def resend_verification(request):
    """Re-send a verification email for pending session signups or legacy users."""
    if request.method == "POST":
        form = ResendVerificationForm(request.POST)
        raw_email = request.POST.get("email", "").strip().lower()
        ctx = {
            "page": "Resend Verification",
            "form": form,
            "email": raw_email,
            "sender_email": settings.DEFAULT_FROM_EMAIL,
        }
        if not form.is_valid():
            first_error = next(iter(form.errors.values()))[0]
            messages.error(request, first_error)
            return render(request, "resend_verification.html", ctx)

        email = form.cleaned_data["email"]
        ctx["email"] = email

        pending_data = request.session.get("pending_registration")
        if pending_data and pending_data.get("email", "").lower() == email:
            sent = send_pending_registration_email(request, pending_data)
            request.session["pending_verification_email"] = email
            request.session["verification_email_sent"] = sent
            if sent:
                messages.success(request, f"A new verification link has been sent to {email}.")
                return redirect("verification_sent")
            messages.error(
                request,
                "Could not send verification email right now. Please check your Gmail App Password in .env and try again.",
            )
            return render(request, "resend_verification.html", ctx)

        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            messages.error(
                request,
                "No pending registration or account found for that email. Please register first.",
            )
            return render(request, "resend_verification.html", ctx)

        if user.is_active:
            messages.info(request, "This account is already verified. You can sign in now.")
            return redirect("login")

        sent = send_legacy_verification_email(request, user)
        request.session["pending_verification_email"] = user.email
        request.session["verification_email_sent"] = sent
        if sent:
            messages.success(request, f"A new verification link has been sent to {user.email}.")
            return redirect("verification_sent")

        messages.error(
            request,
            "Could not send verification email right now. Please check your Gmail App Password in .env and try again.",
        )
        return render(request, "resend_verification.html", ctx)

    prefill = request.GET.get("email", "").strip() or request.session.get(
        "pending_verification_email",
        "",
    )
    return render(
        request,
        "resend_verification.html",
        {
            "page": "Resend Verification",
            "form": ResendVerificationForm(initial={"email": prefill}),
            "email": prefill,
            "sender_email": settings.DEFAULT_FROM_EMAIL,
        },
    )


@never_cache
def login(request):
    """Authenticate an active FoodVerse user via email and password."""
    if request.method == "POST":
        form = LoginForm(request.POST)
        email_value = request.POST.get("email", "").strip()
        if not form.is_valid():
            messages.error(request, "Please enter both your email and password.")
            return render(
                request,
                "login.html",
                {
                    "page": "Login",
                    "form": form,
                    "email_value": email_value,
                    "auth_perks": AUTH_PERKS,
                },
            )

        email = form.cleaned_data["email"]
        password = form.cleaned_data["password"]
        user_data = User.objects.filter(email__iexact=email).first()
        if user_data is None:
            messages.error(request, "Email does not exist.")
            return render(
                request,
                "login.html",
                {
                    "page": "Login",
                    "form": form,
                    "email_value": email_value,
                    "auth_perks": AUTH_PERKS,
                },
            )

        if not user_data.is_active:
            if user_data.check_password(password):
                request.session["pending_verification_email"] = user_data.email
                messages.error(request, "Please verify your email address before signing in.")
                return render(
                    request,
                    "login.html",
                    {
                        "page": "Login",
                        "form": form,
                        "email_value": email_value,
                        "unverified_email": user_data.email,
                        "auth_perks": AUTH_PERKS,
                    },
                )
            messages.error(request, "Invalid email or password.")
            return render(
                request,
                "login.html",
                {
                    "page": "Login",
                    "form": form,
                    "email_value": email_value,
                    "auth_perks": AUTH_PERKS,
                },
            )

        user = authenticate(request, username=user_data.username, password=password)
        if user is None:
            messages.error(request, "Invalid email or password.")
            return render(
                request,
                "login.html",
                {
                    "page": "Login",
                    "form": form,
                    "email_value": email_value,
                    "auth_perks": AUTH_PERKS,
                },
            )

        log(request, user)
        return redirect("home")

    return render(
        request,
        "login.html",
        {
            "page": "Login",
            "form": LoginForm(),
            "auth_perks": AUTH_PERKS,
        },
    )
