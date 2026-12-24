"""Forms for creating and updating customer delivery addresses."""

from django import forms

from orders.models import DeliveryAddress


class DeliveryAddressForm(forms.ModelForm):
    """Validate and save ``DeliveryAddress`` records for checkout."""

    class Meta:
        model = DeliveryAddress
        fields = ("full_name", "phone", "address", "city", "state", "pincode")
        labels = {
            "full_name": "Full Name",
            "phone": "Phone Number",
            "address": "Street Address",
            "city": "City",
            "state": "State",
            "pincode": "Pincode",
        }
        widgets = {
            "full_name": forms.TextInput(
                attrs={
                    "id": "id_full_name",
                    "maxlength": "100",
                    "placeholder": "e.g. Rohan Sharma",
                    "autocomplete": "name",
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "id": "id_phone",
                    "type": "tel",
                    "maxlength": "15",
                    "inputmode": "tel",
                    "placeholder": "e.g. 9876543210",
                    "autocomplete": "tel",
                }
            ),
            "address": forms.Textarea(
                attrs={
                    "id": "id_address",
                    "rows": 3,
                    "placeholder": "House / Flat no., Building, Street, Area or Landmark",
                    "autocomplete": "street-address",
                }
            ),
            "city": forms.TextInput(
                attrs={
                    "id": "id_city",
                    "maxlength": "100",
                    "placeholder": "City",
                    "autocomplete": "address-level2",
                }
            ),
            "state": forms.TextInput(
                attrs={
                    "id": "id_state",
                    "maxlength": "100",
                    "placeholder": "State",
                    "autocomplete": "address-level1",
                }
            ),
            "pincode": forms.TextInput(
                attrs={
                    "id": "id_pincode",
                    "maxlength": "10",
                    "inputmode": "numeric",
                    "placeholder": "e.g. 395010",
                    "autocomplete": "postal-code",
                }
            ),
        }

    def clean_full_name(self) -> str:
        value = self.cleaned_data["full_name"].strip()
        if not value:
            raise forms.ValidationError("Please enter the recipient's full name.")
        return value

    def clean_phone(self) -> str:
        value = self.cleaned_data["phone"].strip()
        if not value:
            raise forms.ValidationError("Please enter a phone number.")
        return value

    def clean_address(self) -> str:
        value = self.cleaned_data["address"].strip()
        if not value:
            raise forms.ValidationError("Please enter the street address.")
        return value

    def clean_city(self) -> str:
        value = self.cleaned_data["city"].strip()
        if not value:
            raise forms.ValidationError("Please enter the city.")
        return value

    def clean_state(self) -> str:
        value = self.cleaned_data["state"].strip()
        if not value:
            raise forms.ValidationError("Please enter the state.")
        return value

    def clean_pincode(self) -> str:
        value = self.cleaned_data["pincode"].strip()
        if not value:
            raise forms.ValidationError("Please enter the pincode.")
        return value
