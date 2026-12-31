from django.urls import path

from . import views

app_name = "snippets"

urlpatterns = [
    path("", views.snippet_list, name="list"),
    path("create/", views.snippet_create, name="create"),
    path("<int:pk>/", views.snippet_detail, name="detail"),
    path("<int:pk>/edit/", views.snippet_edit, name="edit"),
    path("<int:pk>/delete/", views.snippet_delete, name="delete"),
]
