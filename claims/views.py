from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from . import workflow
from .forms import ClaimReportForm, RatingForm, TrackingForm
from classification.constants import Urgency
from classification.services import sla_hours

from .models import Claim, ClaimPhoto, Status
from properties.models import Owner

def _human_time(hours):
    if hours < 24:
        return f"{hours} horas"
    days = round(hours / 24)
    return "1 día" if days == 1 else f"{days} días"


def home(request):
    times = [(Urgency(u).label, _human_time(sla_hours(u)))
             for u in (Urgency.CRITICAL, Urgency.HIGH, Urgency.MEDIUM, Urgency.LOW)]
    return render(request, "claims/home.html", {"response_times": times})


PROGRESS = [(Status.RECEIVED, "Recibido"), (Status.ASSIGNED, "Asignado"),
            (Status.IN_PROGRESS, "En reparación"), (Status.RESOLVED, "Reparado"),
            (Status.CLOSED, "Cerrado")]
NEXT_HINT = {
    Status.RECEIVED: "Recibimos su solicitud. Pronto asignaremos un técnico.",
    Status.ASSIGNED: "Ya hay un responsable de su caso. Se comunicará con usted para coordinar la visita.",
    Status.IN_PROGRESS: "El técnico está trabajando en su caso. Aquí verá cada avance.",
    Status.RESOLVED: "Marcamos su caso como reparado. Califique la solución para cerrarlo, o reábralo si el problema continúa.",
    Status.CLOSED: "Su caso está cerrado. Gracias por su calificación.",
    Status.REJECTED: "Este caso no aplica para garantía. Lea la explicación en el historial.",
}


def progress_steps(claim):
    if claim.status == Status.REJECTED:
        return []
    current = [s for s, _ in PROGRESS].index(claim.status)
    steps = []
    for i, (value, label) in enumerate(PROGRESS):
        state = "done" if i < current or claim.status == Status.CLOSED else "current" if i == current else "todo"
        steps.append({"label": label, "state": state, "number": i + 1})
    return steps


def _owner_initial(user):
    """A logged-in owner does not have to retype their data."""
    if not user.is_authenticated or not user.is_owner:
        return {}
    owner = Owner.objects.filter(user=user).first()
    if not owner:
        return {}
    initial = {"document_number": owner.document_number, "phone": owner.phone, "email": owner.email}
    apartments = list(owner.apartments.select_related("tower")[:2])
    if len(apartments) == 1:
        initial.update(tower=apartments[0].tower_id, apartment_number=apartments[0].number)
    return initial

def report(request):
    form = ClaimReportForm(request.POST or None, request.FILES or None,
                           initial=_owner_initial(request.user))
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        owner = data["owner"]
        # Keep contact details fresh without overwriting existing values with blanks.
        changed = False
        for field in ("phone", "email"):
            if data.get(field) and getattr(owner, field) != data[field]:
                setattr(owner, field, data[field])
                changed = True
        with transaction.atomic():
            if changed:
                owner.save()
            claim = Claim.objects.create(
                apartment=data["apartment"], owner=owner, category=data["category"],
                title=data["title"], description=data["description"])
            for image in data["photos"]:
                ClaimPhoto.objects.create(claim=claim, image=image)
        return redirect("report_done", code=claim.code)
    return render(request, "claims/report.html", {"form": form})


def report_done(request, code):
    claim = get_object_or_404(Claim, code=code)
    return render(request, "claims/report_done.html", {"claim": claim})


def track(request):
    form = TrackingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        code = form.cleaned_data["code"]
        if Claim.objects.filter(code=code).exists():
            return redirect("track_detail", code=code)
        messages.error(request, "No encontramos una solicitud con ese código. Verifique que esté completo.")
    return render(request, "claims/track.html", {"form": form})


def track_detail(request, code):
    claim = get_object_or_404(Claim.objects.select_related("apartment__tower__project", "category"),
                              code=code.upper())
    rating_form = RatingForm()
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "rate":
                rating_form = RatingForm(request.POST)
                if not rating_form.is_valid():
                    raise ValidationError("Seleccione una calificación de 1 a 5.")
                workflow.rate_claim(claim, rating_form.cleaned_data["score"],
                                    rating_form.cleaned_data["comment"])
                messages.success(request, "Gracias por calificar. Su caso quedó cerrado.")
            elif action == "reopen":
                workflow.reopen_claim(claim, request.POST.get("comment", ""))
                messages.success(request, "Reabrimos su caso. El equipo técnico fue notificado en el panel.")
            else:
                raise ValidationError("Acción no válida.")
            return redirect("track_detail", code=claim.code)
        except ValidationError as exc:
            for msg in exc.messages:
                messages.error(request, msg)
    return render(request, "claims/track_detail.html", {
        "claim": claim,
        "updates": claim.updates.filter(visible_to_owner=True),
        "photos": claim.photos.filter(kind="REPORT"),
        "solution_photos": claim.photos.filter(kind="SOLUTION"),
        "rating": getattr(claim, "rating", None),
        "rating_form": rating_form,
        "can_rate": claim.status == "RESOLVED",
        "steps": progress_steps(claim),
        "hint": NEXT_HINT[claim.status],
    })
