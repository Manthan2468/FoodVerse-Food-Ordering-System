"""Email dispatch and signed-token helpers for account verification."""

import logging
from typing import Any, Dict, Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from accounts.models import Profile


logger = logging.getLogger(__name__)
REGISTRATION_TOKEN_SALT = "foodverse-registration-email-verify"
User = get_user_model()


def build_pending_registration_payload(
    email: str,
    phone_number: str,
    username: str,
    raw_password: str,
) -> Dict[str, str]:
    """Return a session/token-safe registration payload with hashed password."""
    return {
        "email": email.strip().lower(),
        "phone_number": phone_number.strip(),
        "username": username.strip(),
        "password_hash": make_password(raw_password),
    }


def sign_registration_payload(pending_data: Dict[str, str]) -> str:
    """Create a compressed, tamper-evident token for deferred registration."""
    return signing.dumps(pending_data, salt=REGISTRATION_TOKEN_SALT, compress=True)


def load_registration_payload(token: str) -> Dict[str, Any]:
    """Decode and validate the age of a signed deferred registration token."""
    return signing.loads(
        token,
        salt=REGISTRATION_TOKEN_SALT,
        max_age=settings.PASSWORD_RESET_TIMEOUT,
    )


def dispatch_verification_email(username: str, to_email: str, verify_url: str) -> bool:
    """Render and send the HTML + plain-text account verification email."""
    subject = "Verify your FoodVerse account"
    from_email = settings.DEFAULT_FROM_EMAIL
    plain_body = (
        f"Hi {username},\n\n"
        "Welcome to FoodVerse! Please verify your email address to activate "
        f"and create your account:\n\n{verify_url}\n\n"
        "This link expires in 24 hours. No account is saved until you verify.\n"
        "If you did not request this, you can safely ignore this email.\n\n"
        f"— Team FoodVerse ({from_email})"
    )
    html_body = render_to_string(
        "emails/verify_email.html",
        {
            "username": username,
            "verify_url": verify_url,
            "sender_email": from_email,
        },
    )

    try:
        email_msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_body,
            from_email=from_email,
            to=[to_email],
        )
        email_msg.attach_alternative(html_body, "text/html")
        email_msg.send(fail_silently=False)
        return True
    except Exception as exc:
        print(
            f"[FoodVerse Email Error] Could not send verification email to {to_email}: {exc}",
            flush=True,
        )
        logger.exception("Failed to send verification email to %s", to_email)
        return False


def send_pending_registration_email(request, pending_data: Dict[str, str]) -> bool:
    """Sign ``pending_data`` and email the verification link to the user."""
    token = sign_registration_payload(pending_data)
    verify_path = reverse("verify_email_registration", kwargs={"token": token})
    verify_url = request.build_absolute_uri(verify_path)
    return dispatch_verification_email(
        pending_data["username"],
        pending_data["email"],
        verify_url,
    )


def send_legacy_verification_email(request, user) -> bool:
    """Send a verification email for an inactive ``User`` already stored in DB."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    verify_path = reverse("verify_email", kwargs={"uidb64": uid, "token": token})
    verify_url = request.build_absolute_uri(verify_path)
    return dispatch_verification_email(user.username, user.email, verify_url)


def decode_legacy_user(uidb64: str) -> Optional[Any]:
    """Resolve a base64-encoded user primary key, returning ``None`` if invalid."""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        return User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


def clear_pending_registration_session(session) -> None:
    """Remove deferred registration keys from a Django session mapping."""
    session.pop("pending_registration", None)
    session.pop("pending_verification_email", None)
    session.pop("verification_email_sent", None)


def create_verified_account(
    username: str,
    email: str,
    phone_number: str,
    password_hash: str,
):
    """Atomically create a verified ``User`` and associated ``Profile``.

    ``password_hash`` must already be encoded via ``make_password()`` so it is
    assigned directly without double-hashing.
    """
    with transaction.atomic():
        user = User(
            username=username,
            email=email,
            password=password_hash,
            is_active=True,
        )
        user.save()
        Profile.objects.update_or_create(
            user=user,
            defaults={"phone_number": phone_number},
        )
    return user


def check_registration_conflicts(email: str, username: str, phone_number: str) -> Optional[str]:
    """Return a user-facing error message if any unique field is already taken."""
    if User.objects.filter(email__iexact=email).exists():
        return "An account with this email was already registered."
    if User.objects.filter(username__iexact=username).exists():
        return (
            "That username was taken before verification completed. "
            "Please register with a different username."
        )
    if Profile.objects.filter(phone_number=phone_number).exists():
        return "That phone number was already registered before verification completed."
    return None


def is_integrity_error(exc: Exception) -> bool:
    """Return True when ``exc`` represents a database uniqueness failure."""
    return isinstance(exc, IntegrityError)
