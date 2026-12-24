"""Forms for FoodVerse core pages (contact inquiries and search inputs)."""

from django import forms
from django.conf import settings
from django.core.mail import send_mail


class ContactForm(forms.Form):
    """Validate and dispatch messages submitted on the Contact Us page."""

    name = forms.CharField(
        label="Your Name",
        max_length=120,
        widget=forms.TextInput(
            attrs={
                "id": "contact_name",
                "placeholder": "Enter your full name",
                "autocomplete": "name",
            }
        ),
        error_messages={"required": "Please enter your name."},
    )
    email = forms.EmailField(
        label="Your Email",
        widget=forms.EmailInput(
            attrs={
                "id": "contact_email",
                "placeholder": "you@example.com",
                "autocomplete": "email",
            }
        ),
        error_messages={
            "required": "Please enter your email address.",
            "invalid": "Please enter a valid email address.",
        },
    )
    message = forms.CharField(
        label="Your Message",
        max_length=3000,
        widget=forms.Textarea(
            attrs={
                "id": "contact_message",
                "rows": 5,
                "placeholder": "Write your message here...",
            }
        ),
        error_messages={"required": "Please write your message before sending."},
    )

    def clean_name(self) -> str:
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("Please enter your name.")
        return name

    def clean_message(self) -> str:
        message = self.cleaned_data["message"].strip()
        if not message:
            raise forms.ValidationError("Please write your message before sending.")
        return message

    def build_email_payload(self) -> tuple[str, str]:
        """Return ``(subject, plain_text_body)`` for the inquiry email."""
        name = self.cleaned_data["name"]
        email = self.cleaned_data["email"]
        message = self.cleaned_data["message"]
        subject = f"New Contact Message from {name} - FoodVerse"
        body = (
            "You received a new message from the FoodVerse Contact Us page.\n\n"
            f"Name: {name}\n"
            f"Email: {email}\n\n"
            f"Message:\n{message}\n"
        )
        return subject, body

    def send_inquiry(self) -> None:
        """Send the validated inquiry to the configured FoodVerse recipient."""
        subject, body = self.build_email_payload()
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.CONTACT_RECIPIENT_EMAIL],
            fail_silently=False,
        )
