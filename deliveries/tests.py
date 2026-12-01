import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser

from .forms import DeliveryRequestForm
from .models import DeliveryRequest


class DeliveryRequestTests(TestCase):
    def create_user(self, role, suffix):
        return CustomUser.objects.create_user(
            username=f"{role.lower()}-{suffix}",
            email=f"{role.lower()}-{suffix}@example.edu",
            password="test-password-123",
            role=role,
            student_id=f"{role.lower()}-{suffix}",
            contact_number="09171234567",
        )

    def create_delivery(self, customer, **overrides):
        values = {
            "customer": customer,
            "item_description": "Coffee",
            "pickup_location": "Main Canteen",
            "dropoff_location": "Library",
            "delivery_fee": Decimal("25.00"),
        }
        values.update(overrides)
        return DeliveryRequest.objects.create(**values)

    def setUp(self):
        self.customer = self.create_user(CustomUser.Role.CUSTOMER, "one")
        self.other_customer = self.create_user(CustomUser.Role.CUSTOMER, "two")
        self.courier = self.create_user(CustomUser.Role.COURIER, "one")
        self.other_courier = self.create_user(CustomUser.Role.COURIER, "two")
        self.admin = self.create_user(CustomUser.Role.ADMIN, "one")

    def test_delivery_form_validates_fee_and_distinct_locations(self):
        data = {
            "item_description": "Coffee",
            "pickup_location": "Main Canteen",
            "dropoff_location": "Library",
            "delivery_fee": "25.00",
            "notes": "",
        }
        self.assertTrue(DeliveryRequestForm(data=data).is_valid())

        data["delivery_fee"] = "0"
        self.assertIn("delivery_fee", DeliveryRequestForm(data=data).errors)
        data["delivery_fee"] = "25.00"
        data["dropoff_location"] = " main canteen "
        self.assertIn("__all__", DeliveryRequestForm(data=data).errors)

    def test_customer_can_create_request(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("deliveries:create_delivery"),
            {
                "item_description": "Coffee",
                "pickup_location": "Main Canteen",
                "dropoff_location": "Library",
                "delivery_fee": "25.00",
                "notes": "",
            },
        )

        delivery = DeliveryRequest.objects.get()
        self.assertEqual(delivery.customer, self.customer)
        self.assertEqual(delivery.status, DeliveryRequest.Status.PENDING)
        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )

    def test_my_deliveries_are_scoped_by_customer_and_courier(self):
        customer_delivery = self.create_delivery(self.customer)
        self.create_delivery(self.other_customer)
        assigned_delivery = self.create_delivery(
            self.other_customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )

        self.client.force_login(self.customer)
        response = self.client.get(reverse("deliveries:my_deliveries"))
        self.assertEqual(list(response.context["deliveries"]), [customer_delivery])

        self.client.force_login(self.courier)
        response = self.client.get(reverse("deliveries:my_deliveries"))
        self.assertEqual(list(response.context["deliveries"]), [assigned_delivery])

    def test_list_and_detail_querysets_prefetch_related_users(self):
        delivery = self.create_delivery(
            self.customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.customer)

        response = self.client.get(reverse("deliveries:my_deliveries"))
        queryset = response.context["deliveries"]
        self.assertIn("customer", queryset.query.select_related)
        self.assertIn("courier", queryset.query.select_related)

        response = self.client.get(
            reverse("deliveries:delivery_detail", args=[delivery.pk])
        )
        fields_cache = response.context["delivery"]._state.fields_cache
        self.assertIn("customer", fields_cache)
        self.assertIn("courier", fields_cache)

        self.client.force_login(self.courier)
        response = self.client.get(reverse("deliveries:available_deliveries"))
        queryset = response.context["deliveries"]
        self.assertIn("customer", queryset.query.select_related)
        self.assertIn("courier", queryset.query.select_related)

    def test_only_couriers_can_browse_available_deliveries(self):
        delivery = self.create_delivery(self.customer)
        self.create_delivery(self.courier)
        self.create_delivery(
            self.other_customer,
            status=DeliveryRequest.Status.ACCEPTED,
            courier=self.other_courier,
        )

        self.client.force_login(self.courier)
        response = self.client.get(reverse("deliveries:available_deliveries"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["deliveries"]),
            [delivery],
        )
        self.assertContains(response, "Accept Job")

        self.client.force_login(self.customer)
        response = self.client.get(reverse("deliveries:available_deliveries"))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)

        self.client.force_login(self.admin)
        response = self.client.get(reverse("deliveries:available_deliveries"))
        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_view_another_customers_request_detail(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.other_customer)

        response = self.client.get(
            reverse("deliveries:delivery_detail", args=[delivery.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotContains(
            response,
            delivery.item_description,
            status_code=404,
        )

    def test_courier_can_view_open_job_detail(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.courier)

        response = self.client.get(
            reverse("deliveries:delivery_detail", args=[delivery.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, delivery.item_description)

    def test_courier_cannot_view_another_couriers_assigned_detail(self):
        delivery = self.create_delivery(
            self.other_customer,
            courier=self.other_courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.courier)

        response = self.client.get(
            reverse("deliveries:delivery_detail", args=[delivery.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotContains(
            response,
            delivery.item_description,
            status_code=404,
        )

    def test_courier_can_accept_pending_request(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.courier)

        response = self.client.post(
            reverse("deliveries:accept_delivery", args=[delivery.pk])
        )

        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.courier, self.courier)
        self.assertEqual(delivery.status, DeliveryRequest.Status.ACCEPTED)

    def test_accept_form_works_with_csrf_checks_enabled(self):
        delivery = self.create_delivery(self.customer)
        client = self.client_class(enforce_csrf_checks=True)
        client.force_login(self.courier)
        url = reverse("deliveries:available_deliveries")

        page = client.get(url)
        self.assertEqual(page.status_code, 200)
        token = re.search(
            rb'name="csrfmiddlewaretoken" value="([^"]+)"',
            page.content,
        ).group(1).decode()

        response = client.post(
            reverse("deliveries:accept_delivery", args=[delivery.pk]),
            {"csrfmiddlewaretoken": token},
        )

        self.assertEqual(response.status_code, 302)
        delivery.refresh_from_db()
        self.assertEqual(delivery.courier, self.courier)

    def test_only_first_courier_can_accept_a_request(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.courier)
        self.client.post(reverse("deliveries:accept_delivery", args=[delivery.pk]))

        self.client.force_login(self.other_courier)
        response = self.client.post(
            reverse("deliveries:accept_delivery", args=[delivery.pk])
        )

        self.assertRedirects(
            response,
            reverse("deliveries:available_deliveries"),
            fetch_redirect_response=False,
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.courier, self.courier)

    def test_courier_cannot_accept_own_delivery(self):
        delivery = self.create_delivery(self.courier)
        self.client.force_login(self.courier)

        response = self.client.post(
            reverse("deliveries:accept_delivery", args=[delivery.pk])
        )

        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
            fetch_redirect_response=False,
        )
        delivery.refresh_from_db()
        self.assertIsNone(delivery.courier)
        self.assertEqual(delivery.status, DeliveryRequest.Status.PENDING)

    def test_accept_requires_post_and_courier_role(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.courier)
        response = self.client.get(
            reverse("deliveries:accept_delivery", args=[delivery.pk])
        )
        self.assertEqual(response.status_code, 405)

        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("deliveries:accept_delivery", args=[delivery.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)
        delivery.refresh_from_db()
        self.assertIsNone(delivery.courier)

    def test_assigned_courier_can_advance_only_valid_statuses(self):
        delivery = self.create_delivery(
            self.customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.courier)
        url = reverse("deliveries:update_delivery_status", args=[delivery.pk])

        response = self.client.post(url, {"status": DeliveryRequest.Status.DELIVERED})
        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, DeliveryRequest.Status.ACCEPTED)

        response = self.client.post(url, {"status": DeliveryRequest.Status.IN_TRANSIT})
        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, DeliveryRequest.Status.IN_TRANSIT)

        response = self.client.post(url, {"status": DeliveryRequest.Status.DELIVERED})
        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, DeliveryRequest.Status.DELIVERED)

    def test_unassigned_courier_cannot_update_delivery(self):
        delivery = self.create_delivery(
            self.customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.other_courier)

        response = self.client.post(
            reverse("deliveries:update_delivery_status", args=[delivery.pk]),
            {"status": DeliveryRequest.Status.IN_TRANSIT},
        )

        self.assertEqual(response.status_code, 404)
        delivery.refresh_from_db()
        self.assertEqual(delivery.status, DeliveryRequest.Status.ACCEPTED)

    def test_customer_only_views_reject_couriers_and_admins(self):
        delivery = self.create_delivery(self.customer)
        payload = {
            "item_description": "Changed",
            "pickup_location": "Canteen",
            "dropoff_location": "Library",
            "delivery_fee": "30.00",
            "notes": "",
        }
        checks = (
            ("deliveries:create_delivery", None),
            ("deliveries:edit_delivery", delivery.pk),
            ("deliveries:delete_delivery", delivery.pk),
            ("deliveries:cancel_delivery", delivery.pk),
        )

        for user in (self.courier, self.admin):
            self.client.force_login(user)
            for url_name, pk in checks:
                with self.subTest(role=user.role, url_name=url_name):
                    url = (
                        reverse(url_name)
                        if pk is None
                        else reverse(url_name, args=[pk])
                    )
                    response = self.client.post(url, payload)
                    self.assertEqual(response.status_code, 403)
                    self.assertContains(
                        response,
                        "Access denied",
                        status_code=403,
                    )

        delivery.refresh_from_db()
        self.assertEqual(delivery.status, DeliveryRequest.Status.PENDING)
        self.assertEqual(delivery.item_description, "Coffee")

    def test_non_owner_cannot_edit_delete_or_cancel(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.other_customer)
        payload = {
            "item_description": "Hijacked",
            "pickup_location": "Canteen",
            "dropoff_location": "Library",
            "delivery_fee": "30.00",
            "notes": "",
        }

        for url_name in (
            "deliveries:edit_delivery",
            "deliveries:delete_delivery",
            "deliveries:cancel_delivery",
        ):
            with self.subTest(url_name=url_name):
                response = self.client.post(
                    reverse(url_name, args=[delivery.pk]),
                    payload,
                )
                self.assertEqual(response.status_code, 404)

        delivery.refresh_from_db()
        self.assertEqual(delivery.status, DeliveryRequest.Status.PENDING)
        self.assertEqual(delivery.item_description, "Coffee")

    def test_invalid_create_requests_are_rejected(self):
        self.client.force_login(self.customer)
        url = reverse("deliveries:create_delivery")
        valid_data = {
            "item_description": "Coffee",
            "pickup_location": "Main Canteen",
            "dropoff_location": "Library",
            "delivery_fee": "25.00",
            "notes": "",
        }
        invalid_cases = (
            ("zero_fee", {"delivery_fee": "0"}, "delivery_fee"),
            ("negative_fee", {"delivery_fee": "-1"}, "delivery_fee"),
            (
                "fee_above_maximum",
                {"delivery_fee": "5000.01"},
                "delivery_fee",
            ),
            (
                "same_locations",
                {"dropoff_location": " main canteen "},
                "__all__",
            ),
            (
                "blank_item_description",
                {"item_description": ""},
                "item_description",
            ),
            (
                "blank_pickup_location",
                {"pickup_location": "   "},
                "pickup_location",
            ),
            (
                "blank_dropoff_location",
                {"dropoff_location": ""},
                "dropoff_location",
            ),
            ("blank_fee", {"delivery_fee": ""}, "delivery_fee"),
        )

        for case, overrides, error_field in invalid_cases:
            with self.subTest(case=case):
                data = valid_data.copy()
                data.update(overrides)
                response = self.client.post(url, data)

                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    error_field,
                    response.context["form"].errors,
                )
                self.assertEqual(DeliveryRequest.objects.count(), 0)

    def test_courier_cannot_open_customer_create_page(self):
        self.client.force_login(self.courier)

        response = self.client.get(reverse("deliveries:create_delivery"))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)

    def test_anonymous_users_are_redirected_to_login_on_every_endpoint(self):
        endpoints = (
            ("deliveries:my_deliveries", None, "get"),
            ("deliveries:available_deliveries", None, "get"),
            ("deliveries:create_delivery", None, "get"),
            ("deliveries:delivery_detail", 1, "get"),
            ("deliveries:edit_delivery", 1, "get"),
            ("deliveries:delete_delivery_confirm", 1, "get"),
            ("deliveries:delete_delivery", 1, "post"),
            ("deliveries:cancel_delivery", 1, "post"),
            ("deliveries:accept_delivery", 1, "post"),
            ("deliveries:update_delivery_status", 1, "post"),
        )

        for url_name, pk, method in endpoints:
            with self.subTest(url_name=url_name, method=method):
                url = (
                    reverse(url_name)
                    if pk is None
                    else reverse(url_name, args=[pk])
                )
                response = getattr(self.client, method)(url)

                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    response.url.startswith(reverse("login"))
                )

    def test_cancel_and_status_update_require_post(self):
        pending = self.create_delivery(self.customer)
        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("deliveries:cancel_delivery", args=[pending.pk])
        )
        self.assertEqual(response.status_code, 405)
        pending.refresh_from_db()
        self.assertEqual(pending.status, DeliveryRequest.Status.PENDING)

        accepted = self.create_delivery(
            self.customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        self.client.force_login(self.courier)

        response = self.client.get(
            reverse(
                "deliveries:update_delivery_status",
                args=[accepted.pk],
            )
        )
        self.assertEqual(response.status_code, 405)
        accepted.refresh_from_db()
        self.assertEqual(
            accepted.status,
            DeliveryRequest.Status.ACCEPTED,
        )

    def test_cancel_allowed_only_for_pending_and_accepted(self):
        self.client.force_login(self.customer)

        allowed = (
            (DeliveryRequest.Status.PENDING, None),
            (DeliveryRequest.Status.ACCEPTED, self.courier),
        )
        for status, courier in allowed:
            with self.subTest(status=status):
                delivery = self.create_delivery(
                    self.customer,
                    courier=courier,
                    status=status,
                )
                response = self.client.post(
                    reverse(
                        "deliveries:cancel_delivery",
                        args=[delivery.pk],
                    )
                )

                self.assertRedirects(
                    response,
                    reverse(
                        "deliveries:delivery_detail",
                        args=[delivery.pk],
                    ),
                )
                delivery.refresh_from_db()
                self.assertEqual(
                    delivery.status,
                    DeliveryRequest.Status.CANCELLED,
                )

        blocked = (
            DeliveryRequest.Status.IN_TRANSIT,
            DeliveryRequest.Status.DELIVERED,
            DeliveryRequest.Status.CANCELLED,
        )
        for status in blocked:
            with self.subTest(status=status):
                delivery = self.create_delivery(
                    self.customer,
                    courier=self.courier,
                    status=status,
                )
                response = self.client.post(
                    reverse(
                        "deliveries:cancel_delivery",
                        args=[delivery.pk],
                    )
                )

                self.assertRedirects(
                    response,
                    reverse(
                        "deliveries:delivery_detail",
                        args=[delivery.pk],
                    ),
                )
                delivery.refresh_from_db()
                self.assertEqual(delivery.status, status)

    def test_status_update_rejects_skips_backwards_and_unknown_statuses(self):
        self.client.force_login(self.courier)
        cases = (
            (
                DeliveryRequest.Status.ACCEPTED,
                DeliveryRequest.Status.DELIVERED,
            ),
            (
                DeliveryRequest.Status.ACCEPTED,
                DeliveryRequest.Status.CANCELLED,
            ),
            (DeliveryRequest.Status.ACCEPTED, "UNKNOWN"),
            (
                DeliveryRequest.Status.IN_TRANSIT,
                DeliveryRequest.Status.ACCEPTED,
            ),
            (
                DeliveryRequest.Status.IN_TRANSIT,
                DeliveryRequest.Status.PENDING,
            ),
            (
                DeliveryRequest.Status.DELIVERED,
                DeliveryRequest.Status.IN_TRANSIT,
            ),
        )

        for current_status, attempted_status in cases:
            with self.subTest(
                current_status=current_status,
                attempted_status=attempted_status,
            ):
                delivery = self.create_delivery(
                    self.customer,
                    courier=self.courier,
                    status=current_status,
                )
                response = self.client.post(
                    reverse(
                        "deliveries:update_delivery_status",
                        args=[delivery.pk],
                    ),
                    {"status": attempted_status},
                )

                self.assertRedirects(
                    response,
                    reverse(
                        "deliveries:delivery_detail",
                        args=[delivery.pk],
                    ),
                )
                delivery.refresh_from_db()
                self.assertEqual(delivery.status, current_status)

    def test_non_existent_delivery_ids_return_404(self):
        self.client.force_login(self.customer)

        self.assertEqual(
            self.client.get("/deliveries/99999/").status_code,
            404,
        )
        for url_name in (
            "deliveries:delivery_detail",
            "deliveries:edit_delivery",
            "deliveries:delete_delivery_confirm",
        ):
            with self.subTest(url_name=url_name):
                response = self.client.get(
                    reverse(url_name, args=[99999])
                )
                self.assertEqual(response.status_code, 404)

        for url_name in (
            "deliveries:delete_delivery",
            "deliveries:cancel_delivery",
        ):
            with self.subTest(url_name=url_name):
                response = self.client.post(
                    reverse(url_name, args=[99999])
                )
                self.assertEqual(response.status_code, 404)

        self.client.force_login(self.courier)
        for url_name in (
            "deliveries:accept_delivery",
            "deliveries:update_delivery_status",
        ):
            with self.subTest(url_name=url_name):
                response = self.client.post(
                    reverse(url_name, args=[99999])
                )
                self.assertEqual(response.status_code, 404)

    def test_delete_requires_post_and_only_pending(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.customer)
        delete_url = reverse("deliveries:delete_delivery", args=[delivery.pk])

        response = self.client.get(delete_url)
        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            DeliveryRequest.objects.filter(pk=delivery.pk).exists()
        )

        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("deliveries:my_deliveries"))
        self.assertFalse(
            DeliveryRequest.objects.filter(pk=delivery.pk).exists()
        )

        accepted = self.create_delivery(
            self.customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        response = self.client.post(
            reverse("deliveries:delete_delivery", args=[accepted.pk])
        )
        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[accepted.pk]),
        )
        self.assertTrue(
            DeliveryRequest.objects.filter(pk=accepted.pk).exists()
        )
        accepted.refresh_from_db()
        self.assertEqual(accepted.status, DeliveryRequest.Status.ACCEPTED)

    def test_delete_confirmation_page_shows_before_deleting(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.customer)
        confirm_url = reverse(
            "deliveries:delete_delivery_confirm",
            args=[delivery.pk],
        )

        response = self.client.get(confirm_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete Delivery Request")
        self.assertContains(response, delivery.item_description)
        self.assertContains(
            response,
            reverse("deliveries:delete_delivery", args=[delivery.pk]),
        )
        self.assertTrue(
            DeliveryRequest.objects.filter(pk=delivery.pk).exists()
        )

    def test_delete_confirmation_page_is_scoped_to_owner_and_role(self):
        delivery = self.create_delivery(self.customer)
        confirm_url = reverse(
            "deliveries:delete_delivery_confirm",
            args=[delivery.pk],
        )

        self.client.force_login(self.other_customer)
        response = self.client.get(confirm_url)
        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.courier)
        response = self.client.get(confirm_url)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)

    def test_cancel_form_asks_for_confirmation(self):
        delivery = self.create_delivery(self.customer)
        self.client.force_login(self.customer)

        response = self.client.get(
            reverse("deliveries:delivery_detail", args=[delivery.pk])
        )

        self.assertContains(response, "return confirm(")

    def test_create_ignores_crafted_customer_courier_and_status(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("deliveries:create_delivery"),
            {
                "item_description": "Coffee",
                "pickup_location": "Main Canteen",
                "dropoff_location": "Library",
                "delivery_fee": "25.00",
                "notes": "",
                "customer": self.other_customer.pk,
                "courier": self.other_courier.pk,
                "status": DeliveryRequest.Status.DELIVERED,
            },
        )

        delivery = DeliveryRequest.objects.get()
        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )
        self.assertEqual(delivery.customer, self.customer)
        self.assertIsNone(delivery.courier)
        self.assertEqual(delivery.status, DeliveryRequest.Status.PENDING)

    def test_owner_cannot_edit_after_acceptance(self):
        delivery = self.create_delivery(
            self.customer,
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )
        original_fee = delivery.delivery_fee
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse("deliveries:edit_delivery", args=[delivery.pk]),
            {
                "item_description": "Changed after acceptance",
                "pickup_location": "Canteen",
                "dropoff_location": "Library",
                "delivery_fee": "1.00",
                "notes": "",
                "courier": self.other_courier.pk,
                "status": DeliveryRequest.Status.DELIVERED,
            },
        )

        self.assertRedirects(
            response,
            reverse("deliveries:delivery_detail", args=[delivery.pk]),
        )
        delivery.refresh_from_db()
        self.assertEqual(delivery.item_description, "Coffee")
        self.assertEqual(delivery.delivery_fee, original_fee)
        self.assertEqual(delivery.courier, self.courier)
        self.assertEqual(delivery.status, DeliveryRequest.Status.ACCEPTED)


