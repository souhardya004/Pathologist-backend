from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import LabStaffLoginView,LaboratoryAPIHome,CustomerRegisterView,CustomerLoginView,StaffRegisterView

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
    )
]
