from django import forms
from django.conf import settings

from properties.models import Apartment, Owner, Tower

from .models import Category


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_clean(d, initial) for d in data]
        return [single_clean(data, initial)] if data else []


def validate_photos(files):
    """Shared by the owner report and the technician's solution evidence."""
    if len(files) > settings.MAX_PHOTOS_PER_CLAIM:
        raise forms.ValidationError(f"Puede adjuntar máximo {settings.MAX_PHOTOS_PER_CLAIM} fotos.")
    image_field = forms.ImageField()
    limit = settings.MAX_PHOTO_SIZE_MB * 1024 * 1024
    for f in files:
        if f.size > limit:
            raise forms.ValidationError(
                f"'{f.name}' supera {settings.MAX_PHOTO_SIZE_MB} MB. Reduzca su tamaño e intente de nuevo.")
        image_field.clean(f)
    return files

def clean_document(value):
    """Keep only letters and digits so '1.012.345-678' and '1012345678' match."""
    return "".join(ch for ch in value if ch.isalnum())

class ClaimReportForm(forms.Form):
    tower = forms.ModelChoiceField(
        Tower.objects.select_related("project").filter(project__active=True),
        label="Proyecto y torre", empty_label="Seleccione su torre")
    apartment_number = forms.CharField(label="Número de apartamento", max_length=10)
    document_number = forms.CharField(
        label="Documento del propietario", max_length=20,
        help_text="El mismo documento con el que se registró la compra.")
    phone = forms.CharField(label="Teléfono de contacto", max_length=20, required=False)
    email = forms.EmailField(label="Correo (opcional)", required=False)
    category = forms.ModelChoiceField(Category.objects.all(), label="¿Qué tipo de daño es?",
                                      empty_label=None, widget=forms.RadioSelect)
    title = forms.CharField(label="Resumen del daño", max_length=120,
                            widget=forms.TextInput(attrs={"placeholder": "Ej.: Gotea el techo del baño"}))
    description = forms.CharField(
        label="Describa lo que sucede", min_length=15,
        widget=forms.Textarea(attrs={"rows": 5, "placeholder":
                                     "Dónde está, desde cuándo ocurre y si empeora."}))
    photos = MultipleFileField(label="Fotos del daño", required=False,
                               help_text="Hasta 5 imágenes de máximo 5 MB cada una.")

    def clean_document_number(self):
        return clean_document(self.cleaned_data["document_number"])

    def clean_photos(self):
        return validate_photos(self.cleaned_data.get("photos") or [])

    def clean(self):
        data = super().clean()
        tower, number, document = (data.get("tower"), data.get("apartment_number"),
                                   data.get("document_number"))
        if tower and number and document:
            apartment = Apartment.objects.filter(tower=tower, number__iexact=number.strip()).select_related(
                "owner").first()
            if not apartment or not apartment.owner or apartment.owner.document_number != document:
                raise forms.ValidationError(
                    "No encontramos un propietario con ese documento para ese apartamento. "
                    "Revise los datos o comuníquese con la constructora.")
            data["apartment"] = apartment
            data["owner"] = apartment.owner
        return data


class TrackingForm(forms.Form):
    code = forms.CharField(label="Código de radicación", max_length=20,
                           widget=forms.TextInput(attrs={"placeholder": "GAR-2026-00001-AB3K",
                                                         "autocomplete": "off"}))

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()


class StatusForm(forms.Form):
    status = forms.ChoiceField(label="Nuevo estado")
    comment = forms.CharField(label="Comentario", required=False,
                              widget=forms.Textarea(attrs={"rows": 3}))
    visible_to_owner = forms.BooleanField(label="Mostrar este comentario al propietario",
                                          required=False, initial=True)
    photos = MultipleFileField(label="Fotos de evidencia", required=False,
                               help_text="Opcional. Útil al marcar el caso como reparado.")

    def __init__(self, *args, statuses=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = statuses

    def clean_photos(self):
        return validate_photos(self.cleaned_data.get("photos") or [])


class AssignForm(forms.Form):
    engineer = forms.ModelChoiceField(queryset=None, label="Asignar a")
    comment = forms.CharField(label="Nota (opcional)", required=False,
                              widget=forms.TextInput())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from accounts.models import User
        self.fields["engineer"].queryset = User.objects.filter(is_active=True).exclude(
            role=User.Role.OWNER).order_by("first_name", "username")


class RatingForm(forms.Form):
    score = forms.TypedChoiceField(label="¿Cómo califica la solución?", coerce=int,
                                   choices=[(i, str(i)) for i in range(5, 0, -1)],
                                   widget=forms.RadioSelect)
    comment = forms.CharField(label="Comentario (opcional)", required=False,
                              widget=forms.Textarea(attrs={"rows": 3}))
