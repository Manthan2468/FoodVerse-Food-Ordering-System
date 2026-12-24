"""Comprehensive tests for authentication forms, deferred verification, and views."""

from django.contrib.auth.models import User
from django.core import mail, signing
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.forms import LoginForm, RegisterForm, ResendVerificationForm
from accounts.models import Profile
from accounts.services import (
    REGISTRATION_TOKEN_SALT,
    build_pending_registration_payload,
    check_registration_conflicts,
    create_verified_account,
    load_registration_payload,
    sign_registration_payload,
)


class RegisterFormValidationTests(TestCase):
    """Validate every rule enforced during FoodVerse account registration."""

    def _valid_data(self, **overrides):
        data = {
            "email": "newuser@example.com",
            "phone_number": "9876543210",
            "username": "food_lover",
            "password": "Password1",
            "confirm_password": "Password1",
        }
        data.update(overrides)
        return data

    def test_valid_registration_form(self):
        form = RegisterForm(data=self._valid_data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["email"], "newuser@example.com")
        self.assertEqual(form.cleaned_data["phone_number"], "9876543210")

    def test_phone_strips_spaces_and_hyphens(self):
        form = RegisterForm(data=self._valid_data(phone_number="98765-432 10"))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["phone_number"], "9876543210")

    def test_invalid_phone_rejected(self):
        form = RegisterForm(data=self._valid_data(phone_number="12345"))
        self.assertFalse(form.is_valid())
        self.assertIn("phone_number", form.errors)

    def test_invalid_username_rejected(self):
        for bad_username in ("ab", "user name!", "a" * 31):
            form = RegisterForm(data=self._valid_data(username=bad_username))
            self.assertFalse(form.is_valid())
            self.assertIn("username", form.errors)

    def test_weak_or_mismatched_password_rejected(self):
        cases = [
            {"password": "short1", "confirm_password": "short1"},
            {"password": "onlyletters", "confirm_password": "onlyletters"},
            {"password": "12345678", "confirm_password": "12345678"},
            {"password": "Password1", "confirm_password": "Password2"},
            {"password": "food_lover", "confirm_password": "food_lover"},
        ]
        for overrides in cases:
            form = RegisterForm(data=self._valid_data(**overrides))
            self.assertFalse(form.is_valid(), f"Expected invalid for {overrides}")

    def test_duplicate_email_username_phone_rejected(self):
        existing = User.objects.create_user(
            username="taken_user",
            email="taken@example.com",
            password="Password1",
        )
        Profile.objects.create(user=existing, phone_number="9999988888")

        form = RegisterForm(
            data=self._valid_data(
                email="TAKEN@example.com",
                username="TAKEN_USER",
                phone_number="9999988888",
            )
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)
        self.assertIn("username", form.errors)
        self.assertIn("phone_number", form.errors)


class LoginAndResendFormTests(TestCase):
    """Validate login and resend-verification forms."""

    def test_login_form_requires_email_and_password(self):
        self.assertFalse(LoginForm(data={}).is_valid())
        self.assertTrue(
            LoginForm(data={"email": "user@example.com", "password": "Password1"}).is_valid()
        )

    def test_resend_form_normalizes_email(self):
        form = ResendVerificationForm(data={"email": "  TEST@Example.COM  "})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["email"], "test@example.com")


