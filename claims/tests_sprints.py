"""Tests for Sprints 2-4: classification engine, staff workflow, permissions, reports."""
import tempfile
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from classification.constants import Urgency
from classification.models import KeywordRule
from classification.services import evaluate, level_for_score

from . import workflow
from .models import Category, Claim, Rating, Status
from .reports import build_metrics
from .tests import BaseData, fake_image


class StaffData(BaseData):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin = User.objects.create_user("admin1", password="x", role=User.Role.ADMIN)
        cls.eng1 = User.objects.create_user("eng1", password="x", role=User.Role.ENGINEER)
        cls.eng2 = User.objects.create_user("eng2", password="x", role=User.Role.ENGINEER)
        cls.medium = Category.objects.create(name="Carpintería", base_urgency=Urgency.MEDIUM)
        KeywordRule.objects.create(keyword="gas", points=5)
        KeywordRule.objects.create(keyword="filtración", points=3)

    def make(self, category=None, text="descripcion larga de prueba", title="Caso"):
        return Claim.objects.create(apartment=self.apartment, owner=self.owner,
                                    category=category or self.paint, title=title, description=text)


class ClassificationTests(StaffData):
    def test_thresholds(self):
        self.assertEqual(level_for_score(1), Urgency.LOW)
        self.assertEqual(level_for_score(3), Urgency.MEDIUM)
        self.assertEqual(level_for_score(5), Urgency.HIGH)
        self.assertEqual(level_for_score(8), Urgency.CRITICAL)

    def test_keyword_raises_urgency_and_is_explained(self):
        c = self.make(self.medium, "Huele a GAS en el corredor")
        self.assertEqual(c.urgency, Urgency.CRITICAL)  # 3 + 5 = 8
        self.assertIn("'gas' +5", c.classification_note)

    def test_accents_and_plurals_match(self):
        level, _ = evaluate(self.paint, "Hay filtraciones en el techo")  # 1 + 3 = 4
        self.assertEqual(level, Urgency.MEDIUM)

    def test_word_boundary_avoids_false_positive(self):
        level, _ = evaluate(self.paint, "Los gastos de la pintura")
        self.assertEqual(level, Urgency.LOW)

    def test_inactive_rule_is_ignored(self):
        KeywordRule.objects.filter(keyword="gas").update(active=False)
        self.assertEqual(self.make(self.medium, "olor a gas").urgency, Urgency.MEDIUM)


