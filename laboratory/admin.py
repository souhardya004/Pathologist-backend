from django.contrib import admin
from .models import (
    Patient,
    Laboratory,
    LaboratoryStaff,
    TestCategory,
    Test,
    LabTestOffering,
    AppointmentSlot,
    Booking,
    BookingTest,
    TechnicianAssignment,
    Sample,
    SampleTestLink,
    Report,
    PatientAddress,
)


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("id", "full_name", "email", "phone", "is_active", "created_at")
    search_fields = ("full_name", "email", "phone")
    list_filter = ("is_active",)


@admin.register(PatientAddress)
class PatientAddressAdmin(admin.ModelAdmin):
    list_display = ("id", "patient", "created_at")
    search_fields = ("patient__full_name", "patient__phone")


@admin.register(Laboratory)
class LaboratoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


@admin.register(LaboratoryStaff)
class LaboratoryStaffAdmin(admin.ModelAdmin):
    list_display = (
        "id", "full_name", "user", "laboratory",
        "role", "phone", "is_active", "created_at"
    )
    list_filter = ("role", "is_active", "laboratory")
    search_fields = (
        "full_name", "phone", "user__email", "laboratory__name"
    )


@admin.register(TestCategory)
class TestCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category")
    list_filter = ("category",)
    search_fields = ("name",)


@admin.register(LabTestOffering)
class LabTestOfferingAdmin(admin.ModelAdmin):
    list_display = ("id", "laboratory", "test")
    list_filter = ("laboratory",)
    search_fields = ("laboratory__name", "test__name")


@admin.register(AppointmentSlot)
class AppointmentSlotAdmin(admin.ModelAdmin):
    list_display = ("id", "laboratory")
    list_filter = ("laboratory",)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id", "patient", "laboratory",
        "service_type", "status", "total_amount", "created_at"
    )
    list_filter = ("status", "service_type", "laboratory")
    search_fields = (
        "patient__full_name", "patient__phone", "laboratory__name"
    )


@admin.register(BookingTest)
class BookingTestAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "lab_test_offering")
    search_fields = ("booking__id",)



@admin.register(TechnicianAssignment)
class TechnicianAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking",
        "technician_staff",
        "assignment_by_staff",
        "status",
        "expected_at",
        "assigned_at",
        "completed_at",
    )

    list_filter = (
        "status",
        "expected_at",
        "assigned_at",
    )

    search_fields = (
        "technician_staff__full_name",
        "technician_staff__phone",
        "booking__id",
    )

    readonly_fields = (
        "assigned_at",
    )



@admin.register(Sample)
class SampleAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "sample_code")
    search_fields = ("sample_code",)


@admin.register(SampleTestLink)
class SampleTestLinkAdmin(admin.ModelAdmin):
    list_display = ("id", "sample", "booking_test")
    search_fields = ("sample__sample_code",)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "booking")
    search_fields = ("booking__id",)

