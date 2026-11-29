from django.contrib import admin
from django.urls import include, path

from public_api.views_index import api_index

urlpatterns = [
    path("", api_index),  # opening the site or /v1/ in a browser shows a short welcome
    path("v1/", api_index),
    path("v1", api_index),
    path("django-admin/", admin.site.urls),  # Django's built-in admin (backup data tool)
    path("v1/admin/", include("accounts.admin_urls")),  # API for the Aerrand admin page (/admin)
    path("v1/auth/", include("accounts.urls")),
    path("v1/", include("developer.urls")),
    path("v1/", include("public_api.urls")),  # public API: quotes, errands, tracking (API key)
    path("v1/", include("emails.urls")),  # email settings for businesses
]
