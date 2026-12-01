from django import forms

from .models import DeliveryRequest


class DeliveryRequestForm(forms.ModelForm):
    class Meta:
        model = DeliveryRequest
        fields = [
            "item_description",
            "pickup_location",
            "dropoff_location",
            "delivery_fee",
            "notes",
        ]
        widgets = {
            "item_description": forms.TextInput(
                attrs={"placeholder": "e.g., 2 Iced Coffees from Canteen"}
            ),
            "pickup_location": forms.TextInput(
                attrs={"placeholder": "e.g., Main Canteen"}
            ),
            "dropoff_location": forms.TextInput(
                attrs={"placeholder": "e.g., NGE Building Room 304"}
            ),
            "delivery_fee": forms.NumberInput(
                attrs={
                    "step": "0.01",
                    "min": "0.01",
                    "max": "5000",
                    "placeholder": "e.g., 25.00",
                }
            ),
            "notes": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Optional instructions (landmarks, contact note, fragile item, etc.)",
                }
            ),
        }

    def clean_pickup_location(self):
        value = (self.cleaned_data.get("pickup_location") or "").strip()
        max_length = self._meta.model._meta.get_field(
            "pickup_location"
        ).max_length
        if not value:
            raise forms.ValidationError("Pickup location is required.")
        if len(value) > max_length:
            raise forms.ValidationError(
                f"Pickup location must be {max_length} characters or fewer."
            )
        return value

    def clean_dropoff_location(self):
        value = (self.cleaned_data.get("dropoff_location") or "").strip()
        max_length = self._meta.model._meta.get_field(
            "dropoff_location"
        ).max_length
        if not value:
            raise forms.ValidationError("Drop-off location is required.")
        if len(value) > max_length:
            raise forms.ValidationError(
                f"Drop-off location must be {max_length} characters or fewer."
            )
        return value

    def clean_delivery_fee(self):
        fee = self.cleaned_data.get("delivery_fee")
        if fee is None:
            raise forms.ValidationError("Delivery fee is required.")
        if not fee.is_finite() or fee < DeliveryRequest.MIN_DELIVERY_FEE:
            raise forms.ValidationError(
                "Delivery fee must be at least ₱0.01."
            )
        if fee > DeliveryRequest.MAX_DELIVERY_FEE:
            raise forms.ValidationError(
                f"Delivery fee cannot exceed "
                f"₱{DeliveryRequest.MAX_DELIVERY_FEE:,.2f}."
            )
        return fee

    def clean(self):
        cleaned_data = super().clean()
        pickup = (cleaned_data.get("pickup_location") or "").strip()
        dropoff = (cleaned_data.get("dropoff_location") or "").strip()
        cleaned_data["pickup_location"] = pickup
        cleaned_data["dropoff_location"] = dropoff

        if pickup and dropoff and pickup.casefold() == dropoff.casefold():
            raise forms.ValidationError(
                "Pickup location and drop-off location cannot be the same."
            )
        return cleaned_data
