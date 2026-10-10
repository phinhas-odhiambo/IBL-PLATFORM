from rest_framework.permissions import BasePermission

def is_faculty_user(user):
    return bool(user and user.is_authenticated and (
        user.is_staff or user.role in {'ADMIN', 'ACADEMIC_SUPERVISOR'}
    ))


class IsFaculty(BasePermission):
    def has_permission(self, request, view):
        return is_faculty_user(request.user)


class IsStudent(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (
            request.user.role == 'STUDENT' and hasattr(request.user, 'student_profile')
        ))


class IsFacultyOrStudent(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)