class DeferredRegistrationServiceTests(TestCase):
    """Test signed tokens and atomic verified account creation."""

    def test_payload_token_roundtrip_and_password_hash(self):
        payload = build_pending_registration_payload(
            email="Alice@Example.com",
            phone_number="9123456789",
            username="alice_dev",
            raw_password="Password99",
        )
        self.assertEqual(payload["email"], "alice@example.com")
        self.assertNotEqual(payload["password_hash"], "Password99")

        token = sign_registration_payload(payload)
        decoded = load_registration_payload(token)
        self.assertEqual(decoded["username"], "alice_dev")

    def test_create_verified_account_without_double_hashing(self):
        payload = build_pending_registration_payload(
            email="bob@example.com",
            phone_number="9000011111",
            username="bob_chef",
            raw_password="Password42",
        )
        user = create_verified_account(
            username=payload["username"],
            email=payload["email"],
            phone_number=payload["phone_number"],
            password_hash=payload["password_hash"],
        )
        self.assertTrue(user.is_active)
        self.assertTrue(user.check_password("Password42"))
        self.assertEqual(Profile.objects.get(user=user).phone_number, "9000011111")

    def test_conflict_detection(self):
        user = User.objects.create_user(
            username="existing_user",
            email="existing@example.com",
            password="Password1",
        )
        Profile.objects.create(user=user, phone_number="8888877777")
        self.assertIsNotNone(
            check_registration_conflicts("existing@example.com", "other", "7777766666")
        )
        self.assertIsNotNone(
            check_registration_conflicts("other@example.com", "existing_user", "7777766666")
        )
        self.assertIsNotNone(
            check_registration_conflicts("other@example.com", "other", "8888877777")
        )
        self.assertIsNone(
            check_registration_conflicts("fresh@example.com", "fresh_user", "7777766666")
        )


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@foodverse.test",
)
class AuthViewFlowTests(TestCase):
    """End-to-end tests for deferred signup, verification, resend, and login."""

    def test_register_does_not_create_db_user_until_verified(self):
        resp = self.client.post(
            reverse("register"),
            {
                "email": "pending@example.com",
                "phone_number": "9876501234",
                "username": "pending_user",
                "password": "Password1",
                "confirm_password": "Password1",
            },
        )
        self.assertRedirects(resp, reverse("verification_sent"))
        self.assertFalse(User.objects.filter(email="pending@example.com").exists())
        self.assertEqual(len(mail.outbox), 1)

        payload = self.client.session["pending_registration"]
        token = signing.dumps(payload, salt=REGISTRATION_TOKEN_SALT, compress=True)
        verify_resp = self.client.get(
            reverse("verify_email_registration", kwargs={"token": token})
        )
        self.assertRedirects(verify_resp, reverse("login"))
        user = User.objects.get(email="pending@example.com")
        self.assertTrue(user.is_active)
        self.assertTrue(user.check_password("Password1"))

    def test_invalid_verification_token_redirects_to_register(self):
        resp = self.client.get(
            reverse("verify_email_registration", kwargs={"token": "not-a-valid-token"})
        )
        self.assertRedirects(resp, reverse("register"))

    def test_login_active_and_inactive_and_wrong_password(self):
        active_user = User.objects.create_user(
            username="active_u",
            email="active@example.com",
            password="Password1",
            is_active=True,
        )
        bad_pw = self.client.post(
            reverse("login"),
            {"email": "active@example.com", "password": "WrongPassword1"},
        )
        self.assertEqual(bad_pw.status_code, 200)
        self.assertContains(bad_pw, "Welcome Back")

        ok_resp = self.client.post(
            reverse("login"),
            {"email": "active@example.com", "password": "Password1"},
        )
        self.assertRedirects(ok_resp, reverse("home"), fetch_redirect_response=False)
        self.assertEqual(int(self.client.session["_auth_user_id"]), active_user.pk)

    def test_login_unverified_user_shows_resend_link(self):
        User.objects.create_user(
            username="inactive_u",
            email="inactive@example.com",
            password="Password1",
            is_active=False,
        )
        self.client.logout()
        resp = self.client.post(
            reverse("login"),
            {"email": "inactive@example.com", "password": "Password1"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["unverified_email"], "inactive@example.com")

    def test_resend_verification_for_existing_active_user_redirects_login(self):
        User.objects.create_user(
            username="verified_u",
            email="verified@example.com",
            password="Password1",
            is_active=True,
        )
        resp = self.client.post(
            reverse("resend_verification"),
            {"email": "verified@example.com"},
        )
        self.assertRedirects(resp, reverse("login"))
