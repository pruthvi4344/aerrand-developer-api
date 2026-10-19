from django.urls import include, path

urlpatterns = [
    path("v1/auth/", include("accounts.urls")),
    path("v1/", include("developer.urls")),
]
