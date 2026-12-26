from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework.exceptions import AuthenticationFailed

from django.contrib.auth import get_user_model,authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from .models import LaboratoryStaff,Patient,LaboratoryStaffRole,Test,TestCategory,LabTestOffering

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

class StaffLoginSerializer(TokenObtainPairSerializer):

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        staff = LaboratoryStaff.objects.filter(
            user_id = user.pk,
            is_active = True,
            laboratory__is_active = True
        ).first()

        if not staff:
            raise AuthenticationFailed(
                "You are not an active laboratory satff member."
            )

        token["staff_id"] = str(staff.id)
        token["laboratory_id"] = str(staff.laboratory_id)
        token["role"] = staff.role

        return token

    def validate(self,attrs) :

        data = super().validate(attrs)

        staff = LaboratoryStaff.objects.get(
            user_id=self.user.pk,
            is_active=True
        )

        data["staff"] = {
            "id": str(staff.id),
            "name": staff.full_name,
            "role": staff.role,
            "laboratory_id": str(staff.laboratory_id),
        }

        return data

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
