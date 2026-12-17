import tempfile
from datetime import date, timedelta
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from classification.constants import Urgency
from properties.models import Apartment, Owner, Project, Tower

from .models import Category, Claim, ClaimUpdate, Status


def fake_image(name="foto.jpg"):
    buf = BytesIO()
    Image.new("RGB", (20, 20), "gray").save(buf, "JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


class BaseData(TestCase):
    @classmethod
    def setUpTestData(cls):
        project = Project.objects.create(name="Proyecto Test")
        cls.tower = Tower.objects.create(project=project, name="T1")
        cls.owner = Owner.objects.create(full_name="Ana Ruiz", document_number="123456")
        cls.apartment = Apartment.objects.create(
            tower=cls.tower, number="301", owner=cls.owner,
            delivery_date=date.today() - timedelta(days=60))
        cls.gas = Category.objects.create(name="Gas", base_urgency=Urgency.CRITICAL, warranty_months=12)
        cls.paint = Category.objects.create(name="Pintura", base_urgency=Urgency.LOW, warranty_months=12)

    def payload(self, **extra):
        data = {"tower": self.tower.pk, "apartment_number": "301", "document_number": "123456",
                "category": self.gas.pk, "title": "Olor a gas en la cocina",
                "description": "Se siente olor a gas cerca de la estufa desde ayer."}
        data.update(extra)
        return data


class ClaimModelTests(BaseData):
    def make(self, category):
        return Claim.objects.create(apartment=self.apartment, owner=self.owner, category=category,
                                    title="x", description="descripcion larga de prueba")

    def test_code_is_unique_and_readable(self):
        a, b = self.make(self.gas), self.make(self.paint)
        self.assertRegex(a.code, r"^GAR-\d{4}-\d{5}-[A-Z2-9]{4}$")
        self.assertNotEqual(a.code, b.code)

    def test_urgency_and_deadline_follow_category(self):
        critical, low = self.make(self.gas), self.make(self.paint)
        self.assertEqual(critical.urgency, Urgency.CRITICAL)
        self.assertEqual(low.urgency, Urgency.LOW)
        self.assertLess(critical.due_at, low.due_at)

    def test_warranty_expired_is_flagged(self):
        self.apartment.delivery_date = date.today() - timedelta(days=800)
        self.apartment.save()
        self.assertFalse(self.make(self.gas).in_warranty)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class OwnerPortalTests(BaseData):
    def test_report_creates_claim_history_and_photos(self):
        resp = self.client.post(reverse("report"), self.payload(photos=[fake_image("a.jpg"), fake_image("b.jpg")]))
        claim = Claim.objects.get()
        self.assertRedirects(resp, reverse("report_done", args=[claim.code]))
        self.assertEqual(claim.photos.count(), 2)
        self.assertEqual(claim.updates.get().status, Status.RECEIVED)

    def test_wrong_document_is_rejected(self):
        resp = self.client.post(reverse("report"), self.payload(document_number="999"))
        self.assertEqual(Claim.objects.count(), 0)
        self.assertContains(resp, "No encontramos un propietario")

    def test_too_many_photos_rejected(self):
        photos = [fake_image(f"{i}.jpg") for i in range(6)]
        resp = self.client.post(reverse("report"), self.payload(photos=photos))
        self.assertEqual(Claim.objects.count(), 0)
        self.assertContains(resp, "máximo 5 fotos")

    def test_non_image_is_rejected(self):
        bad = SimpleUploadedFile("virus.jpg", b"not an image", content_type="image/jpeg")
        self.client.post(reverse("report"), self.payload(photos=[bad]))
        self.assertEqual(Claim.objects.count(), 0)

    def test_track_by_code_is_case_insensitive(self):
        self.client.post(reverse("report"), self.payload())
        claim = Claim.objects.get()
        resp = self.client.post(reverse("track"), {"code": f"  {claim.code.lower()} "})
        self.assertRedirects(resp, reverse("track_detail", args=[claim.code]))
        self.assertContains(self.client.get(reverse("track_detail", args=[claim.code])), claim.title)

    def test_unknown_code_shows_error(self):
        resp = self.client.post(reverse("track"), {"code": "GAR-2026-99999"})
        self.assertContains(resp, "No encontramos una solicitud")

    def test_internal_notes_hidden_from_owner(self):
        self.client.post(reverse("report"), self.payload())
        claim = Claim.objects.get()
        ClaimUpdate.objects.create(claim=claim, status=Status.ASSIGNED, comment="NOTA INTERNA SECRETA",
                                   visible_to_owner=False)
        resp = self.client.get(reverse("track_detail", args=[claim.code]))
        self.assertNotContains(resp, "NOTA INTERNA SECRETA")
