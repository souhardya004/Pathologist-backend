from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import LabStaffLoginView,LaboratoryAPIHome,CustomerRegisterView,CustomerLoginView,StaffRegisterView,TestCategoryListView,TestDetailView,TestListView,LabTestOfferingListCreateView,LabTestOfferingDetailView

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
]
