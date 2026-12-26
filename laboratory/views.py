from django.shortcuts import render

from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView,ListAPIView,RetrieveAPIView,ListCreateAPIView,RetrieveUpdateDestroyAPIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny,IsAuthenticated
from rest_framework.exceptions import PermissionDenied,ValidationError

from .models import LaboratoryStaffRole,Laboratory,LabTestOffering,LaboratoryStaff,TestCategory,Test

from .serializers import StaffLoginSerializer,CustomerRegisterSerializer,CustomerLoginSerializer,StaffRegisterSerializer,TestSerializer,TestCategorySerializer,LabTestOfferingsSerializer

from .permissions import IsLabManagerOrAdmin

class LabStaffLoginView(TokenObtainPairView):
    serializer_class = StaffLoginSerializer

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

        # Public users only see available offerings.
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



    