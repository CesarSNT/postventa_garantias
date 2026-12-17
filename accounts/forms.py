from django import forms
from django.contrib.auth import password_validation

from claims.forms import clean_document
from properties.models import Apartment, Tower

from .models import User


class OwnerRegisterForm(forms.Form):
    """An owner proves who they are with tower + apartment + document, then chooses a password."""

    tower = forms.ModelChoiceField(
        Tower.objects.select_related("project").filter(project__active=True),
        label="Proyecto y torre", empty_label="Seleccione su torre")
    apartment_number = forms.CharField(label="Número de apartamento", max_length=10)
    document_number = forms.CharField(
        label="Documento del propietario", max_length=20,
        help_text="Será su usuario para iniciar sesión.")
    email = forms.EmailField(label="Correo (opcional)", required=False)
    password1 = forms.CharField(label="Contraseña", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Repita la contraseña", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean_document_number(self):
        return clean_document(self.cleaned_data["document_number"])

    def clean(self):
        data = super().clean()
        tower, number, document = (data.get("tower"), data.get("apartment_number"),
                                   data.get("document_number"))
        if tower and number and document:
            apartment = Apartment.objects.filter(
                tower=tower, number__iexact=number.strip()).select_related("owner").first()
            owner = apartment.owner if apartment else None
            if not owner or owner.document_number != document:
                raise forms.ValidationError(
                    "No encontramos un propietario con ese documento para ese apartamento. "
                    "Revise los datos o comuníquese con la constructora.")
            if owner.user_id or User.objects.filter(username__iexact=document).exists():
                raise forms.ValidationError(
                    "Ya existe una cuenta para este documento. Inicie sesión con su documento y contraseña.")
            data["owner"] = owner

        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "Las contraseñas no coinciden.")
            else:
                try:
                    password_validation.validate_password(p1, User(username=document or ""))
                except forms.ValidationError as exc:
                    self.add_error("password1", exc)
        return data

    def save(self):
        owner = self.cleaned_data["owner"]
        user = User.objects.create_user(
            username=owner.document_number,
            password=self.cleaned_data["password1"],
            email=self.cleaned_data.get("email") or owner.email,
            first_name=owner.full_name[:150],
            role=User.Role.OWNER)
        owner.user = user
        owner.save(update_fields=["user"])
        return user