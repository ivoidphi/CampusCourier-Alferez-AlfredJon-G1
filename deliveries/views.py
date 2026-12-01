from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.models import CustomUser
from accounts.views import role_required

from .forms import DeliveryRequestForm
from .models import DeliveryRequest


@login_required
def my_deliveries(request):
    deliveries = DeliveryRequest.objects.select_related("customer", "courier")
    if request.user.role == CustomUser.Role.CUSTOMER:
        deliveries = deliveries.filter(customer=request.user)
    elif request.user.role == CustomUser.Role.COURIER:
        deliveries = deliveries.filter(courier=request.user)
    else:
        deliveries = deliveries.all()
    return render(request, "deliveries/request_list.html", {"deliveries": deliveries})


@role_required(CustomUser.Role.CUSTOMER)
def create_delivery(request):
    if request.method == "POST":
        form = DeliveryRequestForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                delivery = form.save(commit=False)
                delivery.customer = request.user
                delivery.courier = None
                delivery.status = DeliveryRequest.Status.PENDING
                delivery.save()
            messages.success(request, "Delivery request posted successfully!")
            return redirect("deliveries:delivery_detail", pk=delivery.pk)
        messages.error(request, "Please fix the errors below.")
    else:
        form = DeliveryRequestForm()

    return render(
        request,
        "deliveries/request_form.html",
        {
            "form": form,
            "page_title": "Create Delivery Request",
            "submit_label": "Post Request",
        },
    )


@login_required
def delivery_detail(request, pk):
    delivery = get_object_or_404(
        DeliveryRequest.objects.select_related("customer", "courier"),
        pk=pk,
    )
    is_owner = delivery.customer_id == request.user.pk
    is_assigned_courier = delivery.courier_id == request.user.pk
    is_open_for_courier = (
        request.user.role == CustomUser.Role.COURIER
        and delivery.status == DeliveryRequest.Status.PENDING
        and delivery.courier_id is None
    )
    is_admin = (
        request.user.role == CustomUser.Role.ADMIN or request.user.is_superuser
    )
    if not (
        is_owner
        or is_assigned_courier
        or is_open_for_courier
        or is_admin
    ):
        messages.error(
            request,
            "You do not have permission to view this delivery request.",
        )
        raise Http404("Delivery request not found.")
    can_cancel = is_owner and delivery.status in (
        DeliveryRequest.Status.PENDING,
        DeliveryRequest.Status.ACCEPTED,
    )
    return render(
        request,
        "deliveries/request_detail.html",
        {"delivery": delivery, "can_cancel": can_cancel},
    )


@role_required(CustomUser.Role.CUSTOMER)
def edit_delivery(request, pk):
    delivery = get_object_or_404(
        DeliveryRequest.objects.select_related("customer", "courier"),
        pk=pk,
    )
    if delivery.customer_id != request.user.pk:
        messages.error(request, "You can only edit your own delivery requests.")
        raise Http404("Delivery request not found.")
    if delivery.status != DeliveryRequest.Status.PENDING:
        messages.error(
            request,
            "You can only edit a delivery request while it is still Pending.",
        )
        return redirect("deliveries:delivery_detail", pk=delivery.pk)

    if request.method == "POST":
        form = DeliveryRequestForm(request.POST, instance=delivery)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, "Delivery request updated successfully.")
            return redirect("deliveries:delivery_detail", pk=delivery.pk)
        messages.error(request, "Please fix the errors below.")
    else:
        form = DeliveryRequestForm(instance=delivery)
    return render(
        request,
        "deliveries/request_form.html",
        {
            "form": form,
            "delivery": delivery,
            "page_title": f"Edit Delivery #{delivery.id}",
            "submit_label": "Save Changes",
        },
    )


@role_required(CustomUser.Role.CUSTOMER)
@require_GET
def delete_delivery_confirm(request, pk):
    delivery = get_object_or_404(
        DeliveryRequest.objects.select_related("customer", "courier"),
        pk=pk,
    )
    if delivery.customer_id != request.user.pk:
        messages.error(request, "You can only delete your own delivery requests.")
        raise Http404("Delivery request not found.")
    if delivery.status != DeliveryRequest.Status.PENDING:
        messages.error(
            request,
            "You can only delete a delivery request while it is still Pending.",
        )
        return redirect("deliveries:delivery_detail", pk=delivery.pk)
    return render(
        request,
        "deliveries/request_confirm_delete.html",
        {"delivery": delivery},
    )


