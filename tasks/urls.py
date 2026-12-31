from django.urls import path

from . import views

app_name = "tasks"

urlpatterns = [
    path("", views.task_list, name="list"),
    path("create/", views.task_create, name="create"),
    path("<int:pk>/", views.task_detail, name="detail"),
    path("<int:pk>/edit/", views.task_edit, name="edit"),
    path("<int:pk>/status/", views.task_status, name="status"),
    path("<int:pk>/delete/", views.task_delete, name="delete"),
    path("<int:pk>/comments/", views.add_comment, name="add_comment"),
    path("<int:pk>/comments/<int:comment_id>/delete/", views.delete_comment, name="delete_comment"),
    path("<int:pk>/attachments/", views.add_attachment, name="add_attachment"),
    path("<int:pk>/attachments/<int:attachment_id>/download/", views.download_attachment, name="download_attachment"),
    path("<int:pk>/attachments/<int:attachment_id>/delete/", views.delete_attachment, name="delete_attachment"),
]
