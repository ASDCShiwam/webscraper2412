import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib import auth, messages
from django.utils import timezone

logger = logging.getLogger(__name__)


class SessionSecurityMiddleware:
    """
    Rotate session identifiers after authentication to mitigate fixation.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.process_request(request)
        if response:
            return response
        return self.get_response(request)

    def process_request(self, request):
        if request.user.is_authenticated and not request.session.get("session_secured"):
            request.session.cycle_key()
            request.session["session_secured"] = True
            logger.info("Session key rotated for user: %s", request.user.username)
        return None


class SessionTimeoutMiddleware:
    """
    Enforce idle session timeouts.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.process_request(request)
        if response:
            return response
        return self.get_response(request)

    def process_request(self, request):
        if not request.user.is_authenticated:
            return None

        timeout_seconds = getattr(settings, "SESSION_IDLE_TIMEOUT", 1800)
        now = timezone.now()
        last_activity_str = request.session.get("last_activity")

        if last_activity_str:
            try:
                last_activity = datetime.fromisoformat(last_activity_str)
                if timezone.is_naive(last_activity):
                    last_activity = timezone.make_aware(last_activity)
            except (ValueError, TypeError):
                last_activity = now
        else:
            last_activity = now

        if now - last_activity > timedelta(seconds=timeout_seconds):
            username = request.user.get_username()
            auth.logout(request)
            messages.warning(request, "Your session has expired due to inactivity. Please log in again.")
            logger.info("Session timed out for user: %s", username)
            return None

        request.session["last_activity"] = now.isoformat()
        return None