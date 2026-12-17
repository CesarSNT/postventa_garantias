from datetime import date, timedelta

from django.core.management.base import BaseCommand

from accounts.models import User
from classification.constants import DEFAULT_SLA_HOURS, Urgency
from classification.models import KeywordRule, SlaPolicy
from claims.models import Category
from properties.models import Apartment, Owner, Project, Tower

CATEGORIES = [
    ("Instalaciones de gas", Urgency.CRITICAL, 12),
    ("Estructura (grietas, fisuras)", Urgency.CRITICAL, 120),
    ("Instalaciones eléctricas", Urgency.HIGH, 12),
    ("Instalaciones hidráulicas y filtraciones", Urgency.HIGH, 12),
    ("Carpintería (puertas, ventanas)", Urgency.MEDIUM, 12),
    ("Humedad y moho", Urgency.MEDIUM, 12),
    ("Acabados (pintura, enchape, pisos)", Urgency.LOW, 12),
]
KEYWORDS = {"gas": 5, "chispa": 5, "cortocircuito": 5, "inundación": 4, "grieta": 3,
            "filtración": 3, "gotea": 2, "humedad": 1, "pintura": 0}


class Command(BaseCommand):
    help = "Loads demo data (development only)."

    def handle(self, *args, **opts):
        for name, urgency, months in CATEGORIES:
            Category.objects.get_or_create(name=name, defaults={
                "base_urgency": urgency, "warranty_months": months})
        for urgency, hours in DEFAULT_SLA_HOURS.items():
            SlaPolicy.objects.get_or_create(urgency=urgency, defaults={"response_hours": hours})
        for word, pts in KEYWORDS.items():
            KeywordRule.objects.get_or_create(keyword=word, defaults={"points": pts})

        project, _ = Project.objects.get_or_create(name="Conjunto Mirador del Norte", defaults={"city": "Bogotá"})
        tower, _ = Tower.objects.get_or_create(project=project, name="Torre 1")
        delivered = date.today() - timedelta(days=120)
        demo = [("101", "Laura Gómez", "1012345678"), ("102", "Carlos Pérez", "80123456"),
                ("201", "Marta Rojas", "52987654")]
        for number, name, doc in demo:
            owner, _ = Owner.objects.get_or_create(document_number=doc, defaults={"full_name": name})
            Apartment.objects.get_or_create(tower=tower, number=number,
                                            defaults={"owner": owner, "delivery_date": delivered})

        for username, role, is_super in (("admin", User.Role.ADMIN, True),
                                         ("ingeniero1", User.Role.ENGINEER, False)):
            if not User.objects.filter(username=username).exists():
                user = User.objects.create_user(username, password="Cambiar123*", role=role,
                                                is_staff=True, is_superuser=is_super)
                user.first_name = username.capitalize()
                user.save()
        seed_claims(self.stdout)
        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Staff users: admin / ingeniero1 (password: Cambiar123*). "
            "Owner test: Torre 1, apto 101, documento 1012345678."))


def seed_claims(stdout):
    """Sample claims in every state so the panel and dashboard look alive (development only)."""
    from django.utils import timezone

    from claims import workflow
    from claims.models import Claim, Status

    if Claim.objects.exists():
        return
    admin = User.objects.get(username="admin")
    eng = User.objects.get(username="ingeniero1")
    apts = list(Apartment.objects.order_by("number"))
    cat = {c.name: c for c in Category.objects.all()}
    now = timezone.now()
    samples = [  # (apt index, category, title, text, hours ago)
        (0, "Instalaciones de gas", "Olor a gas en la cocina", "Se siente olor a gas junto a la estufa desde anoche.", 2),
        (1, "Instalaciones hidráulicas y filtraciones", "Filtración en el techo del baño", "Cae agua del techo cuando usan el baño del piso de arriba, hay una filtración grande.", 30),
        (2, "Carpintería (puertas, ventanas)", "La puerta del balcón no cierra", "La puerta ventana del balcón roza y no cierra bien.", 50),
        (0, "Acabados (pintura, enchape, pisos)", "Pintura descascarada en la sala", "La pintura de la pared de la sala se está cayendo.", 90),
        (1, "Instalaciones hidráulicas y filtraciones", "Gotea el lavamanos", "Gotea la llave del lavamanos aunque esté cerrada.", 120),
        (2, "Humedad y moho", "Moho en la habitación principal", "Aparece humedad y moho en la esquina de la habitación.", 200),
        (0, "Instalaciones eléctricas", "Salta el breaker", "Salta el breaker cuando enciendo la plancha, a veces con chispa en el tomacorriente.", 10),
    ]
    made = []
    for idx, cat_name, title, text, hours in samples:
        a = apts[idx % len(apts)]
        made.append(Claim.objects.create(
            apartment=a, owner=a.owner, category=cat[cat_name], title=title, description=text,
            created_at=now - timedelta(hours=hours)))
    workflow.assign_claim(made[1], eng, admin)
    workflow.change_status(made[1], Status.IN_PROGRESS, eng, "Visita programada para mañana.")
    workflow.assign_claim(made[2], eng, admin)
    workflow.assign_claim(made[3], eng, eng, "Tomado por el técnico.")
    workflow.change_status(made[3], Status.IN_PROGRESS, eng, "Se repinta mañana.")
    workflow.change_status(made[3], Status.RESOLVED, eng, "Pared resanada y pintada.")
    workflow.assign_claim(made[4], eng, admin)
    workflow.change_status(made[4], Status.RESOLVED, eng, "Cambio de empaque.")
    workflow.rate_claim(made[4], 5, "Rápido y limpio.")
    stdout.write("Sample claims created.")
