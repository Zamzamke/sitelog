"""Self-service accounts: sign up (creates a user and their company), sign in, and who-am-I."""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from .models import Company

User = get_user_model()


class AuthThrottle(AnonRateThrottle):
    """Slows down password guessing and mass sign-ups (per IP address)."""
    scope = "auth"


class AskThrottle(UserRateThrottle):
    """Each question costs an AI call, so cap them per user."""
    scope = "ask"


class SignupSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128, style={"input_type": "password"})
    company_name = serializers.CharField(max_length=200)

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(username__iexact=value).exists() or User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists. Try signing in.")
        return value

    def validate(self, data):
        user = User(username=data["email"], email=data["email"], first_name=data["name"])
        try:
            validate_password(data["password"], user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)})
        return data

    @transaction.atomic
    def create(self, data):
        user = User.objects.create_user(username=data["email"], email=data["email"], password=data["password"],
                                        first_name=data["name"].strip())
        company = Company.objects.create(name=data["company_name"].strip(), owner_name=data["name"].strip())
        company.members.add(user)
        return user


def me_data(user):
    company = Company.objects.filter(members=user).first()
    return {"name": user.get_full_name() or user.username, "email": user.email,
            "company": company.name if company else None}


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthThrottle])
def signup(request):
    serializer = SignupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": me_data(user)}, status=201)


class SignIn(ObtainAuthToken):
    """Token login. Accepts the email used at sign-up or a username (e.g. accounts made in the admin)."""
    throttle_classes = [AuthThrottle]

    def post(self, request, *args, **kwargs):
        data = request.data.copy()
        if "@" in data.get("username", ""):
            data["username"] = data["username"].strip().lower()
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        token, _ = Token.objects.get_or_create(user=serializer.validated_data["user"])
        return Response({"token": token.key})


@api_view(["GET"])
def me(request):
    return Response(me_data(request.user))
