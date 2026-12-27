from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken

from rest_framework import status,generics,permissions
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView,ListAPIView,RetrieveAPIView,ListCreateAPIView,RetrieveUpdateDestroyAPIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny,IsAuthenticated
from rest_framework.exceptions import PermissionDenied,ValidationError,NotFound

from .models import LaboratoryStaffRole,LabTestOffering,LaboratoryStaff,TestCategory,Test,AppointmentSlot,BookingTest,Booking,Patient,TechnicianAssignment,Sample,Report,ReportStatus
from .permissions import IsLabManagerOrAdmin

from .serializers import (StaffLoginSerializer,CustomerRegisterSerializer,CustomerLoginSerializer,
                          StaffRegisterSerializer,TestSerializer,TestCategorySerializer,
                          LabTestOfferingsSerializer,AppointmentSlotSerializer,BookingStatusUpdateSerializer,
                          BookingCreateSerializer,BookingSerializer,
                          TechnicianAssignmentCreateSerializer,TechnicianAssignmentReassignSerializer,TechnicianAssignmentSerializer,
                          TechnicianAssignmentStatusSerializer,SampleCreateSerializer,SampleSerializer,SampleStatusSerializer,ReportSerializer,ReportUploadSerializer)
from django.db import IntegrityError,transaction
from django.db.models import Q
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.shortcuts import get_object_or_404

from uuid import uuid4
from datetime import timedelta

import cloudinary.uploader
import cloudinary.utils

class StaffLoginView(GenericAPIView):
    serializer_class = StaffLoginSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.validated_data)

class LaboratoryAPIHome(APIView):
    permission_classes = [AllowAny]

    def get(self,request):
        return Response({
            "message": "Laboratory API is running",
            "status": "success"
        })

class StaffRegisterView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        is_admin = request.user.laboratory_memberships.filter(
            role=LaboratoryStaffRole.ADMIN,
            is_active=True
        ).exists()

        if not is_admin:
            raise PermissionDenied(
                "Only laboratory administrators can register staff."
            )

        serializer = StaffRegisterSerializer(
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)
        staff = serializer.save()

        return Response(
            {
                "message": "Staff registered successfully.",
                "staff": {
                    "id": str(staff.id),
                    "full_name": staff.full_name,
                    "email": staff.user.email,
                    "phone": staff.phone,
                    "role": staff.role,
                    "laboratory_id": str(staff.laboratory_id),
                }
            },
            status=status.HTTP_201_CREATED
        )

class CustomerRegisterView(APIView):

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self,request):
        serializer = CustomerRegisterSerializer(
            data = request.data
        )

        serializer.is_valid(raise_exception=True)

        patient = serializer.save()

        refresh = RefreshToken.for_user(patient.user)

        refresh["account_type"] = "customer"
        refresh["patient_id"] = str(patient.id)

        return Response(
            {
                "message": "Customer registered successfully.",

                "customer": {
                    "id": str(patient.id),
                    "full_name": patient.full_name,
                    "email": patient.email,
                    "phone": patient.phone,
                },

                "tokens": {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                }
            },
            status=status.HTTP_201_CREATED
        )

class CustomerLoginView(GenericAPIView):

    serializer_class = CustomerLoginSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.validated_data)


class TestCategoryListView(ListAPIView):
    serializer_class = TestCategorySerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return TestCategory.objects.filter(is_active=True)

class TestListView(ListAPIView):
    serializer_class = TestSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Test.objects.filter(
            is_active=True
        ).select_related("category")

        category_id = self.request.query_params.get("category")
        search = self.request.query_params.get("search")

        if category_id:
            queryset = queryset.filter(category_id=category_id)

        if search:
            queryset = queryset.filter(name__icontains=search)

        return queryset

class TestDetailView(RetrieveAPIView):
    serializer_class = TestSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Test.objects.filter(
            is_active=True
        ).select_related("category")

