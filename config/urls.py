from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts import views as account_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("acceso/", account_views.RoleLoginView.as_view(), name="login"),
    path("registro/", account_views.owner_register, name="register"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("claims.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)