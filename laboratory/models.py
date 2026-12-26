import uuid

from django.db import models
from django.db.models import F,Q
from django.db.models.functions import Now,Lower
from django.utils import timezone
from django.conf import settings

class UUIDPrimaryKeyModel(models.Model) :
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    class Meta :
        abstract = True

class TimestampedModel(models.Model) :
    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )
    updated_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    def save(self, *args, **kwargs) :
        if self.pk and not self._state.adding:
            self.updated_at = timezone.now()

            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {
                    "updated_at"
                }
        super().save(*args,**kwargs)

    class Meta:
        abstract = True

class Patient(UUIDPrimaryKeyModel,TimestampedModel) :
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patient_profile"
    )

    full_name = models.CharField(max_length=160)

    email = models.EmailField(
        max_length=254,
        null=True,
        blank=True
    )

    phone = models.CharField(max_length=25)

    dob = models.DateField(
        null=True,
        blank=True
    )

    is_active = models.BooleanField(
        default=True,
        db_default=True
    )

    class Meta :
        db_table = "patient"
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["phone"],
                name="idx_patient_phone"
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=models.Q(email__isnull=False),
                name = "uq_patient_email_ci"
            ),
        ]

    def __str__(self):
        return self.full_name

class PatientAddress(UUIDPrimaryKeyModel):

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="addresses",
        db_index=False
    )
    label = models.CharField(
        max_length=50,
        null=True,
        blank=True
    )
    address_line_1 = models.CharField(max_length=200)
    address_line_2 = models.CharField(
        max_length=200,
        null=True,
        blank=True
    )
    landmark = models.CharField(
        max_length=150,
        null=True,
        blank=True
    )

    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=15)

    # latitude = models.DecimalField(
    #     max_digits=9,
    #     decimal_places=6,
    #     null=True,
    #     blank=True
    # )

    # longitude = models.DecimalField(
    #     max_digits=9,
    #     decimal_places=6,
    #     null=True,
    #     blank=True
    # )

    is_default = models.BooleanField(
        default=False,
        db_default=False
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    class Meta:
        db_table = "patient_addresses"

        indexes = [
            models.Index(
                fields=["patient"],
                name="idx_addr_patient"
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["patient"],
                condition=models.Q(is_default=True),
                name = "uq_patient_default_addr"
            )
        ]

    def __str__(self):
        return f"{self.patient.full_name} - {self.label or self.address_line_1}"

class Laboratory(UUIDPrimaryKeyModel,TimestampedModel):

    class VerificationStatus(models.TextChoices):
        PENDING = "pending","Pending"
        VERIFIED = "verified","Verified"
        REJECTED = "rejected","Rejected"

    name = models.CharField(max_length=180)

    registration_number = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    email = models.CharField(
        max_length=254,
        null=True,
        blank=True
    )

    phone = models.CharField(max_length=25)

    address_line_1 = models.CharField(max_length=200)
    address_line_2 = models.CharField(
        max_length=200,
        null=True,
        blank=True
    )
    landmark = models.CharField(
        max_length=150,
        null=True,
        blank=True
    )

    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=15)

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "laboratories"

        constraints = [
            models.UniqueConstraint(
                fields=["registration_number"],
                condition=models.Q(
                    registration_number__isnull = False
                ),
                name = "uq_lab_reg_number"
            )
        ]
        indexes = [
            models.Index(
                fields=["city","state"],
                name = "idx_lab_city_state"
            )
        ]

    def __str__(self):
        return self.name

class LaboratoryStaffRole(models.TextChoices):
    ADMIN = "admin", "Admin"
    MANAGER = "manager", "Manager"
    TECHNICIAN = "technician", "Technician"


