"""Django forms for user registration, sign-in, and verification resend."""

import re

from django import forms
from django.contrib.auth.models import User

from accounts.models import Profile


class RegisterForm(forms.Form):
    """Validate new FoodVerse customer registrations before email verification."""

    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(
            attrs={
                "id": "id_email",
                "placeholder": "you@example.com",
                "autocomplete": "email",
            }
        ),
        error_messages={
            "required": "Email address is required.",
            "invalid": "Please enter a valid email address.",
        },
    )
    phone_number = forms.CharField(
        label="Phone Number",
        max_length=15,
        widget=forms.TextInput(
            attrs={
                "id": "id_phone_number",
                "type": "tel",
                "inputmode": "numeric",
                "maxlength": "10",
                "placeholder": "10-digit number",
                "autocomplete": "tel",
            }
        ),
        error_messages={"required": "Phone number is required."},
    )
    username = forms.CharField(
        label="Username",
        max_length=30,
        widget=forms.TextInput(
            attrs={
                "id": "id_username",
                "minlength": "3",
                "maxlength": "30",
                "placeholder": "e.g. rohan_01",
                "autocomplete": "username",
            }
        ),
        error_messages={"required": "Username is required."},
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "id": "id_password",
                "minlength": "8",
                "placeholder": "Min. 8 characters",
                "autocomplete": "new-password",
            }
        ),
        error_messages={"required": "Password is required."},
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(
            attrs={
                "id": "id_confirm_password",
                "placeholder": "Re-enter password",
                "autocomplete": "new-password",
            }
        ),
        error_messages={"required": "Please confirm your password."},
    )

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_phone_number(self) -> str:
        raw = self.cleaned_data["phone_number"].strip()
        phone = re.sub(r"[\s\-]+", "", raw)
        if not re.fullmatch(r"\d{10}", phone):
            raise forms.ValidationError("Enter a valid 10-digit phone number (digits only).")
        if Profile.objects.filter(phone_number=phone).exists():
            raise forms.ValidationError("This phone number is already registered.")
        return phone

    def clean_username(self) -> str:
        username = self.cleaned_data["username"].strip()
        if len(username) < 3 or len(username) > 30:
            raise forms.ValidationError("Username must be between 3 and 30 characters.")
        if not re.fullmatch(r"[A-Za-z0-9_]+", username):
            raise forms.ValidationError("Use only letters, numbers, and underscores.")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_password(self) -> str:
        password = self.cleaned_data["password"]
        if len(password) < 8:
            raise forms.ValidationError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            raise forms.ValidationError(
                "Password must include at least one letter and one number."
            )
        return password

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirm_password = cleaned.get("confirm_password")
        username = cleaned.get("username")
        email = cleaned.get("email")

        if password and username and password.lower() == username.lower():
            self.add_error("password", "Password cannot be the same as your username.")
        if password and email and password.lower() == email.lower():
            self.add_error("password", "Password cannot be the same as your email.")
        if password and confirm_password and confirm_password != password:
            self.add_error("confirm_password", "Passwords do not match.")

        return cleaned

    def field_errors_dict(self) -> dict[str, str]:
        """Return the first validation message per field keyed by field name."""
        return {name: errs[0] for name, errs in self.errors.items() if errs}

    def raw_form_data(self) -> dict[str, str]:
        """Return submitted non-sensitive field values for re-rendering."""
        return {
            "email": self.data.get("email", "").strip().lower(),
            "phone_number": re.sub(r"[\s\-]+", "", self.data.get("phone_number", "").strip()),
            "username": self.data.get("username", "").strip(),
        }


class LoginForm(forms.Form):
    """Validate email/password sign-in credentials."""

    email = forms.EmailField(
        label="Email Address",
        widget=forms.EmailInput(
            attrs={
                "id": "id_email",
                "placeholder": "you@example.com",
                "autocomplete": "email",
            }
        ),
        error_messages={
            "required": "Please enter both your email and password.",
            "invalid": "Please enter a valid email address.",
        },
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "id": "id_password",
                "placeholder": "Enter your password",
                "autocomplete": "current-password",
            }
        ),
        error_messages={"required": "Please enter both your email and password."},
    )


class ResendVerificationForm(forms.Form):
    """Validate email address submitted to resend a verification link."""

    email = forms.EmailField(
        label="Registered Email Address",
        widget=forms.EmailInput(
            attrs={
                "id": "id_resend_email",
                "placeholder": "you@example.com",
                "autocomplete": "email",
            }
        ),
        error_messages={
            "required": "Please enter your registered email address.",
            "invalid": "Please enter a valid email address.",
        },
    )

    def clean_email(self) -> str:
        return self.cleaned_data["email"].strip().lower()
