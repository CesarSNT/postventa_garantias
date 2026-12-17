from django.shortcuts import render

from properties.models import Owner

from .models import Claim, Status
from .permissions import owner_required


@owner_required
def my_claims(request):
    """Owner portal: every case that belongs to the logged-in owner."""
    owner = Owner.objects.filter(user=request.user).first()
    claims = []
    if owner:
        claims = list(Claim.objects.filter(owner=owner)
                      .select_related("apartment__tower__project", "category", "assigned_to"))
    open_claims = [c for c in claims if c.is_open]
    return render(request, "claims/my_claims.html", {
        "owner": owner,
        "claims": claims,
        "open_count": len(open_claims),
        "to_rate": [c for c in claims if c.status == Status.RESOLVED],
    })