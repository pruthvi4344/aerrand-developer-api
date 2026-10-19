from rest_framework import permissions

from .models import ApiKey


class HasApiScope(permissions.BasePermission):
    """Checks the key has the permission the view needs.

    On a view:  required_scope = "aerrands:write"
    Missing permission -> 403.
    """

    message = "This API key does not have the permission needed for this request."

    def has_permission(self, request, view):
        required = getattr(view, "required_scope", None)
        if required is None:
            return True  # any valid key may call this endpoint
        api_key = request.auth
        if not isinstance(api_key, ApiKey):
            return False
        if required not in api_key.scopes:
            self.message = f"This API key is missing the '{required}' permission."
            return False
        return True