class LaboratoryStaff(UUIDPrimaryKeyModel):

    laboratory = models.ForeignKey(
        Laboratory,
        on_delete=models.PROTECT,
        related_name="staff_members"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="laboratory_memberships"
    )

    full_name = models.CharField(max_length=160)

    phone = models.CharField(max_length=25)

    role = models.CharField(
        max_length=30,
        choices=LaboratoryStaffRole.choices
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta :
        db_table = "laboratory_staff"

        constraints = [
            models.UniqueConstraint(
                fields=["laboratory","user"],
                name="uq_staff_lab_user"
            )
        ]

        indexes = [
            models.Index(
                fields = ["laboratory","role","is_active"],
                name = "idx_staff_lab_role"
            )
        ]

    def __str__(self):
        return f"{self.full_name} - {self.role}"

# payment and locations will be added future 

class TestCategory(UUIDPrimaryKeyModel):

    name = models.CharField(
        max_length=120,
        unique=True
    )

    description = models.TextField(
        null=True,
        blank=True
    )

    is_active = models.BooleanField(
        default=True,
        db_default=True
    )

    class Meta:
        db_table = "test_categories"
        ordering = ["name"]

    def __str__(self):
        return self.name

class Test(UUIDPrimaryKeyModel):

    category = models.ForeignKey(
        TestCategory,
        on_delete=models.PROTECT,
        related_name="tests",
        null=True,
        blank=True,
        db_index=False
    )

    code = models.CharField(
        max_length=60,
        unique=True
    )

    name = models.CharField(max_length=180)

    description = models.TextField(
        null=True,
        blank=True
    )

    default_sample_type = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    preparation_instructions = models.TextField(
        null=True,
        blank=True
    )

    is_active = models.BooleanField(
        default=True,
        db_default=True
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    class Meta :
        db_table = "tests"
        ordering = ["name"]

        indexes = [
            models.Index(
                fields=["category","is_active"],
                name="idx_test_category_active"
            ),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"

class LabTestOffering(UUIDPrimaryKeyModel):

    laboratory = models.ForeignKey(
        Laboratory,
        on_delete=models.PROTECT,
        related_name="test_offerings",
        db_index=False
    )

    test = models.ForeignKey(
        Test,
        on_delete=models.PROTECT,
        related_name="laboratory_offerings",
        db_index=False
    )

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    currency = models.CharField(
        max_length=3,
        default="INR",
        db_default="INR"
    )

    sample_type = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )

    preparation_instructions = models.TextField(
        null=True,
        blank=True
    )

    is_available = models.BooleanField(
        default=True,
        db_default=True
    )

    updated_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    class Meta:
        db_table = "lab_test_offerings"

        constraints = [
            models.UniqueConstraint(
                fields=["laboratory","test"],
                name = "uq_lab_test_offering"
            ),
            models.CheckConstraint(
                condition=models.Q(price__gte=0),
                name = "ck_offering_price_nonneg"
            ),
        ]

        indexes = [
            models.Index(
                fields=["laboratory","is_available"],
                name = "idx_offer_lab_avail"
            ),
            models.Index(
                fields=["test"],
                name = "idx_offer_test"
            ),
        ]

    def __str__(self):
        return f"{self.laboratory.name}: {self.test.name}"


class AppointmentSlot(UUIDPrimaryKeyModel):

    class ServiceType(models.TextChoices):
        HOME_COLLECTION = "home_collection","Home_Collection"
        LAB_VISIT = "lab_visit","Lab_Visit"

    laboratory = models.ForeignKey(
        Laboratory,
        on_delete=models.PROTECT,
        related_name="appointment_slots",
        db_index = False
    )

    service_type = models.CharField(
        max_length=25,
        choices=ServiceType.choices
    )

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    capacity = models.PositiveIntegerField()

    is_open = models.BooleanField(
        default=True,
        db_default=True
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    class Meta :
        db_table = "appointment_slots"
        ordering = ["starts_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["laboratory","service_type","starts_at"],
                name = "uq_lab_service_slot"
            ),
            models.CheckConstraint(
                condition=models.Q(capacity__gt=0),
                name="ck_slot_capacity_slot"
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=F("starts_at")),
                name="ck_slot_time_order"
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "laboratory",
                    "service_type",
                    "starts_at",
                    "is_open"
                ],
                name="idx_slot_search"
            ),
        ]

    def __str__(self):
        return f"{self.laboratory.name}-{self.starts_at}"

class ServiceType(models.TextChoices):
        HOME_COLLECTION = "home_collection", "Home Collection"
        LAB_VISIT = "lab_visit", "Laboratory Visit"

class Status(models.TextChoices):
    PENDING_PAYMENT = "pending_payment", "Pending Payment"
    CONFIRMED = "confirmed", "Confirmed"
    ACCEPTED = "accepted", "Accepted"
    TECHNICIAN_ASSIGNED = "technician_assigned", "Technician Assigned"
    COLLECTION_IN_PROGRESS = "collection_in_progress", "Collection In Progress"
    SAMPLE_COLLECTED = "sample_collected", "Sample Collected"
    SAMPLE_RECEIVED = "sample_received", "Sample Received"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    REPORT_READY = "report_ready", "Report Ready"
    CANCELLED = "cancelled", "Cancelled"
    REJECTED = "rejected", "Rejected"
    RECOLLECTION_REQUIRED = "recollection_required", "Recollection Required"

