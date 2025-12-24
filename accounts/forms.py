
from typing import Optional

from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


class RegistrationForm(forms.ModelForm):
    """User registration with strong password validation."""

    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ["username", "email"]
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control", "autocomplete": "username"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
        }

    def clean_username(self) -> str:
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("This username is already taken.")
        return username

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_password1(self) -> str:
        password = self.cleaned_data.get("password1", "")
        validate_password(password)
        return password

    def clean(self) -> dict:
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise ValidationError("Passwords do not match.")
        return cleaned_data

    def save(self, commit: bool = True) -> User:
        user: User = super().save(commit=False)
        user.username = self.cleaned_data["username"]
        user.email = self.cleaned_data["email"]
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    """Authenticate with username or email."""

    username_or_email = forms.CharField(
        label="Username or Email",
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "username"}),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "current-password"}),
    )

    def __init__(self, *args, **kwargs) -> None:
        self.user_cache: Optional[User] = None
        super().__init__(*args, **kwargs)

    def clean(self) -> dict:
        cleaned_data = super().clean()
        identifier = cleaned_data.get("username_or_email", "").strip()
        password = cleaned_data.get("password")

        if identifier and password:
            user = self._get_user_by_identifier(identifier)
            if user:
                self.user_cache = authenticate(username=user.username, password=password)

            if self.user_cache is None:
                raise ValidationError("Invalid credentials. Please check your username/email and password.")

            if not self.user_cache.is_active:
                raise ValidationError("This account is inactive.")
        return cleaned_data

    def _get_user_by_identifier(self, identifier: str) -> Optional[User]:
        """Fetch a user by username or email without leaking existence details."""
        try:
            if "@" in identifier:
                return User.objects.filter(email__iexact=identifier).first()
            return User.objects.filter(username__iexact=identifier).first()
        except User.DoesNotExist:
            return None

    def get_user(self) -> Optional[User]:
        return self.user_cache