class DeliveryRequestModelTests(TestCase):
    def setUp(self):
        self.customer = CustomUser.objects.create_user(
            username="model-customer",
            email="model-customer@example.edu",
            password="test-password-123",
            role=CustomUser.Role.CUSTOMER,
            student_id="model-customer",
            contact_number="09171234567",
        )
        self.courier = CustomUser.objects.create_user(
            username="model-courier",
            email="model-courier@example.edu",
            password="test-password-123",
            role=CustomUser.Role.COURIER,
            student_id="model-courier",
            contact_number="09171234567",
        )

    def create_delivery(self, **overrides):
        values = {
            "customer": self.customer,
            "item_description": "Coffee",
            "pickup_location": "Main Canteen",
            "dropoff_location": "Library",
            "delivery_fee": Decimal("25.00"),
        }
        values.update(overrides)
        return DeliveryRequest.objects.create(**values)

    def test_status_defaults_to_pending(self):
        delivery = self.create_delivery()

        self.assertEqual(delivery.status, DeliveryRequest.Status.PENDING)
        field = DeliveryRequest._meta.get_field("status")
        self.assertEqual(field.default, DeliveryRequest.Status.PENDING)
        self.assertTrue(field.choices)

    def test_courier_is_optional(self):
        field = DeliveryRequest._meta.get_field("courier")
        self.assertTrue(field.null)
        self.assertTrue(field.blank)
        self.assertIsNone(self.create_delivery().courier)

    def test_fee_validators_reject_out_of_range_values(self):
        for fee in (Decimal("0"), Decimal("-1"), Decimal("5000.01")):
            with self.subTest(fee=fee):
                delivery = DeliveryRequest(
                    customer=self.customer,
                    item_description="Coffee",
                    pickup_location="Main Canteen",
                    dropoff_location="Library",
                    delivery_fee=fee,
                )
                with self.assertRaises(ValidationError) as caught:
                    delivery.full_clean()
                self.assertIn("delivery_fee", caught.exception.message_dict)

    def test_database_rejects_non_positive_fee(self):
        for fee in (Decimal("0"), Decimal("-1")):
            with self.subTest(fee=fee):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        self.create_delivery(delivery_fee=fee)

    def test_deleting_customer_is_protected(self):
        delivery = self.create_delivery()

        with self.assertRaises(ProtectedError):
            self.customer.delete()

        self.assertTrue(
            DeliveryRequest.objects.filter(pk=delivery.pk).exists()
        )

    def test_deleting_courier_keeps_request_and_clears_courier(self):
        delivery = self.create_delivery(
            courier=self.courier,
            status=DeliveryRequest.Status.ACCEPTED,
        )

        self.courier.delete()
        delivery.refresh_from_db()

        self.assertIsNone(delivery.courier)
        self.assertEqual(delivery.status, DeliveryRequest.Status.ACCEPTED)

    def test_admin_delete_page_does_not_crash_for_protected_customer(self):
        admin = CustomUser.objects.create_superuser(
            username="model-admin",
            email="model-admin@example.edu",
            password="test-password-123",
            student_id="model-admin",
            contact_number="09170000000",
        )
        self.create_delivery()
        self.client.force_login(admin)

        response = self.client.get(
            reverse(
                "admin:accounts_customuser_delete",
                args=[self.customer.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            CustomUser.objects.filter(pk=self.customer.pk).exists()
        )

        response = self.client.post(
            reverse(
                "admin:accounts_customuser_delete",
                args=[self.customer.pk],
            ),
            {"post": "yes"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            CustomUser.objects.filter(pk=self.customer.pk).exists()
        )
        self.assertTrue(DeliveryRequest.objects.exists())
