from datetime import date
from io import BytesIO

import phonenumbers
from django.contrib.auth.password_validation import validate_password
from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from .models import User

DISTRICTS = "Bagerhat Bandarban Barguna Barishal Bhola Bogura Brahmanbaria Chandpur Chapainawabganj Chattogram Chuadanga Cox's Bazar Cumilla Dhaka Dinajpur Faridpur Feni Gaibandha Gazipur Gopalganj Habiganj Jamalpur Jashore Jhalokati Jhenaidah Joypurhat Khagrachhari Khulna Kishoreganj Kurigram Kushtia Lakshmipur Lalmonirhat Madaripur Magura Manikganj Meherpur Moulvibazar Munshiganj Mymensingh Naogaon Narail Narayanganj Narsingdi Natore Netrokona Nilphamari Noakhali Pabna Panchagarh Patuakhali Pirojpur Rajbari Rajshahi Rangamati Rangpur Satkhira Shariatpur Sherpur Sirajganj Sunamganj Sylhet Tangail Thakurgaon".replace(
    "Cox's Bazar", "Cox's_Bazar"
).split()
DISTRICTS = [x.replace("_", " ") for x in DISTRICTS]


def normalize_phone(value):
    if not value:
        return ""
    try:
        number = phonenumbers.parse(value, "BD")
        if number.country_code != 880 or not phonenumbers.is_valid_number(number):
            raise ValueError()
    except (ValueError, phonenumbers.NumberParseException):
        raise serializers.ValidationError("Enter a valid Bangladesh phone number.") from None
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def clean_image(upload):
    if upload.size > 5 * 1024 * 1024:
        raise serializers.ValidationError("Images must be at most 5 MB.")
    try:
        with Image.open(upload) as im:
            if im.format not in ("JPEG", "PNG", "WEBP") or im.width * im.height > 20_000_000:
                raise ValueError()
            im.load()
            im.thumbnail((1600, 1600))
            output = BytesIO()
            im.convert("RGB").save(output, "JPEG", quality=85)
        return ContentFile(output.getvalue(), name="image.jpg")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise serializers.ValidationError(
            "Upload a valid JPEG, PNG or WebP image up to 20 megapixels."
        ) from None


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "phone",
            "phone_verified",
            "district",
            "address",
            "date_of_birth",
            "gender",
            "avatar",
            "email_verified",
            "date_joined",
        ]
        read_only_fields = ["id", "email", "role", "phone_verified", "email_verified", "date_joined"]

    validate_phone = staticmethod(normalize_phone)
    validate_avatar = staticmethod(clean_image)

    def validate_date_of_birth(self, value):
        if value and value > date.today():
            raise serializers.ValidationError("Date of birth cannot be in the future.")
        return value

    def validate_district(self, value):
        if value and value not in DISTRICTS:
            raise serializers.ValidationError("Choose a Bangladesh district.")
        return value


class RegisterSerializer(UserSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=1024)
    role = serializers.ChoiceField(choices=User.Role.choices)
    email = serializers.EmailField(max_length=254)

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ["password"]
        read_only_fields = ["id", "phone_verified", "email_verified", "date_joined"]

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Unable to register this email. Try account recovery.")
        return value

    def validate(self, attrs):
        validate_password(attrs["password"], User(email=attrs["email"], full_name=attrs["full_name"]))
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(trim_whitespace=False, max_length=1024)


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False, max_length=1024)
    new_password = serializers.CharField(trim_whitespace=False, max_length=1024)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class ResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=512)
    new_password = serializers.CharField(trim_whitespace=False, max_length=1024)


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)
