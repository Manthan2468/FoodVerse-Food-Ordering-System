"""Forms for submitting and editing customer reviews."""

from django import forms

from review.models import Review


class ReviewForm(forms.ModelForm):
    """Validate star rating (1–5) and review message content."""

    class Meta:
        model = Review
        fields = ("rating", "review_message")

    def clean_rating(self) -> int:
        rating = self.cleaned_data.get("rating")
        if rating not in range(1, 6):
            raise forms.ValidationError("Please select a valid star rating (1 to 5).")
        return rating

    def clean_review_message(self) -> str:
        message = (self.cleaned_data.get("review_message") or "").strip()
        if not message:
            raise forms.ValidationError("Please write your review message.")
        return message
