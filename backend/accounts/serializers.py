from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import AerrandUser

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    business = serializers.CharField(max_length=150, required=False, allow_blank=True)
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(username=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def create(self, validated_data):
        name = validated_data["name"].strip()
        first, _, last = name.partition(" ")

        # 1. Login account (auth_user): stores the hashed password.
        user = User.objects.create_user(
            username=validated_data["email"],
            email=validated_data["email"],
            password=validated_data["password"],
            first_name=first,
            last_name=last,
        )

        # 2. Aerrand details (aerrand_users). If this fails, remove the login
        #    account too so we never keep a half-registered user.
        try:
            AerrandUser.objects.create(
                user=user,
                full_name=name,
                email=user.email,
                business_name=validated_data.get("business", "").strip(),
            )
        except Exception:
            user.delete()
            raise

        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)