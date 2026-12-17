"""Tests for the friendlier interface: what the user sees must be correct, not only pretty."""
from django.urls import reverse

from . import workflow
from .models import Claim, Status
from .tests_sprints import StaffData


class UiTests(StaffData):
    def test_home_shows_configured_response_times(self):
        resp = self.client.get(reverse("home"))
        self.assertContains(resp, "primera respuesta en")
        self.assertContains(resp, "4 horas")      # Crítica
        self.assertContains(resp, "10 días")      # Baja
        self.assertContains(resp, "123")          # emergency line

    def test_report_form_renders_categories_as_cards_and_photo_picker(self):
        resp = self.client.get(reverse("report"))
        self.assertContains(resp, 'class="card-option"', count=Claim._meta.get_field("category").related_model.objects.count())
        self.assertContains(resp, "data-dropzone")
        self.assertContains(resp, "js/app.js")

    def test_error_summary_links_to_the_failing_field(self):
        resp = self.client.post(reverse("report"), {"apartment_number": "301"})
        self.assertContains(resp, "Revise estos datos para continuar")
        self.assertContains(resp, 'id="form-errors"')

    def test_progress_steps_follow_status(self):
        claim = self.make(self.gas)
        resp = self.client.get(reverse("track_detail", args=[claim.code]))
        states = [s["state"] for s in resp.context["steps"]]
        self.assertEqual(states, ["current", "todo", "todo", "todo", "todo"])
        workflow.assign_claim(claim, self.eng1, self.admin)
        workflow.change_status(claim, Status.IN_PROGRESS, self.eng1, "ok")
        resp = self.client.get(reverse("track_detail", args=[claim.code]))
        self.assertEqual([s["state"] for s in resp.context["steps"]],
                         ["done", "done", "current", "todo", "todo"])
        self.assertContains(resp, "El técnico está trabajando")

    def test_rejected_case_has_no_stepper_but_explains(self):
        claim = self.make(self.gas)
        workflow.change_status(claim, Status.REJECTED, self.admin, "Garantía vencida")
        resp = self.client.get(reverse("track_detail", args=[claim.code]))
        self.assertEqual(resp.context["steps"], [])
        self.assertContains(resp, "no aplica para garantía")

    def test_queue_chips_count_open_cases_per_urgency(self):
        self.make(self.gas)
        self.make(self.gas)
        self.make(self.paint)
        self.client.force_login(self.admin)
        chips = {value: count for _, value, count in self.client.get(reverse("panel")).context["chips"]}
        self.assertEqual(chips["CRITICAL"], 2)
        self.assertEqual(chips["LOW"], 1)
        self.assertEqual(self.client.get(reverse("panel")).context["unassigned_count"], 3)
