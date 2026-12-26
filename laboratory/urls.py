from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import (LabStaffLoginView,LaboratoryAPIHome,CustomerRegisterView,CustomerLoginView,StaffRegisterView,
                    TestCategoryListView,TestDetailView,TestListView,LabTestOfferingListCreateView,
                    LabTestOfferingDetailView,AppointmentSlotDetailView,AppointmentSlotListCreateView,BookingListCreateView,
                    BookingStatusUpdateView,BookingCancelView,BookingDetailView,TechnicianAssignmentListCreateView,TechnicianAssignmentDetailView,
                    TechnicianAssignmentReassignView,TechnicianAssignmentStatusView,SampleDetailView,SampleListCreateView,SampleStatusView,
                    ReportDetailView,ReportDownloadView,ReportListCreateView,ReportPublishView,ReportReviewView,ReportSubmitReviewView,ReportWithdrawView)

from drf_spectacular.views import SpectacularAPIView,SpectacularSwaggerView,SpectacularRedocView


urlpatterns = [
    path('', LaboratoryAPIHome.as_view()),
    path(
        "auth/staff/login/",
        LabStaffLoginView.as_view(),
        name="staff-login"
    ),
    path(
        "auth/staff/register/",
        StaffRegisterView.as_view(),
        name="staff-register"
    ),

    path(
        "auth/refresh/",
        TokenRefreshView.as_view(),
        name="token-refresh"
    ),

    path(
        "auth/customer/register/",
        CustomerRegisterView.as_view(),
        name = "customer-register"
    ),

    path(
        "auth/customer/login/",
        CustomerLoginView.as_view(),
        name = "customer-login"
    ),

    path(
        "tests/categories/",
        TestCategoryListView.as_view(),
        name="test-category-list",
    ),

    path(
        "tests/",
        TestListView.as_view(),
        name="test-list",
    ),

    path(
        "tests/<uuid:pk>/",
        TestDetailView.as_view(),
        name="test-detail",
    ),

    path(
        "lab-tests/",
        LabTestOfferingListCreateView.as_view(),
        name="lab-test-list-create",
    ),

    path(
        "lab-tests/<uuid:pk>/",
        LabTestOfferingDetailView.as_view(),
        name="lab-test-detail",
    ),

    path(
        "appointment-slots/",
        AppointmentSlotListCreateView.as_view(),
        name="appointment-slot-list-create",
    ),

    path(
        "appointment-slots/<uuid:pk>/",
        AppointmentSlotDetailView.as_view(),
        name="appointment-slot-detail",
    ),

    path(
        "bookings/",
        BookingListCreateView.as_view(),
        name="booking-list-create",
    ),

    path(
        "bookings/<uuid:pk>/",
        BookingDetailView.as_view(),
        name="booking-detail",
    ),

    path(
        "bookings/<uuid:pk>/cancel/",
        BookingCancelView.as_view(),
        name="booking-cancel",
    ),

    path(
        "bookings/<uuid:pk>/status/",
        BookingStatusUpdateView.as_view(),
        name="booking-status-update",
    ),

    path(
        "technician-assignments/",
        TechnicianAssignmentListCreateView.as_view(),
        name="technician-assignment-list-create",
    ),
    path(
        "technician-assignments/<uuid:pk>/",
        TechnicianAssignmentDetailView.as_view(),
        name="technician-assignment-detail",
    ),
    path(
        "technician-assignments/<uuid:pk>/status/",
        TechnicianAssignmentStatusView.as_view(),
        name="technician-assignment-status",
    ),
    path(
        "technician-assignments/<uuid:pk>/reassign/",
        TechnicianAssignmentReassignView.as_view(),
        name="technician-assignment-reassign",
    ),

    path(
        "samples/",
        SampleListCreateView.as_view(),
        name="sample-list-create",
    ),
    path(
        "samples/<uuid:pk>/",
        SampleDetailView.as_view(),
        name="sample-detail",
    ),
    path(
        "samples/<uuid:pk>/status/",
        SampleStatusView.as_view(),
        name="sample-status",
    ),

    path(
        "reports/",
        ReportListCreateView.as_view(),
        name="report-list-create",
    ),
    path(
        "reports/<uuid:pk>/",
        ReportDetailView.as_view(),
        name="report-detail",
    ),
    path(
        "reports/<uuid:pk>/submit-review/",
        ReportSubmitReviewView.as_view(),
        name="report-submit-review",
    ),
    path(
        "reports/<uuid:pk>/review/",
        ReportReviewView.as_view(),
        name="report-review",
    ),
    path(
        "reports/<uuid:pk>/publish/",
        ReportPublishView.as_view(),
        name="report-publish",
    ),
    path(
        "reports/<uuid:pk>/withdraw/",
        ReportWithdrawView.as_view(),
        name="report-withdraw",
    ),
    path(
        "reports/<uuid:pk>/download/",
        ReportDownloadView.as_view(),
        name="report-download",
    ),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),

    path(
        "docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),

    path(
        "redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
