from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class DeliveryRequest(models.Model):
    MIN_DELIVERY_FEE = Decimal("0.01")
    MAX_DELIVERY_FEE = Decimal("5000.00")

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        # PROTECT: never cascade-delete delivery history when a customer is removed.
        on_delete=models.PROTECT,
        related_name="customer_deliveries",
    )
    courier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        # SET_NULL: keep the request and its history if a courier account is removed.
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courier_deliveries",
    )
    item_description = models.CharField(max_length=255)
    pickup_location = models.CharField(max_length=150)
    dropoff_location = models.CharField(max_length=150)
    notes = models.TextField(blank=True)
    delivery_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[
            MinValueValidator(MIN_DELIVERY_FEE),
            MaxValueValidator(MAX_DELIVERY_FEE),
        ],
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(delivery_fee__gt=0),
                name="delivery_request_fee_positive",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        pickup = str(self.pickup_location or "").strip()
        dropoff = str(self.dropoff_location or "").strip()
        pickup_max_length = self._meta.get_field("pickup_location").max_length
        dropoff_max_length = self._meta.get_field("dropoff_location").max_length

        if not pickup:
            errors["pickup_location"] = "Pickup location is required."
        elif len(pickup) > pickup_max_length:
            errors["pickup_location"] = (
                f"Pickup location must be {pickup_max_length} characters or fewer."
            )

        if not dropoff:
            errors["dropoff_location"] = "Drop-off location is required."
        elif len(dropoff) > dropoff_max_length:
            errors["dropoff_location"] = (
                f"Drop-off location must be {dropoff_max_length} characters or fewer."
            )

        if pickup and dropoff and pickup.casefold() == dropoff.casefold():
            errors[NON_FIELD_ERRORS] = (
                "Pickup location and drop-off location cannot be the same."
            )

        fee = self.delivery_fee
        try:
            fee = Decimal(str(fee)) if fee is not None else None
        except (InvalidOperation, TypeError, ValueError):
            errors["delivery_fee"] = "Enter a valid delivery fee."
        else:
            if fee is None:
                errors["delivery_fee"] = "Delivery fee is required."
            elif not fee.is_finite() or fee < self.MIN_DELIVERY_FEE:
                errors["delivery_fee"] = (
                    "Delivery fee must be at least ₱0.01."
                )
            elif fee > self.MAX_DELIVERY_FEE:
                errors["delivery_fee"] = (
                    f"Delivery fee cannot exceed "
                    f"₱{self.MAX_DELIVERY_FEE:,.2f}."
                )
            else:
                self.delivery_fee = fee

        if errors:
            raise ValidationError(errors)

        self.pickup_location = pickup
        self.dropoff_location = dropoff

    def __str__(self):
        return f"#{self.id} - {self.item_description} ({self.get_status_display()})"