class Booking(UUIDPrimaryKeyModel,TimestampedModel):

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="bookings",
        db_index = False
    )

    laboratory = models.ForeignKey(
        Laboratory,
        on_delete=models.PROTECT,
        related_name="bookings",
        db_index = False
    )

    appointment_slot = models.ForeignKey(
        AppointmentSlot,
        on_delete=models.PROTECT,
        related_name="bookings",
        db_index=False
    )

    service_type = models.CharField(
        max_length=25,
        choices=ServiceType.choices
    )

    patient_address = models.ForeignKey(
        PatientAddress,
        on_delete=models.SET_NULL,
        related_name="bookings",
        null=True,
        blank=True,
        db_index=False
    )

    collection_address_line_1 = models.CharField(
        max_length=200,
        null=True,
        blank=True
    )

    collection_address_line_2 = models.CharField(
        max_length=200,
        null=True,
        blank=True
    )

    collection_city = models.CharField(
        max_length=200,
        null=True,
        blank=True
    )

    collection_state = models.CharField(
        max_length=15,
        null=True,
        blank=True
    )

    collection_postal_code = models.CharField(
        max_length=15,
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING_PAYMENT,
        db_default=Status.PENDING_PAYMENT
    )

    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    currency = models.CharField(
        max_length=3,
        default="INR",
        db_default="INR"
    )

    patient_notes = models.TextField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "bookings"
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(total_amount__gte=0),
                name="ck_booking_amount_nonneg"
            ),

            models.CheckConstraint(
                condition=(
                    ~Q(service_type="home_collection")
                    | Q(collection_address_line_1__isnull=False)
                ),
                name="ck_booking_home_address"
            ),

            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        value for value, label in Status.choices
                    ]
                ),
                name="ck_booking_status"
            ),
        ]

        indexes = [
            models.Index(
                fields=["patient", "-created_at"],
                name="idx_booking_patient"
            ),

            models.Index(
                fields=["laboratory", "status", "-created_at"],
                name="idx_booking_lab_status"
            ),

            models.Index(
                fields=["appointment_slot"],
                name="idx_booking_slot"
            ),
        ]

    def __str__(self):
        return f"Booking {self.pk} - {self.status}"

class BookingTest(UUIDPrimaryKeyModel):

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="booking_tests",
        db_index=False
    )

    lab_test_offering = models.ForeignKey(
        LabTestOffering,
        on_delete=models.PROTECT,
        related_name="booking_tests",
        db_index=False
    )

    test_code_snapshot = models.CharField(max_length=60)

    test_name_snapshot = models.CharField(max_length=180)

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    quantity = models.PositiveIntegerField(
        default=1,
        db_default=1
    )

    line_total = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    class Meta:
        db_table = "booking_tests"

        constraints = [
            models.CheckConstraint(
                condition=Q(unit_price__gte=0),
                name="ck_bt_unit_price_nonneg"
            ),

            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="ck_bt_quantity_positive"
            ),

            models.CheckConstraint(
                condition=Q(line_total__gte=0),
                name="ck_bt_line_total_nonneg"
            ),
        ]

        indexes = [
            models.Index(
                fields=["booking"],
                name="idx_booking_tests_booking"
            ),
        ]

    def __str__(self):
        return f"{self.test_name_snapshot} - {self.booking_id}"

class TechnicianAssignment(UUIDPrimaryKeyModel):

    class Status(models.TextChoices):
        ASSIGNED = "assigned", "Assigned"
        ACCEPTED = "accepted", "Accepted"
        EN_ROUTE = "en_route", "En Route"
        COLLECTED = "collected", "Collected"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="technician_assignment",
        db_index=False
    )

    technician_staff = models.ForeignKey(
        LaboratoryStaff,
        on_delete=models.PROTECT,
        related_name="technician_assignment",
        db_index=False
    )

    assignment_by_staff = models.ForeignKey(
        LaboratoryStaff,
        on_delete=models.SET_NULL,
        related_name="assignment_created",
        null=True,
        blank = True,
        db_index=False
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ASSIGNED,
        db_default="assigned"
    )

    expected_at = models.DateTimeField(
        default = timezone.now,
        db_default=Now()
    )

    assigned_at = models.DateTimeField(
        default= timezone.now,
        db_default=Now()
    )

    completed_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now(),
        null=True,
        blank=True
    )

    class Meta:
        db_table = "technician_assignments"

        constraints = [
            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        value for value, label in Status.choices
                    ]
                ),
                name="ck_assignment_status"
            ),
        ]

        indexes = [
            models.Index(
                fields=["technician_staff", "status"],
                name="idx_assign_tech_status"
            ),

            models.Index(
                fields=["booking", "-assigned_at"],
                name="idx_assign_booking"
            ),
        ]

    def __str__(self):
        return f"{self.technician_staff.full_name} - {self.booking_id}"

