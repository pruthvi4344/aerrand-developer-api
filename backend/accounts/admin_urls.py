from django.urls import path

from public_api import views_admin

from .admin_api import AdminLoginView, AdminMeView, VerificationActionView, VerificationChecksView, VerificationListView

urlpatterns = [
    path("login/", AdminLoginView.as_view()),
    path("me/", AdminMeView.as_view()),
    path("verifications/", VerificationListView.as_view()),
    path("verifications/<str:verification_id>/", VerificationChecksView.as_view()),
    path("verifications/<str:verification_id>/<str:action>/", VerificationActionView.as_view()),
    # Payments (deliveries paid by invoice)
    path("payments/", views_admin.UnpaidInvoicesView.as_view()),
    path("payments/<str:errand_id>/mark-paid/", views_admin.MarkPaidView.as_view()),
    # Businesses and the admin overview
    path("businesses/", views_admin.BusinessListView.as_view()),
    path("businesses/<str:user_id>/<str:action>/", views_admin.BusinessSuspendView.as_view()),
    path("overview/", views_admin.AdminOverviewView.as_view()),
]
