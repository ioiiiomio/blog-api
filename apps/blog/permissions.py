from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.blog.models import Post


DELETE_METHOD = "DELETE"


class IsAuthorOrStaffCanDelete(BasePermission):
    # reading - everyone, changing - only author, deleting - author or staff

    def has_object_permission(self, request: Request, view: APIView, obj: Post) -> bool:
        if request.method in SAFE_METHODS:
            return True

        is_author = obj.author_id == request.user.id
        if request.method == DELETE_METHOD:
            return is_author or request.user.is_staff
        return is_author
