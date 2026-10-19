from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AerrandUser
from .serializers import LoginSerializer, RegisterSerializer
from .tokens import TokenAuthentication, make_token


def user_data(user):
    # Users created before aerrand_users existed get their record made here.
    profile, _ = AerrandUser.objects.get_or_create(
        user=user,
        defaults={
            "full_name": f"{user.first_name} {user.last_name}".strip(),
            "email": user.email,
        },
    )
    return {
        "id": str(user.pk),
        "email": profile.email,
        "name": profile.full_name,
        "business": profile.business_name,
        "approvalStatus": profile.approval_status,
    }


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {"user": user_data(user), "token": make_token(user)},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = authenticate(username=email, password=serializer.validated_data["password"])
        if user is None:
            return Response({"detail": "Invalid email or password."},
                            status=status.HTTP_401_UNAUTHORIZED)
        return Response({"user": user_data(user), "token": make_token(user)})


class MeView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(user_data(request.user))


class ConfirmPasswordView(APIView):
    """Re-checks the signed-in user's password before sensitive actions like creating API keys."""

    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not request.user.check_password(request.data.get("password", "")):
            return Response({"detail": "That password is not right. Try again."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)
