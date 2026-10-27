"""Read an errand (Aerrand API document, section 7)."""

import uuid

from rest_framework.response import Response

from .base import PublicView, errand_not_found, get_own_errand
from .models import Errand
from .shapes import full_errand, public, tracking


class ErrandDetailView(PublicView):
    endpoint = "GET /v1/errands/{id}"

    def get(self, request, errand_id):
        return Response(full_errand(request, get_own_errand(request, errand_id)))


class TrackingView(PublicView):
    endpoint = "GET /v1/errands/{id}/tracking"

    def get(self, request, errand_id):
        return Response({"status": True, "data": tracking(get_own_errand(request, errand_id))})


class PublicTrackingView(PublicView):
    """No API key: the errand id is the token. Only the safe subset is returned."""

    endpoint = "GET /v1/errands/{id}/public"

    def get(self, request, errand_id):
        try:
            errand = Errand.objects.filter(errand_id=uuid.UUID(str(errand_id))).first()
        except ValueError:
            errand = None
        if errand is None:
            raise errand_not_found()
        return Response({"success": True, "data": public(errand)})
