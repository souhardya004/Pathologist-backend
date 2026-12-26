from rest_framework.permissions import BasePermission

from .models import LaboratoryStaff,LaboratoryStaffRole

class IsLabManagerOrAdmin(BasePermission):

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated :
            return False

        return LaboratoryStaff.objects.filter(
            user = request.user,
            is_active = True,
            role__in = [
                LaboratoryStaffRole.ADMIN,
                LaboratoryStaffRole.MANAGER
            ],
        ).exists()