"""Public API routes. Mounted at /v1/. The trailing slash is optional, so /v1/quotes and /v1/quotes/ both work."""

from django.urls import re_path

from . import views_dashboard, views_errands, views_quotes, views_tracking

ID = r"(?P<errand_id>[^/]+)"

urlpatterns = [
    # Dashboard (login token)
    re_path(r"^aerrands/?$", views_dashboard.AerrandListView.as_view()),
    # Public API (API key)
    re_path(r"^service-areas/?$", views_quotes.ServiceAreasView.as_view()),
    re_path(r"^quotes/?$", views_quotes.QuotesView.as_view()),
    re_path(r"^checklists/generate/?$", views_errands.GenerateChecklistView.as_view()),
    re_path(r"^errands/?$", views_errands.CreateErrandView.as_view()),
    re_path(rf"^errands/{ID}/?$", views_tracking.ErrandDetailView.as_view()),
    re_path(rf"^errands/{ID}/tracking/?$", views_tracking.TrackingView.as_view()),
    re_path(rf"^errands/{ID}/public/?$", views_tracking.PublicTrackingView.as_view()),
    re_path(rf"^errands/{ID}/dropoff/?$", views_errands.UpdateDropoffView.as_view()),
    re_path(rf"^errands/{ID}/pickup/?$", views_errands.UpdatePickupView.as_view()),
    re_path(rf"^errands/{ID}/cancel/?$", views_errands.CancelErrandView.as_view()),
    re_path(rf"^errands/{ID}/checklist/?$", views_errands.AttachChecklistView.as_view()),
    re_path(rf"^errands/{ID}/tags/?$", views_errands.AttachTagsView.as_view()),
]
