from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from deliveries.models import DeliveryRequest

from .forms import CampusRegistrationForm
from .models import CustomUser


class CampusRegistrationFormTests(TestCase):
    def registration_data(self, **overrides):
        data = {
            "username": "student",
            "student_id": "2023-12345",
            "first_name": "Campus",
            "last_name": "Student",
            "email": "student@example.edu",
            "contact_number": "09171234567",
            "campus_building_or_dept": "Engineering",
            "role": CustomUser.Role.CUSTOMER,
            "password1": "a-strong-password-123",
            "password2": "a-strong-password-123",
        }
        data.update(overrides)
        return data

    def test_public_registration_creates_unverified_student(self):
        form = CampusRegistrationForm(
            data=self.registration_data(
                email="  STUDENT@Example.edu  ",
                student_id="  2023-12345  ",
                contact_number="  09171234567  ",
            )
        )

        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()

        self.assertEqual(user.role, CustomUser.Role.CUSTOMER)
        self.assertFalse(user.is_verified_student)
        self.assertEqual(user.email, "student@example.edu")
        self.assertEqual(user.student_id, "2023-12345")
        self.assertEqual(user.contact_number, "09171234567")

    def test_display_name_uses_full_name_or_username(self):
        named_user = CustomUser(
            username="student",
            first_name="Campus",
            last_name="Student",
        )
        unnamed_user = CustomUser(username="campus-user")

        self.assertEqual(named_user.display_name, "Campus Student")
        self.assertEqual(unnamed_user.display_name, "campus-user")

    def test_public_registration_cannot_select_admin(self):
        form = CampusRegistrationForm(
            data=self.registration_data(role=CustomUser.Role.ADMIN)
        )

        self.assertFalse(form.is_valid())
        self.assertIn("role", form.errors)

    def test_superuser_is_created_as_verified_admin(self):
        user = CustomUser.objects.create_superuser(
            username="campus-admin",
            email="admin@example.edu",
            password="a-strong-password-123",
            student_id="admin-001",
            contact_number="09170000000",
        )

        self.assertEqual(user.role, CustomUser.Role.ADMIN)
        self.assertTrue(user.is_verified_student)

    def test_student_id_is_unique_in_the_database(self):
        CustomUser.objects.create_user(
            username="student-one",
            email="student-one@example.edu",
            password="a-strong-password-123",
            role=CustomUser.Role.CUSTOMER,
            student_id="2023-12345",
            contact_number="09171234567",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomUser.objects.create_user(
                    username="student-two",
                    email="student-two@example.edu",
                    password="a-strong-password-123",
                    role=CustomUser.Role.CUSTOMER,
                    student_id="2023-12345",
                    contact_number="09171234567",
                )


class RoleDashboardTests(TestCase):
    def create_user(self, role, suffix=""):
        username = f"user-{role.lower()}{suffix}"
        return CustomUser.objects.create_user(
            username=username,
            email=f"{username}@example.edu",
            password="a-strong-password-123",
            role=role,
            student_id=f"id-{role.lower()}{suffix}",
            contact_number="09171234567",
        )

    def test_customer_cannot_open_courier_dashboard(self):
        user = self.create_user(CustomUser.Role.CUSTOMER)
        self.client.force_login(user)

        response = self.client.get(reverse("courier_dashboard"))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access Denied", status_code=403)
        self.assertContains(response, "Access denied", status_code=403)

    def test_each_role_is_limited_to_its_dashboard(self):
        checks = (
            (CustomUser.Role.CUSTOMER, "courier_dashboard"),
            (CustomUser.Role.CUSTOMER, "admin_dashboard"),
            (CustomUser.Role.COURIER, "customer_dashboard"),
            (CustomUser.Role.COURIER, "admin_dashboard"),
            (CustomUser.Role.ADMIN, "customer_dashboard"),
            (CustomUser.Role.ADMIN, "courier_dashboard"),
        )
        for role, url_name in checks:
            with self.subTest(role=role, url_name=url_name):
                user = self.create_user(role, suffix=f"-{url_name}")
                self.client.force_login(user)

                response = self.client.get(reverse(url_name))

                self.assertEqual(response.status_code, 403)
                self.assertContains(response, "Access denied", status_code=403)

    def test_dashboard_redirect_uses_user_role(self):
        user = self.create_user(CustomUser.Role.COURIER)
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard_redirect"))

        self.assertRedirects(response, reverse("courier_dashboard"))

    def test_customer_dashboard_displays_own_requests_and_counts(self):
        customer = self.create_user(CustomUser.Role.CUSTOMER)
        other_customer = self.create_user(
            CustomUser.Role.CUSTOMER,
            suffix="-other",
        )
        pending = DeliveryRequest.objects.create(
            customer=customer,
            item_description="Campus coffee",
            pickup_location="Canteen",
            dropoff_location="Library",
            delivery_fee=Decimal("25.00"),
        )
        DeliveryRequest.objects.create(
            customer=customer,
            item_description="Completed package",
            pickup_location="Bookstore",
            dropoff_location="Engineering",
            delivery_fee=Decimal("30.00"),
            status=DeliveryRequest.Status.DELIVERED,
        )
        DeliveryRequest.objects.create(
            customer=other_customer,
            item_description="Another student's request",
            pickup_location="Canteen",
            dropoff_location="Library",
            delivery_fee=Decimal("25.00"),
        )
        self.client.force_login(customer)

        response = self.client.get(reverse("customer_dashboard"))

        self.assertContains(response, pending.item_description)
        self.assertNotContains(response, "Another student's request")
        self.assertEqual(response.context["active_request_count"], 1)
        self.assertEqual(response.context["completed_delivery_count"], 1)

    def test_customer_dashboard_queryset_prefetches_related_users(self):
        customer = self.create_user(CustomUser.Role.CUSTOMER)
        DeliveryRequest.objects.create(
            customer=customer,
            item_description="Campus coffee",
            pickup_location="Canteen",
            dropoff_location="Library",
            delivery_fee=Decimal("25.00"),
        )
        self.client.force_login(customer)

        response = self.client.get(reverse("customer_dashboard"))
        queryset = response.context["deliveries"]

        self.assertIn("customer", queryset.query.select_related)
        self.assertIn("courier", queryset.query.select_related)

    def test_home_redirects_to_login_for_anonymous_visitors(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('home')}",
            fetch_redirect_response=False,
        )

    def test_admin_dashboard_lists_unverified_students(self):
        admin = self.create_user(CustomUser.Role.ADMIN)
        pending = self.create_user(CustomUser.Role.CUSTOMER)
        verified = self.create_user(CustomUser.Role.COURIER)
        verified.is_verified_student = True
        verified.save(update_fields=["is_verified_student"])
        self.client.force_login(admin)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertContains(response, pending.student_id)
        self.assertNotContains(response, admin.student_id)
        self.assertContains(response, reverse("verify_student", args=[pending.pk]))
        self.assertEqual(response.context["total_students"], 2)
        self.assertEqual(response.context["verified_count"], 1)

    def test_admin_cannot_verify_another_admin_account(self):
        admin = self.create_user(CustomUser.Role.ADMIN)
        other_admin = self.create_user(CustomUser.Role.ADMIN, suffix="-other")
        self.client.force_login(admin)

        response = self.client.post(
            reverse("verify_student", args=[other_admin.pk])
        )

        self.assertEqual(response.status_code, 404)
        other_admin.refresh_from_db()
        self.assertFalse(other_admin.is_verified_student)

    def test_admin_can_verify_student_with_post(self):
        admin = self.create_user(CustomUser.Role.ADMIN)
        student = self.create_user(CustomUser.Role.CUSTOMER)
        self.client.force_login(admin)

        response = self.client.post(reverse("verify_student", args=[student.pk]))

        self.assertRedirects(response, reverse("admin_dashboard"))
        student.refresh_from_db()
        self.assertTrue(student.is_verified_student)

    def test_verification_action_rejects_get(self):
        admin = self.create_user(CustomUser.Role.ADMIN)
        student = self.create_user(CustomUser.Role.CUSTOMER)
        self.client.force_login(admin)

        response = self.client.get(reverse("verify_student", args=[student.pk]))

        self.assertEqual(response.status_code, 405)
        student.refresh_from_db()
        self.assertFalse(student.is_verified_student)

    def test_non_admin_cannot_verify_student(self):
        customer = self.create_user(CustomUser.Role.CUSTOMER)
        student = self.create_user(CustomUser.Role.COURIER)
        self.client.force_login(customer)

        response = self.client.post(reverse("verify_student", args=[student.pk]))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)
        student.refresh_from_db()
        self.assertFalse(student.is_verified_student)

    def test_protected_views_redirect_anonymous_users(self):
        protected_urls = (
            reverse("home"),
            reverse("dashboard_redirect"),
            reverse("customer_dashboard"),
            reverse("courier_dashboard"),
            reverse("admin_dashboard"),
            reverse("profile"),
            reverse("verify_student", args=[1]),
            reverse("deliveries:my_deliveries"),
            reverse("deliveries:available_deliveries"),
            reverse("deliveries:create_delivery"),
            reverse("deliveries:delivery_detail", args=[1]),
            reverse("deliveries:edit_delivery", args=[1]),
            reverse("deliveries:delete_delivery", args=[1]),
            reverse("deliveries:delete_delivery_confirm", args=[1]),
            reverse("deliveries:cancel_delivery", args=[1]),
            reverse("deliveries:accept_delivery", args=[1]),
            reverse("deliveries:update_delivery_status", args=[1]),
        )
        for url in protected_urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))

    def test_logout_requires_post(self):
        user = self.create_user(CustomUser.Role.CUSTOMER)
        self.client.force_login(user)

        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_cannot_change_role_or_student_id(self):
        user = self.create_user(CustomUser.Role.CUSTOMER)
        original_student_id = user.student_id
        self.client.force_login(user)

        response = self.client.post(
            reverse("profile"),
            {
                "first_name": "Updated",
                "last_name": "Student",
                "email": user.email,
                "contact_number": user.contact_number,
                "campus_building_or_dept": user.campus_building_or_dept,
                "role": CustomUser.Role.ADMIN,
                "student_id": "hijacked-student-id",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Updated")
        self.assertEqual(user.role, CustomUser.Role.CUSTOMER)
        self.assertEqual(user.student_id, original_student_id)
