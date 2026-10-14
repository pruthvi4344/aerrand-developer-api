from django.urls import include, path

urlpatterns = [
    path("v1/auth/", include("accounts.urls")),
    # v1 API routes go here, e.g. path("v1/", include("developer.urls")),
]