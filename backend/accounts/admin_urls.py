from django.urls import path

from .admin_api import AdminLoginView, AdminMeView, VerificationActionView, VerificationChecksView, VerificationListView

urlpatterns = [
    path("login/", AdminLoginView.as_view()),
    path("me/", AdminMeView.as_view()),
    path("verifications/", VerificationListView.as_view()),
    path("verifications/<str:verification_id>/", VerificationChecksView.as_view()),
    path("verifications/<str:verification_id>/<str:action>/", VerificationActionView.as_view()),
]
