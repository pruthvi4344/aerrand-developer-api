"""GET /v1/ (and /): a short welcome, so opening the API's address in a browser doesn't show "Not Found"."""

from django.conf import settings
from django.http import JsonResponse

DOCS = "https://github.com/pruthvi4344/aerrand-developer-api/blob/main/docs/API_TESTING.md"


def api_index(request):
    return JsonResponse(
        {
            "name": "Aerrand Developer API",
            "version": "v1",
            "status": "ok",
            "message": "Send requests to the endpoints below with your API key: Authorization: Bearer aer_test_...",
            "dashboard": settings.APP_BASE_URL,
            "docs": DOCS,
            "endpoints": [
                "GET  /v1/service-areas",
                "POST /v1/quotes",
                "POST /v1/errands",
                "GET  /v1/errands/{id}",
                "GET  /v1/errands/{id}/tracking",
                "PUT  /v1/errands/{id}/dropoff",
                "POST /v1/errands/{id}/cancel",
                "GET  /v1/wallet",
            ],
        },
        json_dumps_params={"indent": 2},
    )
