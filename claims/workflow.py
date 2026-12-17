"""Business rules for the life cycle of a claim. Views only call these functions."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Claim, ClaimPhoto, ClaimUpdate, Rating, Status

ALLOWED = {
    Status.RECEIVED: {Status.ASSIGNED, Status.REJECTED},
    Status.ASSIGNED: {Status.IN_PROGRESS, Status.RESOLVED, Status.REJECTED},
    Status.IN_PROGRESS: {Status.RESOLVED, Status.REJECTED},
    Status.RESOLVED: {Status.IN_PROGRESS, Status.CLOSED},
    Status.CLOSED: set(),
    Status.REJECTED: set(),
}
ENGINEER_TARGETS = {Status.IN_PROGRESS, Status.RESOLVED}
NEEDS_COMMENT = {Status.RESOLVED, Status.REJECTED}


def staff_name(user):
    return user.get_full_name() or user.username


def allowed_statuses(claim, user):
    """Statuses the user can pick in the status form (assignment has its own form)."""
    targets = set(ALLOWED[claim.status]) - {Status.ASSIGNED}
    if not user.is_postventa_admin:
        if claim.assigned_to_id != user.id:
            return []
        targets &= ENGINEER_TARGETS
    return [(s.value, s.label) for s in Status if s in targets]


def _log(claim, by, comment, visible=True):
    return ClaimUpdate.objects.create(claim=claim, author=by, status=claim.status,
                                      comment=comment.strip(), visible_to_owner=visible)


def _mark_response(claim, by):
    if by is not None and claim.first_response_at is None:
        claim.first_response_at = timezone.now()


@transaction.atomic
def change_status(claim, new_status, by=None, comment="", visible=True, photos=()):
    new_status = Status(new_status)
    if new_status not in ALLOWED[claim.status]:
        raise ValidationError(
            f"No se puede pasar de '{claim.get_status_display()}' a '{new_status.label}'.")
    if new_status in NEEDS_COMMENT and not comment.strip():
        raise ValidationError("Este cambio de estado requiere un comentario.")
    now = timezone.now()
    claim.status = new_status
    _mark_response(claim, by)
    if new_status == Status.RESOLVED:
        claim.resolved_at = now
    elif new_status == Status.IN_PROGRESS:
        claim.resolved_at = None  # reopened
    if new_status in (Status.CLOSED, Status.REJECTED):
        claim.closed_at = now
    claim.save()
    for image in photos:
        ClaimPhoto.objects.create(claim=claim, image=image, kind=ClaimPhoto.Kind.SOLUTION)
    return _log(claim, by, comment, visible)


@transaction.atomic
def assign_claim(claim, engineer, by, comment=""):
    if not claim.is_open or claim.status == Status.RESOLVED:
        raise ValidationError("Solo se pueden asignar casos abiertos y no reparados.")
    previous = claim.assigned_to
    claim.assigned_to = engineer
    _mark_response(claim, by)
    if claim.status == Status.RECEIVED:
        claim.status = Status.ASSIGNED
    claim.save()
    verb = "reasignado a" if previous and previous != engineer else "asignado a"
    text = f"Caso {verb} {staff_name(engineer)}."
    if comment.strip():
        text += f" {comment.strip()}"
    return _log(claim, by, text)


def take_claim(claim, user):
    if claim.assigned_to_id is not None:
        raise ValidationError("Este caso ya tiene un responsable.")
    return assign_claim(claim, user, user, "Tomado por el técnico.")


@transaction.atomic
def rate_claim(claim, score, comment=""):
    """Owner confirms the repair: stores the rating and closes the claim."""
    if claim.status != Status.RESOLVED:
        raise ValidationError("Solo puede calificar un caso que ya fue reparado.")
    Rating.objects.create(claim=claim, score=score, comment=comment.strip())
    text = f"Cerrado por el propietario. Calificación: {score}/5."
    if comment.strip():
        text += f" {comment.strip()}"
    return change_status(claim, Status.CLOSED, by=None, comment=text)


def reopen_claim(claim, comment=""):
    """Owner says the problem persists: back to 'En reparación'."""
    if claim.status != Status.RESOLVED:
        raise ValidationError("Solo puede reabrir un caso que figura como reparado.")
    text = "El propietario informa que el problema persiste."
    if comment.strip():
        text += f" {comment.strip()}"
    return change_status(claim, Status.IN_PROGRESS, by=None, comment=text)
