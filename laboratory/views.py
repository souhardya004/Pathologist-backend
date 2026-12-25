from django.shortcuts import render

from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny,IsAuthenticated
from rest_framework.exceptions import PermissionDenied

from .models import LaboratoryStaffRole

from .serializers import StaffLoginSerializer,CustomerRegisterSerializer,CustomerLoginSerializer,StaffRegisterSerializer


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

