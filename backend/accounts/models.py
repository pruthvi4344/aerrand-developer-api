from django.conf import settings
from django.db import models


class AerrandUser(models.Model):
    """Aerrand details for each registered user. Stored in the `aerrand_users` collection.

    Login and password stay in Django's `auth_user`; this holds everything else.
    """

    APPROVAL_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="aerrand_user")
    full_name = models.CharField(max_length=150)
    email = models.EmailField(max_length=150)
    business_name = models.CharField(max_length=150, blank=True)
    # Every registered user has access straight away. The field stays so an approval
    # step can be added back later without changing the database.
    approval_status = models.CharField(max_length=20, choices=APPROVAL_CHOICES, default="approved")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "aerrand_users"

    def __str__(self):
        return f"{self.full_name} ({self.business_name})"