class LabTestOfferingListCreateView(ListCreateAPIView):
    serializer_class = LabTestOfferingsSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsLabManagerOrAdmin()]
        return [AllowAny()]

    def get_queryset(self):
        queryset = LabTestOffering.objects.select_related(
            "laboratory",
            "test",
        )

        laboratory_id = self.request.query_params.get(
            "laboratory_id"
        )

        if laboratory_id:
            queryset = queryset.filter(
                laboratory_id=laboratory_id
            )
        else:
            return queryset.none()

        return queryset.filter(
            is_available=True,
            laboratory__is_active=True,
            laboratory__verification_status="verified",
            test__is_active=True,
        )

    def create(self, request, *args, **kwargs):
        laboratory_id = request.data.get("laboratory")

        if not laboratory_id:
            raise ValidationError({
                "laboratory": "Laboratory ID is required."
            })

        membership = LaboratoryStaff.objects.filter(
            user=request.user,
            laboratory_id=laboratory_id,
            is_active=True,
            role__in=[
                LaboratoryStaffRole.ADMIN,
                LaboratoryStaffRole.MANAGER,
            ],
        ).select_related("laboratory").first()

        if not membership:
            raise PermissionDenied(
                "You cannot manage offerings for this laboratory."
            )

        serializer = self.get_serializer(
            data=request.data,
            context={
                "request": request,
                "laboratory": membership.laboratory,
            },
        )

        serializer.is_valid(raise_exception=True)
        serializer.save(laboratory=membership.laboratory)

        return Response(
            serializer.data,
            status=201,
        )


class LabTestOfferingDetailView(RetrieveUpdateDestroyAPIView):
    serializer_class = LabTestOfferingsSerializer

    def get_permissions(self):
        if self.request.method in ["PATCH", "PUT", "DELETE"]:
            return [IsLabManagerOrAdmin()]
        return [AllowAny()]

    def get_queryset(self):
        queryset = LabTestOffering.objects.select_related(
            "laboratory",
            "test",
        )

        if self.request.user.is_authenticated:
            staff_lab_ids = LaboratoryStaff.objects.filter(
                user=self.request.user,
                is_active=True,
                role__in=[
                    LaboratoryStaffRole.ADMIN,
                    LaboratoryStaffRole.MANAGER,
                ],
            ).values_list("laboratory_id", flat=True)

            queryset = queryset.filter(
                laboratory_id__in=staff_lab_ids
            )

        else:
            queryset = queryset.filter(
                is_available=True,
                laboratory__is_active=True,
                laboratory__verification_status="verified",
                test__is_active=True,
            )

        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()

        if self.request.method in ["PATCH", "PUT"]:
            context["laboratory"] = self.get_object().laboratory

        return context

    def perform_destroy(self, instance):
        instance.is_available = False
        instance.save(update_fields=["is_available", "updated_at"])



class AppointmentSlotListCreateView(generics.ListCreateAPIView):

    serializer_class = AppointmentSlotSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsLabManagerOrAdmin()]

        return [permissions.AllowAny()]

    def get_queryset(self):
        queryset = AppointmentSlot.objects.select_related(
            "laboratory"
        )

        user = self.request.user

        if user.is_authenticated:
            staff_lab_ids = LaboratoryStaff.objects.filter(
                user=user,
                is_active=True,
                role__in=[
                    LaboratoryStaffRole.ADMIN,
                    LaboratoryStaffRole.MANAGER,
                ],
            ).values_list("laboratory_id", flat=True)

            if staff_lab_ids.exists():
                queryset = queryset.filter(
                    laboratory_id__in=staff_lab_ids
                )
            else:
                queryset = queryset.filter(
                    is_open=True,
                    laboratory__is_active=True,
                    laboratory__verification_status="verified",
                    starts_at__gte=timezone.now(),
                )
        else:
            queryset = queryset.filter(
                is_open=True,
                laboratory__is_active=True,
                laboratory__verification_status="verified",
                starts_at__gte=timezone.now(),
            )

        laboratory_id = self.request.query_params.get(
            "laboratory_id"
        )

        if not laboratory_id:
            return queryset.none()

        queryset = queryset.filter(
            laboratory_id=laboratory_id
        )

        service_type = self.request.query_params.get(
            "service_type"
        )

        if service_type:
            if service_type not in AppointmentSlot.ServiceType.values:
                raise ValidationError({
                    "service_type": "Invalid service type."
                })

            queryset = queryset.filter(
                service_type=service_type
            )

        slot_date = self.request.query_params.get("date")

        if slot_date:
            if not parse_date(slot_date):
                raise ValidationError({
                    "date": "Use YYYY-MM-DD format."
                })

            queryset = queryset.filter(
                starts_at__date=slot_date
            )

        return queryset

    def create(self, request, *args, **kwargs):

        laboratory_id = request.data.get("laboratory")

        if not laboratory_id:
            raise ValidationError({
                "laboratory": "Laboratory ID is required."
            })

        membership = LaboratoryStaff.objects.filter(
            user=request.user,
            laboratory_id=laboratory_id,
            is_active=True,
            role__in=[
                LaboratoryStaffRole.ADMIN,
                LaboratoryStaffRole.MANAGER,
            ],
        ).select_related("laboratory").first()

        if not membership:
            raise PermissionDenied(
                "You cannot manage appointment slots for this laboratory."
            )

        if not membership.laboratory.is_active:
            raise ValidationError({
                "laboratory": "This laboratory is inactive."
            })

        serializer = self.get_serializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            with transaction.atomic():
                slot = serializer.save(
                    laboratory=membership.laboratory
                )

        except IntegrityError:
            raise ValidationError({
                "starts_at": (
                    "A slot with this laboratory, service type "
                    "and start time already exists."
                )
            })

        return Response(
            self.get_serializer(slot).data,
            status=status.HTTP_201_CREATED
        )


