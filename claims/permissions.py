from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def staff_required(view):
    """Only admins and engineers. Owners who log in are sent to their own page."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.is_owner:
            return redirect("my_claims")
        return view(request, *args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_postventa_admin:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def owner_required(view):
    """Only owners. Staff who open an owner page are sent to the panel."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_owner:
            return redirect("panel")
        return view(request, *args, **kwargs)
    return wrapper