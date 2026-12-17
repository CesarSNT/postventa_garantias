import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, Q, Value, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from classification.constants import Urgency

from . import workflow
from .forms import AssignForm, StatusForm
from .models import Claim, Status
from .permissions import admin_required
from .reports import build_metrics

PAGE_SIZE = 20


def _weighted(qs):
    return qs.annotate(weight=Case(
        When(urgency=Urgency.CRITICAL, then=Value(4)), When(urgency=Urgency.HIGH, then=Value(3)),
        When(urgency=Urgency.MEDIUM, then=Value(2)), default=Value(1),
        output_field=IntegerField()))


@login_required
def queue(request):
    qs = Claim.objects.select_related("apartment__tower__project", "category", "assigned_to")
    user = request.user
    if not user.is_postventa_admin:
        qs = qs.filter(Q(assigned_to=user) | Q(assigned_to__isnull=True))

    state = request.GET.get("estado", "abiertos")
    if state == "abiertos":
        qs = qs.exclude(status__in=[Status.CLOSED, Status.REJECTED])
    elif state in Status.values:
        qs = qs.filter(status=state)
    urgency = request.GET.get("urgencia", "")
    if urgency in Urgency.values:
        qs = qs.filter(urgency=urgency)
    if request.GET.get("mios") == "1":
        qs = qs.filter(assigned_to=user)
    if request.GET.get("sin_asignar") == "1":
        qs = qs.filter(assigned_to__isnull=True)

    # Priority queue: most urgent first, then the earliest deadline.
    qs = _weighted(qs).order_by("-weight", "due_at")
    page = Paginator(qs, PAGE_SIZE).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    visible = Claim.objects.exclude(status__in=[Status.CLOSED, Status.REJECTED])
    if not user.is_postventa_admin:
        visible = visible.filter(Q(assigned_to=user) | Q(assigned_to__isnull=True))
    chips = [(label, value, visible.filter(urgency=value).count()) for value, label in Urgency.choices]
    return render(request, "panel/queue.html", {
        "chips": chips, "unassigned_count": visible.filter(assigned_to__isnull=True).count(),
        "page": page, "state": state, "urgency": urgency, "querystring": params.urlencode(),
        "statuses": Status.choices, "urgencies": Urgency.choices,
        "mine": request.GET.get("mios") == "1", "unassigned": request.GET.get("sin_asignar") == "1"})


@login_required
def case_detail(request, code):
    claim = get_object_or_404(
        Claim.objects.select_related("apartment__tower__project", "category", "owner", "assigned_to"),
        code=code)
    user = request.user
    if not user.is_postventa_admin and claim.assigned_to_id not in (None, user.id):
        raise PermissionDenied

    choices = workflow.allowed_statuses(claim, user)
    status_form = StatusForm(statuses=choices)
    assign_form = AssignForm()

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "take":
                workflow.take_claim(claim, user)
                messages.success(request, "Ahora usted es el responsable de este caso.")
            elif action == "assign" and user.is_postventa_admin:
                assign_form = AssignForm(request.POST)
                if not assign_form.is_valid():
                    raise ValidationError("Seleccione a quién asignar el caso.")
                workflow.assign_claim(claim, assign_form.cleaned_data["engineer"], user,
                                      assign_form.cleaned_data["comment"])
                messages.success(request, "Caso asignado.")
            elif action == "status":
                status_form = StatusForm(request.POST, request.FILES, statuses=choices)
                if not choices or not status_form.is_valid():
                    raise ValidationError("Revise los datos del cambio de estado.")
                d = status_form.cleaned_data
                workflow.change_status(claim, d["status"], user, d["comment"],
                                       d["visible_to_owner"], d["photos"])
                messages.success(request, "Estado actualizado.")
            else:
                raise PermissionDenied
            return redirect("case_detail", code=claim.code)
        except ValidationError as exc:
            for msg in exc.messages:
                messages.error(request, msg)

    return render(request, "panel/detail.html", {
        "claim": claim, "updates": claim.updates.select_related("author"),
        "report_photos": claim.photos.filter(kind="REPORT"),
        "solution_photos": claim.photos.filter(kind="SOLUTION"),
        "status_form": status_form, "assign_form": assign_form, "can_choose_status": bool(choices),
        "can_take": claim.assigned_to_id is None and claim.is_open and claim.status != Status.RESOLVED,
        "is_admin": user.is_postventa_admin,
        "rating": getattr(claim, "rating", None)})


@admin_required
def dashboard(request):
    return render(request, "panel/dashboard.html", {"m": build_metrics()})


@admin_required
def export_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="solicitudes_postventa.csv"'
    response.write("\ufeff")  # BOM so Excel reads the accents correctly
    writer = csv.writer(response)
    writer.writerow(["Código", "Proyecto", "Torre", "Apartamento", "Categoría", "Urgencia", "Estado",
                     "Responsable", "Radicado", "Fecha límite", "Primera respuesta", "Reparado",
                     "Cerrado", "Dentro de garantía", "Calificación"])
    fmt = lambda d: d.strftime("%Y-%m-%d %H:%M") if d else ""
    qs = Claim.objects.select_related("apartment__tower__project", "category", "assigned_to") \
        .order_by("created_at")
    for c in qs:
        rating = getattr(c, "rating", None)
        writer.writerow([c.code, c.apartment.tower.project.name, c.apartment.tower.name,
                         c.apartment.number, c.category.name, c.get_urgency_display(),
                         c.get_status_display(), c.assigned_to or "", fmt(c.created_at), fmt(c.due_at),
                         fmt(c.first_response_at), fmt(c.resolved_at), fmt(c.closed_at),
                         "Sí" if c.in_warranty else "No", rating.score if rating else ""])
    return response