class AppointmentSlotDetailView(
    generics.RetrieveUpdateDestroyAPIView
):

    serializer_class = AppointmentSlotSerializer

    def get_permissions(self):
        if self.request.method in ["PATCH", "PUT", "DELETE"]:
            return [IsLabManagerOrAdmin()]

        return [permissions.AllowAny()]

    def get_queryset(self):

        queryset = AppointmentSlot.objects.select_related(
            "laboratory"
        )

        user = self.request.user

        if user.is_authenticated:

            staff_lab_ids = LaboratoryStaff.objects.filter(
                user=user,
                is_active=True,
                role__in=[
                    LaboratoryStaffRole.ADMIN,
                    LaboratoryStaffRole.MANAGER,
                ],
            ).values_list("laboratory_id", flat=True)

            if staff_lab_ids.exists():
                return queryset.filter(
                    laboratory_id__in=staff_lab_ids
                )

        return queryset.filter(
            is_open=True,
            laboratory__is_active=True,
            laboratory__verification_status="verified",
            starts_at__gte=timezone.now(),
        )

    def perform_destroy(self, instance):
        instance.is_open = False

        instance.save(
            update_fields=["is_open"]
        )


class BookingListCreateView(generics.ListCreateAPIView):
    def get_serializer_class(self):
        if self.request.method == "POST":
            return BookingCreateSerializer
        return BookingSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user

        queryset = Booking.objects.select_related(
            "patient",
            "laboratory",
            "appointment_slot",
            "patient_address",
        ).prefetch_related("booking_tests")

        patient = Patient.objects.filter(user=user).first()

        staff_lab_ids = LaboratoryStaff.objects.filter(
            user=user,
            is_active=True,
            role__in=[
                LaboratoryStaffRole.ADMIN,
                LaboratoryStaffRole.MANAGER,
            ],
        ).values_list("laboratory_id", flat=True)

        if patient and staff_lab_ids.exists():
            queryset = queryset.filter(
                Q(patient=patient) |
                Q(laboratory_id__in=staff_lab_ids)
            )
        elif patient:
            queryset = queryset.filter(patient=patient)
        elif staff_lab_ids.exists():
            queryset = queryset.filter(
                laboratory_id__in=staff_lab_ids
            )
        else:
            return queryset.none()

        laboratory_id = self.request.query_params.get("laboratory_id")
        if laboratory_id:
            queryset = queryset.filter(
                laboratory_id=laboratory_id
            )

        booking_status = self.request.query_params.get("status")
        if booking_status:
            queryset = queryset.filter(status=booking_status)

        return queryset.distinct()

    def create(self, request, *args, **kwargs):
        patient = Patient.objects.filter(
            user=request.user,
            is_active=True,
        ).first()

        if not patient:
            raise PermissionDenied(
                "An active patient profile is required to create a booking."
            )

        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data

        try:
            with transaction.atomic():

                slot = AppointmentSlot.objects.select_for_update().get(
                    pk=data["appointment_slot"].pk
                )

                if not slot.is_open:
                    raise ValidationError({
                        "appointment_slot": "This slot is closed."
                    })

                if slot.starts_at <= timezone.now():
                    raise ValidationError({
                        "appointment_slot": "This slot has already started."
                    })

                active_bookings = Booking.objects.filter(
                    appointment_slot=slot
                ).exclude(
                    status__in=[
                        Booking.Status.CANCELLED,
                        Booking.Status.REJECTED,
                    ]
                ).count()

                if active_bookings >= slot.capacity:
                    raise ValidationError({
                        "appointment_slot": "This appointment slot is full."
                    })

                offering_ids = [
                    item["lab_test_offering"]
                    for item in data["tests"]
                ]

                offerings = {
                    str(offering.id): offering
                    for offering in LabTestOffering.objects.filter(
                        id__in=offering_ids,
                        laboratory=data["laboratory"],
                        is_available=True,
                        test__is_active=True,
                    ).select_related("test")
                }

                if len(offerings) != len(offering_ids):
                    raise ValidationError({
                        "tests": "A selected test is no longer available."
                    })

                total_amount = Decimal("0.00")
                booking_test_rows = []

                for item in data["tests"]:
                    offering = offerings[
                        str(item["lab_test_offering"])
                    ]

                    quantity = item["quantity"]
                    unit_price = offering.price
                    line_total = unit_price * quantity

                    total_amount += line_total

                    booking_test_rows.append({
                        "offering": offering,
                        "quantity": quantity,
                        "unit_price": unit_price,
                        "line_total": line_total,
                    })

                address = data.get("patient_address")

                booking = Booking.objects.create(
                    patient=patient,
                    laboratory=data["laboratory"],
                    appointment_slot=slot,
                    service_type=data["service_type"],
                    patient_address=address,

                    collection_address_line_1=(
                        address.address_line_1 if address else None
                    ),
                    collection_address_line_2=(
                        address.address_line_2 if address else None
                    ),
                    collection_city=address.city if address else None,
                    collection_state=address.state if address else None,
                    collection_postal_code=(
                        address.postal_code if address else None
                    ),
                    collection_latitude=(
                        address.latitude if address else None
                    ),
                    collection_longitude=(
                        address.longitude if address else None
                    ),

                    patient_notes=data.get("patient_notes"),
                    total_amount=total_amount,
                    currency="INR",
                )

                BookingTest.objects.bulk_create([
                    BookingTest(
                        booking=booking,
                        lab_test_offering=row["offering"],
                        test_code_snapshot=row["offering"].test.code,
                        test_name_snapshot=row["offering"].test.name,
                        unit_price=row["unit_price"],
                        quantity=row["quantity"],
                        line_total=row["line_total"],
                    )
                    for row in booking_test_rows
                ])

        except AppointmentSlot.DoesNotExist:
            raise NotFound("Appointment slot not found.")

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_201_CREATED,
        )