@role_required(CustomUser.Role.CUSTOMER)
@require_POST
def delete_delivery(request, pk):
    delivery = get_object_or_404(DeliveryRequest, pk=pk)
    if delivery.customer_id != request.user.pk:
        messages.error(request, "You can only delete your own delivery requests.")
        raise Http404("Delivery request not found.")
    if delivery.status != DeliveryRequest.Status.PENDING:
        messages.error(
            request,
            "You can only delete a delivery request while it is still Pending.",
        )
        return redirect("deliveries:delivery_detail", pk=delivery.pk)
    with transaction.atomic():
        delivery.delete()
    messages.success(request, "Delivery request deleted.")
    return redirect("deliveries:my_deliveries")


@role_required(CustomUser.Role.CUSTOMER)
@require_POST
def cancel_delivery(request, pk):
    delivery = get_object_or_404(DeliveryRequest, pk=pk)
    if delivery.customer_id != request.user.pk:
        messages.error(request, "You can only cancel your own delivery requests.")
        raise Http404("Delivery request not found.")

    cancellable_statuses = (
        DeliveryRequest.Status.PENDING,
        DeliveryRequest.Status.ACCEPTED,
    )
    if delivery.status not in cancellable_statuses:
        messages.error(
            request,
            (
                f"Delivery #{delivery.pk} cannot be cancelled because it is "
                f"{delivery.get_status_display()}."
            ),
        )
        return redirect("deliveries:delivery_detail", pk=delivery.pk)

    cancelled = 0
    with transaction.atomic():
        cancelled = DeliveryRequest.objects.filter(
            pk=delivery.pk,
            customer=request.user,
            status__in=cancellable_statuses,
        ).update(
            status=DeliveryRequest.Status.CANCELLED,
            updated_at=timezone.now(),
        )
    if cancelled:
        messages.success(request, f"Delivery #{delivery.pk} has been cancelled.")
    else:
        messages.error(request, "This delivery request can no longer be cancelled.")
    return redirect("deliveries:delivery_detail", pk=delivery.pk)


@role_required(CustomUser.Role.COURIER)
def available_deliveries(request):
    open_requests = (
        DeliveryRequest.objects.select_related("customer", "courier")
        .filter(
            status=DeliveryRequest.Status.PENDING,
            courier__isnull=True,
        )
        .exclude(customer=request.user)
    )
    return render(
        request,
        "deliveries/available_deliveries.html",
        {"deliveries": open_requests},
    )


@role_required(CustomUser.Role.COURIER)
@require_POST
def accept_delivery(request, pk):
    delivery = get_object_or_404(DeliveryRequest, pk=pk)

    if delivery.customer_id == request.user.pk:
        messages.error(request, "You cannot accept your own delivery request.")
        return redirect("deliveries:delivery_detail", pk=pk)

    # Conditional UPDATE keeps acceptance race-safe: only one courier can win.
    claimed = 0
    with transaction.atomic():
        claimed = DeliveryRequest.objects.filter(
            pk=pk,
            status=DeliveryRequest.Status.PENDING,
            courier__isnull=True,
        ).update(
            courier=request.user,
            status=DeliveryRequest.Status.ACCEPTED,
            updated_at=timezone.now(),
        )
    if not claimed:
        messages.error(request, "This delivery request is no longer available.")
        return redirect("deliveries:available_deliveries")

    messages.success(request, f"You accepted Delivery #{delivery.id}!")
    return redirect("deliveries:delivery_detail", pk=delivery.pk)


@role_required(CustomUser.Role.COURIER)
@require_POST
def update_delivery_status(request, pk):
    delivery = get_object_or_404(DeliveryRequest, pk=pk)

    if delivery.courier_id != request.user.pk:
        messages.error(
            request,
            "Only the assigned courier can update this delivery.",
        )
        raise Http404("Delivery request not found.")

    new_status = request.POST.get("status")
    valid_transitions = {
        DeliveryRequest.Status.ACCEPTED: DeliveryRequest.Status.IN_TRANSIT,
        DeliveryRequest.Status.IN_TRANSIT: DeliveryRequest.Status.DELIVERED,
    }

    if valid_transitions.get(delivery.status) != new_status:
        messages.error(request, "Invalid status transition.")
        return redirect("deliveries:delivery_detail", pk=delivery.pk)

    # Conditional UPDATE prevents a stale page from skipping a valid transition.
    updated = 0
    with transaction.atomic():
        updated = DeliveryRequest.objects.filter(
            pk=delivery.pk,
            courier=request.user,
            status=delivery.status,
        ).update(status=new_status, updated_at=timezone.now())
    if updated:
        delivery.status = new_status
        messages.success(
            request,
            f"Delivery #{delivery.id} marked as {delivery.get_status_display()}.",
        )
    else:
        messages.error(request, "Invalid status transition.")
    return redirect("deliveries:delivery_detail", pk=delivery.pk)
