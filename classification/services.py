"""Urgency classification engine (rule based, configurable by the admin).

score = points of the category's base level + points of every active keyword found
in the title/description. The total score is mapped to an urgency level.
"""
import re
import unicodedata
from datetime import timedelta

from .constants import DEFAULT_SLA_HOURS, Urgency
from .models import KeywordRule, SlaPolicy

LEVEL_POINTS = {Urgency.LOW: 1, Urgency.MEDIUM: 3, Urgency.HIGH: 5, Urgency.CRITICAL: 8}
# (minimum score, level), checked from the most urgent one.
THRESHOLDS = [(8, Urgency.CRITICAL), (5, Urgency.HIGH), (3, Urgency.MEDIUM)]


def _normalize(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def level_for_score(score):
    for minimum, level in THRESHOLDS:
        if score >= minimum:
            return level
    return Urgency.LOW


def evaluate(category, text=""):
    """Return (urgency, explanation) so every classification can be audited."""
    base_points = LEVEL_POINTS[Urgency(category.base_urgency)]
    score = base_points
    haystack = _normalize(text)
    matched = []
    for rule in KeywordRule.objects.filter(active=True, points__gt=0):
        word = re.escape(_normalize(rule.keyword))
        if re.search(rf"\b{word}(es|s)?\b", haystack):
            score += rule.points
            matched.append(f"'{rule.keyword}' +{rule.points}")
    level = level_for_score(score)
    note = f"Categoría '{category.name}' ({category.get_base_urgency_display()}): {base_points} pts."
    if matched:
        note += " Palabras clave: " + ", ".join(matched) + "."
    note += f" Total {score} pts -> urgencia {Urgency(level).label}."
    return level, note


def classify(category, description=""):
    return evaluate(category, description)[0]


def sla_hours(urgency):
    policy = SlaPolicy.objects.filter(urgency=urgency).first()
    return policy.response_hours if policy else DEFAULT_SLA_HOURS[Urgency(urgency)]


def due_date_for(urgency, start):
    return start + timedelta(hours=sla_hours(urgency))