class BookingDetailView(generics.RetrieveAPIView):
    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        patient = Patient.objects.filter(user=user).first()

        staff_lab_ids = LaboratoryStaff.objects.filter(
            user=user,
            is_active=True,
            role__in=[
                LaboratoryStaffRole.ADMIN,
                LaboratoryStaffRole.MANAGER,
            ],
        ).values_list("laboratory_id", flat=True)

        queryset = Booking.objects.select_related(
            "patient",
            "laboratory",
            "appointment_slot",
            "patient_address",
        ).prefetch_related("booking_tests")

        if patient and staff_lab_ids.exists():
            return queryset.filter(
                Q(patient=patient) |
                Q(laboratory_id__in=staff_lab_ids)
            )

        if patient:
            return queryset.filter(patient=patient)

        return queryset.filter(
            laboratory_id__in=staff_lab_ids
        )


class BookingCancelView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        patient = Patient.objects.filter(
            user=request.user,
            is_active=True,
        ).first()

        if not patient:
            raise PermissionDenied(
                "Only an active patient can cancel this booking."
            )

        with transaction.atomic():
            try:
                booking = Booking.objects.select_for_update().get(
                    pk=pk,
                    patient=patient,
                )
            except Booking.DoesNotExist:
                raise NotFound("Booking not found.")

            if booking.status not in [
                Booking.Status.PENDING_PAYMENT,
                Booking.Status.CONFIRMED,
            ]:
                raise ValidationError({
                    "status": "This booking can no longer be cancelled."
                })

            booking.status = Booking.Status.CANCELLED
            booking.save(update_fields=["status", "updated_at"])

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_200_OK,
        )