class QueueTests(StaffData):
    def test_queue_orders_by_urgency_then_deadline(self):
        low = self.make(self.paint, title="Pintura")
        crit = self.make(self.gas, title="Gas")
        med = self.make(self.medium, title="Puerta")
        self.client.force_login(self.admin)
        codes = [c.code for c in self.client.get(reverse("panel")).context["page"]]
        self.assertEqual(codes, [crit.code, med.code, low.code])

    def test_engineer_sees_unassigned_and_own_only(self):
        mine, other, free = self.make(title="a"), self.make(title="b"), self.make(title="c")
        workflow.assign_claim(mine, self.eng1, self.admin)
        workflow.assign_claim(other, self.eng2, self.admin)
        self.client.force_login(self.eng1)
        codes = {c.code for c in self.client.get(reverse("panel")).context["page"]}
        self.assertEqual(codes, {mine.code, free.code})

    def test_anonymous_is_redirected_to_login(self):
        for name in ("panel", "dashboard", "export_csv"):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 302)
            self.assertIn("/acceso/", resp["Location"])

    def test_engineer_cannot_open_other_engineers_case(self):
        c = self.make()
        workflow.assign_claim(c, self.eng2, self.admin)
        self.client.force_login(self.eng1)
        self.assertEqual(self.client.get(reverse("case_detail", args=[c.code])).status_code, 403)

    def test_engineer_cannot_see_dashboard_or_export(self):
        self.client.force_login(self.eng1)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("export_csv")).status_code, 403)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class WorkflowTests(StaffData):
    def test_full_lifecycle_with_history_and_timestamps(self):
        c = self.make(self.gas)
        self.client.force_login(self.eng1)
        self.client.post(reverse("case_detail", args=[c.code]), {"action": "take"})
        c.refresh_from_db()
        self.assertEqual((c.status, c.assigned_to), (Status.ASSIGNED, self.eng1))
        self.assertIsNotNone(c.first_response_at)

        self.client.post(reverse("case_detail", args=[c.code]),
                         {"action": "status", "status": Status.IN_PROGRESS, "comment": "Voy en camino",
                          "visible_to_owner": "on"})
        self.client.post(reverse("case_detail", args=[c.code]),
                         {"action": "status", "status": Status.RESOLVED, "comment": "Válvula cambiada",
                          "visible_to_owner": "on", "photos": [fake_image()]})
        c.refresh_from_db()
        self.assertEqual(c.status, Status.RESOLVED)
        self.assertIsNotNone(c.resolved_at)
        self.assertEqual(c.photos.filter(kind="SOLUTION").count(), 1)

        resp = self.client.post(reverse("track_detail", args=[c.code]), {"action": "rate", "score": 5})
        self.assertEqual(resp.status_code, 302)
        c.refresh_from_db()
        self.assertEqual(c.status, Status.CLOSED)
        self.assertEqual(Rating.objects.get(claim=c).score, 5)
        self.assertEqual(c.updates.count(), 5)  # received, assigned, in progress, resolved, closed

    def test_resolved_requires_comment(self):
        c = self.make()
        workflow.assign_claim(c, self.eng1, self.admin)
        with self.assertRaises(ValidationError):
            workflow.change_status(c, Status.RESOLVED, self.eng1, comment="  ")

    def test_invalid_transition_is_blocked(self):
        c = self.make()
        with self.assertRaises(ValidationError):
            workflow.change_status(c, Status.CLOSED, self.admin, "x")

    def test_engineer_cannot_assign_via_post(self):
        c = self.make()
        self.client.force_login(self.eng1)
        resp = self.client.post(reverse("case_detail", args=[c.code]),
                                {"action": "assign", "engineer": self.eng2.pk})
        self.assertEqual(resp.status_code, 403)
        c.refresh_from_db()
        self.assertIsNone(c.assigned_to)

    def test_admin_assigns_and_reassigns(self):
        c = self.make()
        self.client.force_login(self.admin)
        self.client.post(reverse("case_detail", args=[c.code]), {"action": "assign", "engineer": self.eng1.pk})
        self.client.post(reverse("case_detail", args=[c.code]), {"action": "assign", "engineer": self.eng2.pk})
        c.refresh_from_db()
        self.assertEqual(c.assigned_to, self.eng2)
        self.assertIn("reasignado", c.updates.last().comment)

    def test_admin_can_reject_with_reason(self):
        c = self.make()
        self.client.force_login(self.admin)
        self.client.post(reverse("case_detail", args=[c.code]),
                         {"action": "status", "status": Status.REJECTED, "comment": "Garantía vencida",
                          "visible_to_owner": "on"})
        c.refresh_from_db()
        self.assertEqual(c.status, Status.REJECTED)
        self.assertIsNotNone(c.closed_at)

    def test_owner_can_reopen_resolved_case(self):
        c = self.make()
        workflow.assign_claim(c, self.eng1, self.admin)
        workflow.change_status(c, Status.RESOLVED, self.eng1, "Listo")
        self.client.post(reverse("track_detail", args=[c.code]), {"action": "reopen", "comment": "Sigue goteando"})
        c.refresh_from_db()
        self.assertEqual(c.status, Status.IN_PROGRESS)
        self.assertIsNone(c.resolved_at)

    def test_owner_cannot_rate_unresolved_case(self):
        c = self.make()
        self.client.post(reverse("track_detail", args=[c.code]), {"action": "rate", "score": 5})
        self.assertFalse(Rating.objects.exists())

    def test_overdue_flag_clears_after_first_response(self):
        c = self.make(self.gas)
        Claim.objects.filter(pk=c.pk).update(due_at=timezone.now() - timedelta(hours=1))
        c.refresh_from_db()
        self.assertTrue(c.is_overdue)
        workflow.assign_claim(c, self.eng1, self.admin)
        self.assertFalse(c.is_overdue)


class ReportTests(StaffData):
    def test_metrics(self):
        a, b = self.make(self.gas), self.make(self.paint)
        self.make(self.gas, "otra falla")
        workflow.assign_claim(a, self.eng1, self.admin)
        workflow.change_status(a, Status.RESOLVED, self.eng1, "ok")
        workflow.rate_claim(a, 4)
        m = build_metrics()
        self.assertEqual(m["total"], 3)
        self.assertEqual(m["open"], 2)
        self.assertEqual(m["on_time_pct"], 100)
        self.assertEqual(m["avg_rating"], 4.0)
        self.assertEqual(m["traceability_pct"], 100)
        self.assertEqual(m["recurring"][0]["total"], 2)  # two gas claims in the same project

    def test_dashboard_and_csv_for_admin(self):
        self.make(self.gas)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("dashboard")), "Indicadores")
        resp = self.client.get(reverse("export_csv"))
        self.assertEqual(resp["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("GAR-", resp.content.decode("utf-8-sig"))
