from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import AuthenticationFailed

from django.contrib.auth import get_user_model,authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone

from .models import (LaboratoryStaff,Patient,LaboratoryStaffRole,Test,TestCategory,LabTestOffering,
                     AppointmentSlot,Booking,BookingTest,TechnicianAssignment,Sample,SampleTestLink,Report,Status)

User = get_user_model()

class StaffRegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=160)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=25)
    password = serializers.CharField(
        write_only=True,
        min_length=8
    )
    role = serializers.ChoiceField(
        choices=[
            (LaboratoryStaffRole.MANAGER, "Manager"),
            (LaboratoryStaffRole.TECHNICIAN, "Technician"),
        ]
    )

    def validate_email(self, value):
        value = value.strip().lower()

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )

        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    @transaction.atomic
    def create(self, validated_data):
        admin_staff = self.context["request"].user.laboratory_memberships.get(
            role=LaboratoryStaffRole.ADMIN,
            is_active=True
        )

        user = User.objects.create_user(
            username=validated_data["email"],
            email=validated_data["email"],
            password=validated_data["password"],
        )

        staff = LaboratoryStaff.objects.create(
            laboratory=admin_staff.laboratory,
            user=user,
            full_name=validated_data["full_name"],
            phone=validated_data["phone"],
            role=validated_data["role"],
        )

        return staff


class StaffLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs):
        User = get_user_model()

        email = attrs["email"].strip()

        user = User.objects.filter(
            email__iexact=email,
            is_active=True,
        ).first()

        if not user or not user.check_password(attrs["password"]):
            raise AuthenticationFailed(
                "Invalid email or password."
            )

        staff = LaboratoryStaff.objects.filter(
            user_id=user.pk,
            is_active=True,
            laboratory__is_active=True,
        ).first()

        if not staff:
            raise AuthenticationFailed(
                "You are not an active laboratory staff member."
            )

        refresh = RefreshToken.for_user(user)

        refresh["account_type"] = "laboratory_staff"
        refresh["staff_id"] = str(staff.id)
        refresh["laboratory_id"] = str(staff.laboratory_id)
        refresh["role"] = staff.role

        return {
            "message": "Staff login successful.",
            "staff": {
                "id": str(staff.id),
                "name": staff.full_name,
                "email": user.email,
                "role": staff.role,
                "laboratory_id": str(staff.laboratory_id),
            },
            "tokens": {
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            },
        }

class CustomerRegisterSerializer(serializers.Serializer):

    full_name = serializers.CharField(max_length = 160)
    email = serializers.EmailField(max_length = 254)
    phone = serializers.CharField(max_length = 25)

    password = serializers.CharField(
        write_only = True,
        min_length = 8,
        style ={"input_type":"password"}
    )

    dob = serializers.DateField(
        required=False,
        allow_null=True
    )

    def validate_email(self, value):
        value = value.strip().lower()

        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )

        if Patient.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "A patient with this email already exists."
            )

        return value

    def validate_phone(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Phone number is required."
            )

        return value

    def validate_password(self, value):
        from django.contrib.auth.password_validation import validate_password

        validate_password(value)
        return value

    @transaction.atomic
    def create(self, validated_data):

        full_name = validated_data["full_name"].strip()
        email = validated_data["email"]
        phone = validated_data["phone"]
        password = validated_data.pop("password")
        dob = validated_data.get("dob")

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password
        )

        patient = Patient.objects.create(
            user=user,
            full_name=full_name,
            email=email,
            phone=phone,
            dob=dob
        )

        return patient

class CustomerLoginSerializer(TokenObtainPairSerializer):
    username_field = "email"

    def validate(self, attrs):

        email = attrs.get("email", "").strip().lower()
        password = attrs.get("password")

        patient = Patient.objects.select_related("user").filter(
            email__iexact=email,
            is_active=True,
            user__is_active=True
        ).first()

        if not patient:
            raise serializers.ValidationError({
                "detail": "Invalid email or password."
            })

        user = authenticate(
            request=self.context.get("request"),
            username=patient.user.get_username(),
            password=password
        )

        if user is None:
            raise serializers.ValidationError({
                "detail": "Invalid email or password."
            })

        refresh = self.get_token(user)

        refresh["account_type"] = "customer"
        refresh["patient_id"] = str(patient.id)

        return {
            "customer": {
                "id": str(patient.id),
                "full_name": patient.full_name,
                "email": patient.email,
                "phone": patient.phone
            },
            "tokens": {
                "refresh": str(refresh),
                "access": str(refresh.access_token)
            }
        }


class TestCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCategory
        fields = [
            "id",
            "name",
            "description",
            "is_active",
        ]

class TestSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source = "category.name",
        read_only = True
    )

    class Meta:
        model = Test
        fields = [
            "id",
            "category",
            "category_name",
            "code",
            "name",
            "description",
            "default_sample_type",
            "preparation_instructions",
            "is_active",
        ]

class LabTestOfferingsSerializer(serializers.ModelSerializer):
    test_name = serializers.CharField(
        source = "test.name",
        read_only = True
    )

    test_code = serializers.CharField(
        source = "test.code",
        read_only = True
    )

    laboratory_name = serializers.CharField(
        source = "laboratory.name",
        read_only = True
    )

    class Meta:
        model = LabTestOffering
        fields = [
            "id",
            "laboratory",
            "laboratory_name",
            "test",
            "test_name",
            "test_code",
            "price",
            "currency",
            "sample_type",
            "preparation_instructions",
            "is_available",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "laboratory",
            "laboratory_name",
            "test_name",
            "test_code",
            "updated_at",
        ]

    def validate_test(self, value):
        if not value.is_active:
            raise serializers.ValidationError(
                "This test is currently inactive."
            )

        laboratory = self.context.get("laboratory")

        if laboratory:
            existing = LabTestOffering.objects.filter(
                laboratory=laboratory,
                test=value,
            )

            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)

            if existing.exists():
                raise serializers.ValidationError(
                    "This test is already offered by this laboratory."
                )

        return value


class AppointmentSlotSerializer(serializers.ModelSerializer):

    laboratory_name = serializers.CharField(
        source="laboratory.name",
        read_only=True
    )

    class Meta:
        model = AppointmentSlot

        fields = [
            "id",
            "laboratory",
            "laboratory_name",
            "service_type",
            "starts_at",
            "ends_at",
            "capacity",
            "is_open",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "laboratory",
            "laboratory_name",
            "created_at",
        ]

    def validate(self, attrs):
        starts_at = attrs.get(
            "starts_at",
            getattr(self.instance, "starts_at", None)
        )

        ends_at = attrs.get(
            "ends_at",
            getattr(self.instance, "ends_at", None)
        )

        capacity = attrs.get(
            "capacity",
            getattr(self.instance, "capacity", None)
        )

        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError({
                "ends_at": "End time must be after start time."
            })

        if capacity is not None and capacity <= 0:
            raise serializers.ValidationError({
                "capacity": "Capacity must be greater than zero."
            })

        if self.instance and capacity is not None:
            booked_count = self.instance.bookings.exclude(
                status__in=[
                    Booking.Status.CANCELLED,
                    Booking.Status.REJECTED,
                ]
            ).count()

            if capacity < booked_count:
                raise serializers.ValidationError({
                    "capacity": (
                        f"Capacity cannot be less than "
                        f"{booked_count} existing bookings."
                    )
                })

        if not self.instance and starts_at:
            if starts_at <= timezone.now():
                raise serializers.ValidationError({
                    "starts_at": "Appointment slot must be in the future."
                })

        return attrs


class BookingTestInputSerializer(serializers.Serializer):
    lab_test_offering = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class BookingCreateSerializer(serializers.ModelSerializer):
    tests = BookingTestInputSerializer(
        many=True,
        write_only=True
    )

    class Meta:
        model = Booking
        fields = [
            "id",
            "laboratory",
            "appointment_slot",
            "service_type",
            "patient_address",
            "patient_notes",
            "tests",
            "status",
            "total_amount",
            "currency",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "status",
            "total_amount",
            "currency",
            "created_at",
        ]

    def validate(self, attrs):
        request = self.context["request"]

        laboratory = attrs["laboratory"]
        slot = attrs["appointment_slot"]
        service_type = attrs["service_type"]
        address = attrs.get("patient_address")

        if not laboratory.is_active:
            raise serializers.ValidationError({
                "laboratory": "Laboratory is inactive."
            })

        if laboratory.verification_status != "verified":
            raise serializers.ValidationError({
                "laboratory": "Laboratory is not verified."
            })

        if slot.laboratory_id != laboratory.id:
            raise serializers.ValidationError({
                "appointment_slot":
                    "Selected slot does not belong to this laboratory."
            })

        if slot.service_type != service_type:
            raise serializers.ValidationError({
                "service_type":
                    "Service type does not match the selected slot."
            })

        if not slot.is_open:
            raise serializers.ValidationError({
                "appointment_slot": "This slot is closed."
            })

        from django.utils import timezone

        if slot.starts_at <= timezone.now():
            raise serializers.ValidationError({
                "appointment_slot": "This slot has already started."
            })

        patient = Patient.objects.filter(
            user=request.user,
            is_active=True,
        ).first()

        if not patient:
            raise serializers.ValidationError(
                "An active patient profile is required."
            )

        if service_type == Booking.ServiceType.HOME_COLLECTION:
            if not address:
                raise serializers.ValidationError({
                    "patient_address":
                        "Address is required for home collection."
                })

            if address.patient_id != patient.id:
                raise serializers.ValidationError({
                    "patient_address":
                        "You cannot use another patient's address."
                })

        elif service_type == Booking.ServiceType.LAB_VISIT:
            if address:
                raise serializers.ValidationError({
                    "patient_address":
                        "Address is not required for a laboratory visit."
                })

        selected_tests = attrs.get("tests", [])

        if not selected_tests:
            raise serializers.ValidationError({
                "tests": "Select at least one test."
            })

        offering_ids = [
            item["lab_test_offering"]
            for item in selected_tests
        ]

        if len(offering_ids) != len(set(offering_ids)):
            raise serializers.ValidationError({
                "tests": "Duplicate test offerings are not allowed."
            })

        offerings = LabTestOffering.objects.filter(
            id__in=offering_ids,
            laboratory=laboratory,
            is_available=True,
            test__is_active=True,
        )

        if offerings.count() != len(offering_ids):
            raise serializers.ValidationError({
                "tests":
                    "One or more tests are unavailable at this laboratory."
            })

        return attrs


class BookingTestOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingTest
        fields = [
            "id",
            "lab_test_offering",
            "test_code_snapshot",
            "test_name_snapshot",
            "unit_price",
            "quantity",
            "line_total",
        ]


class BookingSerializer(serializers.ModelSerializer):
    tests = BookingTestOutputSerializer(
        source="booking_tests",
        many=True,
        read_only=True
    )

    laboratory_name = serializers.CharField(
        source="laboratory.name",
        read_only=True
    )

    class Meta:
        model = Booking
        fields = [
            "id",
            "patient",
            "laboratory",
            "laboratory_name",
            "appointment_slot",
            "service_type",
            "patient_address",
            "collection_address_line_1",
            "collection_address_line_2",
            "collection_city",
            "collection_state",
            "collection_postal_code",
            "status",
            "total_amount",
            "currency",
            "patient_notes",
            "tests",
            "created_at",
            "updated_at",
        ]


class BookingStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            Status.CONFIRMED,
            Status.REJECTED,
        ]
    )

class TechnicianAssignmentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TechnicianAssignment
        fields = [
            "id",
            "booking",
            "technician_staff",
            "expected_at",
            "status",
            "assigned_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "assigned_at",
        ]

    def validate(self, attrs):
        request = self.context["request"]

        booking = attrs["booking"]
        technician = attrs["technician_staff"]

        manager_memberships = LaboratoryStaff.objects.filter(
            user=request.user,
            is_active=True,
            role__in=["admin", "manager"],
        )

        manager = manager_memberships.filter(
            laboratory_id=booking.laboratory_id
        ).first()

        if manager is None:
            raise serializers.ValidationError(
                "You are not authorized to assign technicians for this laboratory."
            )

        if (
            technician.laboratory_id != booking.laboratory_id
            or not technician.is_active
            or technician.role != "technician"
        ):
            raise serializers.ValidationError(
                "Select an active technician from the booking's laboratory."
            )

        if booking.status not in ["confirmed", "technician_assigned"]:
            raise serializers.ValidationError(
                "Only confirmed bookings can be assigned to a technician."
            )

        attrs["assignment_by_staff"] = manager

        return attrs

    def create(self, validated_data):
        return TechnicianAssignment.objects.create(
            **validated_data
        )


class TechnicianAssignmentSerializer(serializers.ModelSerializer):
    technician_name = serializers.CharField(
        source="technician_staff.full_name",
        read_only=True,
    )

    assigned_by_name = serializers.CharField(
        source="assignment_by_staff.full_name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = TechnicianAssignment
        fields = [
            "id",
            "booking",
            "technician_staff",
            "technician_name",
            "assignment_by_staff",
            "assigned_by_name",
            "status",
            "expected_at",
            "assigned_at",
            "completed_at",
        ]
        read_only_fields = fields


class TechnicianAssignmentStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            "accepted",
            "en_route",
            "collected",
        ]
    )


class TechnicianAssignmentReassignSerializer(serializers.Serializer):
    technician_staff = serializers.UUIDField()
    expected_at = serializers.DateTimeField(required=False)