class BookingStatusUpdateView(generics.GenericAPIView):
    permission_classes = [
        permissions.IsAuthenticated,
        IsLabManagerOrAdmin,
    ]

    serializer_class = BookingStatusUpdateSerializer

    def patch(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]

        with transaction.atomic():
            try:
                booking = Booking.objects.select_for_update().get(
                    pk=pk
                )
            except Booking.DoesNotExist:
                raise NotFound("Booking not found.")

            membership_exists = LaboratoryStaff.objects.filter(
                user=request.user,
                laboratory=booking.laboratory,
                is_active=True,
                role__in=[
                    LaboratoryStaffRole.ADMIN,
                    LaboratoryStaffRole.MANAGER,
                ],
            ).exists()

            if not membership_exists:
                raise PermissionDenied(
                    "You cannot update bookings for this laboratory."
                )

            if booking.status != Booking.Status.PENDING_PAYMENT:
                raise ValidationError({
                    "status":
                        "Only pending-payment bookings can be confirmed or rejected."
                })

            booking.status = new_status
            booking.save(update_fields=["status", "updated_at"])

        return Response(
            BookingSerializer(booking).data,
            status=status.HTTP_200_OK,
        )

def get_active_staff_memberships(user):
    return LaboratoryStaff.objects.filter(
        user=user,
        is_active=True,
    )


def is_lab_manager(user, laboratory_id):
    return get_active_staff_memberships(user).filter(
        laboratory_id=laboratory_id,
        role__in=["admin", "manager"],
    ).exists()


class TechnicianAssignmentListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        memberships = get_active_staff_memberships(self.request.user)

        manager_lab_ids = memberships.filter(
            role__in=["admin", "manager"]
        ).values_list("laboratory_id", flat=True)

        technician_ids = memberships.filter(
            role="technician"
        ).values_list("id", flat=True)

        queryset = TechnicianAssignment.objects.select_related(
            "booking",
            "technician_staff",
            "assignment_by_staff",
        ).filter(
            technician_staff__in=technician_ids
        ) | TechnicianAssignment.objects.select_related(
            "booking",
            "technician_staff",
            "assignment_by_staff",
        ).filter(
            booking__laboratory_id__in=manager_lab_ids
        )

        return queryset.distinct().order_by("-assigned_at")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TechnicianAssignmentCreateSerializer

        return TechnicianAssignmentSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        booking = serializer.validated_data["booking"]

        booking = Booking.objects.select_for_update().get(
            pk=booking.pk
        )

        active_assignment_exists = TechnicianAssignment.objects.filter(
            booking=booking,
            status__in=["assigned", "accepted", "en_route"],
        ).exists()

        if active_assignment_exists:
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                "This booking already has an active technician assignment."
            )

        assignment = serializer.save(booking=booking)

        booking.status = "technician_assigned"
        booking.save(update_fields=["status"])


class TechnicianAssignmentDetailView(generics.RetrieveAPIView):
    serializer_class = TechnicianAssignmentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        memberships = get_active_staff_memberships(self.request.user)

        manager_lab_ids = memberships.filter(
            role__in=["admin", "manager"]
        ).values_list("laboratory_id", flat=True)

        technician_ids = memberships.filter(
            role="technician"
        ).values_list("id", flat=True)

        return TechnicianAssignment.objects.select_related(
            "booking",
            "technician_staff",
            "assignment_by_staff",
        ).filter(
            booking__laboratory_id__in=manager_lab_ids
        ) | TechnicianAssignment.objects.select_related(
            "booking",
            "technician_staff",
            "assignment_by_staff",
        ).filter(
            technician_staff__in=technician_ids
        )


class TechnicianAssignmentStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        assignment = get_object_or_404(
            TechnicianAssignment.objects.select_for_update().select_related(
                "booking",
                "technician_staff",
            ),
            pk=pk,
        )

        if assignment.technician_staff.user_id != request.user.id:
            return Response(
                {"detail": "You are not authorized to update this assignment."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = TechnicianAssignmentStatusSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]

        allowed_transitions = {
            "assigned": "accepted",
            "accepted": "en_route",
            "en_route": "collected",
        }

        expected_status = allowed_transitions.get(assignment.status)

        if new_status != expected_status:
            return Response(
                {
                    "detail": (
                        f"Invalid status transition. Current status: "
                        f"{assignment.status}."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        assignment.status = new_status

        if new_status == "collected":
            from django.utils import timezone

            assignment.completed_at = timezone.now()

            booking = assignment.booking
            booking.status = "sample_collected"
            booking.save(update_fields=["status"])

        assignment.save(
            update_fields=["status", "completed_at"]
        )

        return Response(
            TechnicianAssignmentSerializer(assignment).data,
            status=status.HTTP_200_OK,
        )


class TechnicianAssignmentReassignView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        assignment = get_object_or_404(
            TechnicianAssignment.objects.select_for_update().select_related(
                "booking",
                "technician_staff",
            ),
            pk=pk,
        )

        booking = assignment.booking

        if not is_lab_manager(request.user, booking.laboratory_id):
            return Response(
                {"detail": "You are not authorized to reassign this booking."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if assignment.status != "assigned":
            return Response(
                {
                    "detail": (
                        "Only assignments with status 'assigned' "
                        "can be reassigned."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = TechnicianAssignmentReassignSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        technician_id = serializer.validated_data["technician_staff"]

        technician = get_object_or_404(
            LaboratoryStaff,
            pk=technician_id,
            laboratory_id=booking.laboratory_id,
            role="technician",
            is_active=True,
        )

        assignment.status = "cancelled"
        assignment.save(update_fields=["status"])

        manager = get_active_staff_memberships(request.user).filter(
            laboratory_id=booking.laboratory_id,
            role__in=["admin", "manager"],
        ).first()

        new_assignment_data = {
            "booking": booking,
            "technician_staff": technician,
            "assignment_by_staff": manager,
        }

        if "expected_at" in serializer.validated_data:
            new_assignment_data["expected_at"] = (
                serializer.validated_data["expected_at"]
            )

        new_assignment = TechnicianAssignment.objects.create(
            **new_assignment_data
        )

        return Response(
            TechnicianAssignmentSerializer(new_assignment).data,
            status=status.HTTP_201_CREATED,
        )

def get_staff_memberships(user):
    return LaboratoryStaff.objects.filter(
        user=user,
        is_active=True,
    )


def get_sample_queryset(user):
    memberships = get_staff_memberships(user)

    manager_lab_ids = memberships.filter(
        role__in=["admin", "manager"]
    ).values_list("laboratory_id", flat=True)

    technician_ids = memberships.filter(
        role="technician"
    ).values_list("id", flat=True)

    return Sample.objects.filter(
        Q(booking__laboratory_id__in=manager_lab_ids)
        | Q(
            booking__technician_assignment__technician_staff_id__in=technician_ids
        )
    ).select_related(
        "booking",
        "collected_by_staff",
        "received_by_staff",
    ).prefetch_related(
        "sample_test_link__booking_test"
    ).distinct()


class SampleListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return get_sample_queryset(self.request.user).order_by(
            "-created_at"
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return SampleCreateSerializer

        return SampleSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        booking = serializer.validated_data["booking"]

        booking = Booking.objects.select_for_update().get(
            pk=booking.pk
        )

        serializer.save(booking=booking)


class SampleDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SampleSerializer

    def get_queryset(self):
        return get_sample_queryset(self.request.user)


class SampleStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        sample = get_object_or_404(
            get_sample_queryset(request.user).select_for_update(),
            pk=pk,
        )

        serializer = SampleStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data["status"]
        notes = serializer.validated_data.get("notes")

        current_status = sample.status

        allowed_transitions = {
            "expected": ["collected", "rejected"],
            "collected": ["received", "rejected"],
            "received": ["processing", "rejected"],
            "processing": ["consumed", "rejected"],
            "rejected": [],
            "consumed": [],
        }

        if new_status not in allowed_transitions.get(current_status, []):
            raise ValidationError(
                f"Cannot change sample status from "
                f"'{current_status}' to '{new_status}'."
            )

        staff = get_staff_memberships(request.user).filter(
            laboratory_id=sample.booking.laboratory_id
        )

        if not staff.exists():
            return Response(
                {"detail": "You are not authorized for this laboratory."},
                status=status.HTTP_403_FORBIDDEN,
            )

        manager = staff.filter(
            role__in=["admin", "manager"]
        ).first()

        technician = staff.filter(role="technician").first()

        if new_status == "collected":
            if technician is None:
                return Response(
                    {"detail": "Only the assigned technician can mark a sample as collected."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            assignment_exists = TechnicianAssignment.objects.filter(
                booking=sample.booking,
                technician_staff=technician,
                status__in=["accepted", "en_route", "collected"],
            ).exists()

            if not assignment_exists:
                return Response(
                    {"detail": "You are not the assigned technician for this booking."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            sample.collected_by_staff = technician
            sample.collected_at = timezone.now()

        elif new_status in [
            "received",
            "processing",
            "consumed",
            "rejected",
        ]:
            if manager is None:
                return Response(
                    {"detail": "Only laboratory admin or manager can perform this action."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if new_status == "received":
                sample.received_by_staff = manager
                sample.received_at = timezone.now()

        sample.status = new_status

        if notes is not None:
            sample.notes = notes

        sample.save()

        booking = sample.booking

        if new_status == "received":
            booking.status = "sample_received"
            booking.save(update_fields=["status"])

        elif new_status == "processing":
            booking.status = "processing"
            booking.save(update_fields=["status"])

        return Response(
            SampleSerializer(sample).data,
            status=status.HTTP_200_OK,
        )

def get_report_staff(user, laboratory_id):
    return LaboratoryStaff.objects.filter(
        user=user,
        laboratory_id=laboratory_id,
        is_active=True,
        role__in=["admin", "manager"],
    ).first()


def get_staff_report_queryset(user):
    lab_ids = LaboratoryStaff.objects.filter(
        user=user,
        is_active=True,
        role__in=["admin", "manager"],
    ).values_list("laboratory_id", flat=True)

    return Report.objects.filter(
        booking__laboratory_id__in=lab_ids
    ).select_related(
        "booking",
        "uploaded_by_staff",
        "reviewed_by_staff",
    )



class ReportListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return get_staff_report_queryset(
            self.request.user
        ).order_by("-created_at")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ReportUploadSerializer

        return ReportSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["report_file"]
        booking = serializer.validated_data["booking"]
        staff = serializer.validated_data["uploaded_by_staff"]

        cloudinary_result = None

        try:
            with transaction.atomic():

                # Lock the booking to prevent simultaneous version conflicts.
                locked_booking = (
                    Booking.objects
                    .select_for_update()
                    .get(pk=booking.pk)
                )

                # Calculate the next report version.
                latest_version = (
                    Report.objects
                    .filter(booking=locked_booking)
                    .order_by("-version")
                    .values_list("version", flat=True)
                    .first()
                )

                next_version = (latest_version or 0) + 1

                # Upload the PDF once.
                uploaded_file.seek(0)

                cloudinary_result = cloudinary.uploader.upload(
                    uploaded_file,
                    resource_type="image",
                    type="authenticated",
                    asset_folder="media/Pathology-Booking/Reports",
                    public_id=f"report_{locked_booking.pk}_{uuid4()}",
                    format="pdf",
                )

                # Create the database record.
                report = Report.objects.create(
                    booking=locked_booking,
                    report_number=serializer.validated_data["report_number"],
                    version=next_version,
                    storage_object_key=cloudinary_result["public_id"],
                    status=ReportStatus.DRAFT,
                    uploaded_by_staff=staff,
                )

        except Exception:
            if cloudinary_result:
                cloudinary.uploader.destroy(
                    cloudinary_result["public_id"],
                    resource_type="image",
                    type="authenticated",
                )
            raise

        return Response(
            ReportSerializer(report).data,
            status=status.HTTP_201_CREATED,
        )

class ReportDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ReportSerializer

    def get_queryset(self):
        return get_staff_report_queryset(
            self.request.user
        )


class ReportSubmitReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        report = get_object_or_404(
            Report.objects.select_related("booking"),
            pk=pk,
        )

        staff = get_report_staff(
            request.user,
            report.booking.laboratory_id,
        )

        if not staff:
            return Response(
                {"detail": "You are not authorized to submit this report."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if report.status != "draft":
            raise ValidationError(
                "Only draft reports can be submitted for review."
            )

        report.status = "under_review"
        report.save(update_fields=["status"])

        return Response(ReportSerializer(report).data)


class ReportReviewView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        report = get_object_or_404(
            Report.objects.select_for_update().select_related("booking"),
            pk=pk,
        )

        staff = get_report_staff(
            request.user,
            report.booking.laboratory_id,
        )

        if not staff:
            return Response(
                {"detail": "You are not authorized to review this report."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if report.status != "under_review":
            raise ValidationError(
                "Only reports under review can be reviewed."
            )

        report.reviewed_by_staff = staff
        report.save(update_fields=["reviewed_by_staff"])

        return Response({
            "detail": "Report review recorded. It can now be published.",
            "report": ReportSerializer(report).data,
        })


class ReportPublishView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        report = get_object_or_404(
            Report.objects.select_for_update().select_related("booking"),
            pk=pk,
        )

        staff = get_report_staff(
            request.user,
            report.booking.laboratory_id,
        )

        if not staff:
            return Response(
                {"detail": "You are not authorized to publish this report."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if report.status != "under_review":
            raise ValidationError(
                "Only reports under review can be published."
            )

        if not report.reviewed_by_staff_id:
            raise ValidationError(
                "The report must be reviewed before publishing."
            )

        report.status = "published"
        report.published_at = timezone.now()
        report.save(update_fields=["status", "published_at"])

        report.booking.status = "report_ready"
        report.booking.save(update_fields=["status"])

        return Response(ReportSerializer(report).data)


class ReportWithdrawView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):
        report = get_object_or_404(
            Report.objects.select_for_update().select_related("booking"),
            pk=pk,
        )

        staff = get_report_staff(
            request.user,
            report.booking.laboratory_id,
        )

        if not staff:
            return Response(
                {"detail": "You are not authorized to withdraw this report."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if report.status != "published":
            raise ValidationError(
                "Only published reports can be withdrawn."
            )

        report.status = "withdrawn"
        report.save(update_fields=["status"])

        return Response(ReportSerializer(report).data)

class ReportDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        report = get_object_or_404(
            Report.objects.select_related("booking"),
            pk=pk,
        )

        # Check whether the requester is an authorized lab admin/manager.
        staff = get_report_staff(
            request.user,
            report.booking.laboratory_id,
        )

        # Check whether the requester owns the booking.
        patient = Patient.objects.filter(
            user=request.user,
            is_active=True,
        ).first()

        is_patient_owner = (
            patient is not None
            and report.booking.patient_id == patient.pk
        )

        if not staff and not is_patient_owner:
            return Response(
                {"detail": "You are not authorized to access this report."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Patients can only access published reports.
        if is_patient_owner and report.status != "published":
            return Response(
                {"detail": "This report is not available yet."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if report.status == "withdrawn":
            return Response(
                {"detail": "This report has been withdrawn."},
                status=status.HTTP_410_GONE,
            )

        expires_at = int(
            (timezone.now() + timedelta(minutes=5)).timestamp()
        )

        download_url = cloudinary.utils.private_download_url(
            report.storage_object_key,
            "pdf",
            resource_type="image",
            type="authenticated",
            expires_at=expires_at,
        )

        return Response({
            "download_url": download_url,
            "expires_in_seconds": 300,
        })