from django.urls import path

from .views import ConfirmPasswordView, LoginView, MeView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view()),
    path("login/", LoginView.as_view()),
    path("me/", MeView.as_view()),
    path("confirm-password/", ConfirmPasswordView.as_view()),
]
