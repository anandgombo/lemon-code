"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("teams/", include("teams.urls")),
    path("projects/", include("projects.urls")),
    path("tasks/", include("tasks.urls")),
    path("snippets/", include("snippets.urls")),
    path("integrations/", include("integrations.urls")),
    path("assistant/", include("assistant.urls")),
    path("reports/", include("reports.urls")),
    path("api/", include("api.urls")),
    path("", include("core.urls")),
]

if settings.DEBUG:
    # Only profile avatars live under MEDIA_ROOT; task attachments use private storage.
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = "Lemon Code Administration"
admin.site.site_title = "Lemon Code Admin"
admin.site.index_title = "Platform management"
