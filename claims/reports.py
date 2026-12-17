"""Indicators for the admin dashboard (Sprint 4). Computed in Python for DB portability."""
from django.db.models import Avg, Count

from classification.constants import Urgency

from .models import Claim, Rating, Status


def _hours(delta):
    return round(delta.total_seconds() / 3600, 1)


def _avg(values):
    values = list(values)
    return round(sum(values) / len(values), 1) if values else None


def build_metrics():
    claims = list(Claim.objects.select_related("apartment__tower__project", "category"))
    total = len(claims)
    open_claims = [c for c in claims if c.is_open]

    responded = [c for c in claims if c.first_response_at]
    on_time = [c for c in responded if c.first_response_at <= c.due_at]
    resolved = [c for c in claims if c.resolved_at]

    by_status = [(label, sum(1 for c in claims if c.status == value))
                 for value, label in Status.choices]
    by_urgency = [(label, sum(1 for c in open_claims if c.urgency == value))
                  for value, label in Urgency.choices]
    peak = max([n for _, n in by_status + by_urgency] + [1])

    recurring = (Claim.objects.order_by()
                 .values("apartment__tower__project__name", "category__name")
                 .annotate(total=Count("id")).filter(total__gte=2).order_by("-total")[:10])
    by_project = (Claim.objects.order_by().values("apartment__tower__project__name")
                  .annotate(total=Count("id")).order_by("-total"))
    rating = Rating.objects.aggregate(avg=Avg("score"), n=Count("id"))

    return {
        "total": total,
        "open": len(open_claims),
        "overdue": sum(1 for c in claims if c.is_overdue),
        "avg_first_response_h": _avg(_hours(c.first_response_at - c.created_at) for c in responded),
        "on_time_pct": round(100 * len(on_time) / len(responded)) if responded else None,
        "avg_resolution_h": _avg(_hours(c.resolved_at - c.created_at) for c in resolved),
        "avg_rating": round(rating["avg"], 1) if rating["avg"] else None,
        "rating_count": rating["n"],
        "traceability_pct": round(100 * sum(1 for c in claims if c.updates.exists()) / total) if total else None,
        "by_status": [(l, n, round(100 * n / peak)) for l, n in by_status],
        "by_urgency": [(l, n, round(100 * n / peak)) for l, n in by_urgency],
        "recurring": recurring,
        "by_project": by_project,
    }