class Sample(UUIDPrimaryKeyModel):

    class Status(models.TextChoices):
        EXPECTED = "expected", "Expected"
        COLLECTED = "collected", "Collected"
        RECEIVED = "received", "Received"
        PROCESSING = "processing", "Processing"
        REJECTED = "rejected", "Rejected"
        CONSUMED = "consumed", "Consumed"

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="samples",
        db_index=False
    )

    sample_code = models.CharField(
        max_length=100,
        unique=True
    )

    sample_type = models.CharField(max_length=100)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.EXPECTED,
        db_default="expected"
    )

    collected_at = models.DateTimeField(
        null=True,
        blank=True
    )

    received_at = models.DateTimeField(
        null=True,
        blank=True
    )

    collected_by_staff = models.ForeignKey(
        LaboratoryStaff,
        on_delete=models.SET_NULL,
        related_name="samples_collected",
        null=True,
        blank=True,
        db_index=False
    )

    received_by_staff = models.ForeignKey(
        LaboratoryStaff,
        on_delete=models.SET_NULL,
        related_name="samples_received",
        null=True,
        blank=True,
        db_index=False
    )

    notes = models.TextField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    class Meta:
        db_table = "samples"

        constraints = [
            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        value for value, label in Status.choices
                    ]
                ),
                name="ck_sample_status"
            ),
        ]

        indexes = [
            models.Index(
                fields=["booking"],
                name="idx_samples_booking"
            ),

            models.Index(
                fields=["status"],
                name="idx_samples_status"
            ),
        ]

    def __str__(self):
        return self.sample_code

class SampleTestLink(UUIDPrimaryKeyModel):
    sample = models.ForeignKey(
        Sample,
        on_delete=models.PROTECT,
        related_name="sample_test_link",
        db_index = False
    )

    booking_test = models.ForeignKey(
        BookingTest,
        on_delete=models.PROTECT,
        related_name="sample_test_link",
        db_index=False
    )

    class Meta:
        db_table = "sample_test_link"

        constraints = [
            models.UniqueConstraint(
                fields=["sample","booking_test"],
                name="uq_sample_booking_test"
            ),
        ]

    def __str__(self):
        return f"{self.sample.sample_code} - {self.booking_test_id}" 

# booking_test_id ?????

class ReportStatus(models.TextChoices):
        DRAFT = "draft", "Draft"
        UNDER_REVIEW = "under_review", "Under Review"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"

class Report(UUIDPrimaryKeyModel):

    booking = models.ForeignKey(
        Booking,
        on_delete=models.PROTECT,
        related_name="reports",
        db_index=False
    )

    report_number = models.CharField(
        max_length=100,
        unique=True
    )

    version = models.PositiveIntegerField(
        default=1,
        db_default=1
    )

    storage_object_key = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=ReportStatus.choices,
        default=ReportStatus.DRAFT,
        db_default="draft"
    )

    uploaded_by_staff = models.ForeignKey(
        LaboratoryStaff,
        on_delete=models.SET_NULL,
        related_name="report_uploaded",
        null=True,
        blank=True,
        db_index=False
    )

    reviewed_by_staff = models.ForeignKey(
        LaboratoryStaff,
        on_delete=models.SET_NULL,
        related_name="reports_reviewed",
        null=True,
        blank=True,
        db_index=False
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        db_default=Now()
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "reports"

        constraints = [
            models.UniqueConstraint(
                fields = ["booking","version"],
                name="uq_report_booking_version"
            ),

            models.CheckConstraint(
                condition=models.Q(version__gt=0),
                name="ck_report_version_positive"
            ),

            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        value for value,label in ReportStatus.choices
                    ]
                ),
                name="ck_report_status"
            )
        ]

        indexes = [
            models.Index(
                fields=["booking","status"],
                name="idx_reports_booking_status"
            ),
        ]

    def __str__(self):
        return self.repot_number