class SampleCreateSerializer(serializers.ModelSerializer):
    booking_tests = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=BookingTest.objects.all(),
        write_only=True,
    )

    class Meta:
        model = Sample
        fields = [
            "id",
            "booking",
            "sample_code",
            "sample_type",
            "booking_tests",
            "notes",
            "status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "created_at",
        ]

    def validate(self, attrs):
        request = self.context["request"]

        booking = attrs["booking"]
        booking_tests = attrs["booking_tests"]

        staff = LaboratoryStaff.objects.filter(
            user=request.user,
            laboratory_id=booking.laboratory_id,
            is_active=True,
        )

        manager = staff.filter(
            role__in=["admin", "manager"]
        ).exists()

        technician = staff.filter(
            role="technician"
        )

        if not manager:
            assigned_to_booking = TechnicianAssignment.objects.filter(
                booking=booking,
                technician_staff__in=technician,
                status__in=[
                    "assigned",
                    "accepted",
                    "en_route",
                    "collected",
                ],
            ).exists()

            if not assigned_to_booking:
                raise serializers.ValidationError(
                    "You are not authorized to register samples for this booking."
                )

        if booking.status not in [
            "technician_assigned",
            "sample_collected",
        ]:
            raise serializers.ValidationError(
                "A sample can only be registered after technician assignment."
            )

        for booking_test in booking_tests:
            if booking_test.booking_id != booking.id:
                raise serializers.ValidationError(
                    "All selected tests must belong to the same booking."
                )

        if not booking_tests:
            raise serializers.ValidationError(
                "Select at least one booking test for this sample."
            )

        if len({item.pk for item in booking_tests}) != len(booking_tests):
            raise serializers.ValidationError(
                "Duplicate booking tests are not allowed."
            )

        return attrs

    def create(self, validated_data):
        booking_tests = validated_data.pop("booking_tests")

        sample = Sample.objects.create(**validated_data)

        SampleTestLink.objects.bulk_create([
            SampleTestLink(
                sample=sample,
                booking_test=booking_test,
            )
            for booking_test in booking_tests
        ])

        return sample


class SampleTestLinkSerializer(serializers.ModelSerializer):
    booking_test_id = serializers.UUIDField(
        source="booking_test.id",
        read_only=True,
    )

    test_name = serializers.CharField(
        source="booking_test.test_name_snapshot",
        read_only=True,
    )

    class Meta:
        model = SampleTestLink
        fields = [
            "id",
            "booking_test_id",
            "test_name",
        ]


class SampleSerializer(serializers.ModelSerializer):
    sample_tests = SampleTestLinkSerializer(
        source="sample_test_link",
        many=True,
        read_only=True,
    )

    collected_by_name = serializers.CharField(
        source="collected_by_staff.full_name",
        read_only=True,
        allow_null=True,
    )

    received_by_name = serializers.CharField(
        source="received_by_staff.full_name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Sample
        fields = [
            "id",
            "booking",
            "sample_code",
            "sample_type",
            "status",
            "collected_at",
            "received_at",
            "collected_by_staff",
            "collected_by_name",
            "received_by_staff",
            "received_by_name",
            "notes",
            "created_at",
            "sample_tests",
        ]
        read_only_fields = fields


class SampleStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=Sample.Status.choices
    )
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )



class ReportUploadSerializer(serializers.ModelSerializer):
    report_file = serializers.FileField(write_only=True)

    class Meta:
        model = Report
        fields = [
            "id",
            "booking",
            "report_number",
            "report_file",
            "version",
            "status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "version",
            "status",
            "created_at",
        ]
        validators = []

    def validate(self, attrs):
        request = self.context["request"]
        booking = attrs["booking"]
        uploaded_file = attrs["report_file"]

        staff = LaboratoryStaff.objects.filter(
            user=request.user,
            laboratory_id=booking.laboratory_id,
            is_active=True,
            role__in=["admin", "manager"],
        ).first()

        if not staff:
            raise serializers.ValidationError(
                "Only laboratory admins and managers can upload reports."
            )

        if not uploaded_file.name.lower().endswith(".pdf"):
            raise serializers.ValidationError({
                "report_file": "Only PDF files are accepted."
            })

        if uploaded_file.content_type != "application/pdf":
            raise serializers.ValidationError({
                "report_file": "Only PDF files are accepted."
            })

        if uploaded_file.size == 0:
            raise serializers.ValidationError({
                "report_file": "The uploaded PDF is empty."
            })

        if uploaded_file.size > 10 * 1024 * 1024:
            raise serializers.ValidationError({
                "report_file": "Maximum report size is 10 MB."
            })

        uploaded_file.seek(0)
        if uploaded_file.read(5) != b"%PDF-":
            raise serializers.ValidationError({
                "report_file": "Invalid PDF file."
            })
        uploaded_file.seek(0)

        attrs["uploaded_by_staff"] = staff
        return attrs


class ReportSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(
        source="uploaded_by_staff.full_name",
        read_only=True,
        allow_null=True,
    )

    reviewed_by_name = serializers.CharField(
        source="reviewed_by_staff.full_name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Report
        fields = [
            "id",
            "booking",
            "report_number",
            "version",
            "status",
            "uploaded_by_staff",
            "uploaded_by_name",
            "reviewed_by_staff",
            "reviewed_by_name",
            "created_at",
            "published_at",
        ]
        read_only_fields = fields