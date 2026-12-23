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
    auth_subject = models.CharField(
        max_length=254,
        unique=True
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

class TestCatagory(UUIDPrimaryKeyModel):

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
        TestCatagory,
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