import logging
from typing import Any

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_protect

from .forms import LoginForm, RegistrationForm

logger = logging.getLogger(__name__)


@csrf_protect
def register(request: HttpRequest) -> HttpResponse:
    """Handle user registration with validation and messaging."""
    if request.user.is_authenticated:
        messages.info(request, "You are already logged in.")
        return redirect("accounts:dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            logger.info("New user registered: %s", user.username)
            messages.success(request, "Registration successful. Please log in.")
            return redirect("accounts:login")
        messages.error(request, "Please correct the errors below.")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@csrf_protect
def login_view(request: HttpRequest) -> HttpResponse:
    """Authenticate users via username or email."""
    if request.user.is_authenticated:
        messages.info(request, "You are already logged in.")
        return redirect("accounts:dashboard")

    next_url = request.GET.get("next") or request.POST.get("next")

    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            user = form.get_user()
            if user:
                auth_login(request, user)
                request.session["last_login_ip"] = request.META.get("REMOTE_ADDR")
                messages.success(request, "Logged in successfully.")
                if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=not request.is_secure()):
                    return redirect(next_url)
                return redirect("accounts:dashboard")
        messages.error(request, "Invalid login. Please try again.")
    else:
        form = LoginForm()

    return render(request, "accounts/login.html", {"form": form, "next": next_url})


@login_required
def logout_view(request: HttpRequest) -> HttpResponse:
    """Log out and clear the session."""
    auth_logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("accounts:login")


@login_required
def dashboard(request: HttpRequest) -> HttpResponse:
    """Protected dashboard."""
    return render(request, "accounts/dashboard.html")