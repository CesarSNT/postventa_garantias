from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from .forms import OwnerRegisterForm


class RoleLoginView(LoginView):
    """One login for everybody. After signing in, each role lands on its own page."""

    template_name = "registration/login.html"
    redirect_authenticated_user = True

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["username"].label = "Documento o usuario"
        return form

    def get_default_redirect_url(self):
        return reverse_lazy("my_claims") if self.request.user.is_owner else reverse_lazy("panel")


def owner_register(request):
    if request.user.is_authenticated:
        return redirect("my_claims" if request.user.is_owner else "panel")
    form = OwnerRegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
        login(request, user)
        messages.success(request, "Su cuenta fue creada. Ya puede ver y gestionar sus casos.")
        return redirect("my_claims")
    return render(request, "registration/register.html", {"form": form})