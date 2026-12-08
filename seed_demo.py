from decimal import Decimal

from accounts.models import CustomUser
from deliveries.models import DeliveryRequest


def make_user(username, email, student_id, contact, role, password, admin=False):
    user, _ = CustomUser.objects.get_or_create(
        username=username,
        defaults={
            "email": email,
            "student_id": student_id,
            "contact_number": contact,
            "role": role,
        },
    )
    user.email = email
    user.student_id = student_id
    user.contact_number = contact
    user.role = role
    user.is_verified_student = True
    user.is_staff = admin
    user.is_superuser = admin
    user.set_password(password)
    user.save()
    return user


customer = make_user(
    "StudentCustomer",
    "studentcustomer@example.com",
    "2026-0001",
    "09171234567",
    CustomUser.Role.CUSTOMER,
    "ProjectDevelopment2",
)
courier = make_user(
    "StudentCourier",
    "studentcourier@example.com",
    "2026-0002",
    "09171234568",
    CustomUser.Role.COURIER,
    "ProjectDevelopment2",
)
make_user(
    "Superman",
    "admin@campuscourier.local",
    "ADMIN-0001",
    "09170000000",
    CustomUser.Role.ADMIN,
    "123",
    admin=True,
)

if not DeliveryRequest.objects.exists():
    DeliveryRequest.objects.create(
        customer=customer,
        item_description="Printed thesis draft (2 copies)",
        pickup_location="Main Library",
        dropoff_location="Engineering Building, Room 204",
        notes="Please keep it dry.",
        delivery_fee=Decimal("80.00"),
    )
    DeliveryRequest.objects.create(
        customer=customer,
        item_description="Laptop charger",
        pickup_location="Student Center Lobby",
        dropoff_location="Science Building, Room 118",
        notes="Ask for the blue backpack at the front desk.",
        delivery_fee=Decimal("50.00"),
    )
    DeliveryRequest.objects.create(
        customer=customer,
        item_description="Coffee and sandwich",
        pickup_location="Campus Cafeteria",
        dropoff_location="Administration Building, 3rd Floor",
        delivery_fee=Decimal("35.00"),
    )

print("Seeded accounts:", ", ".join(CustomUser.objects.values_list("username", flat=True)))
print("Delivery requests:", DeliveryRequest.objects.count())
