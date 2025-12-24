from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.db.models import Q

User = get_user_model()


class EmailOrUsernameModelBackend(ModelBackend):
    """
    Custom authentication backend that allows users to log in with either
    their email address or username
    """
    
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        
        try:
            # Try to fetch the user by searching for username or email
            user = User.objects.get(
                Q(email__iexact=username) | Q(username__iexact=username)
            )
            
            # Check the password
            if user.check_password(password):
                return user
        except User.DoesNotExist:
            # Run the default password hasher to reduce timing differences
            User().set_password(password)
            return None
        except User.MultipleObjectsReturned:
            # In the rare case where there are multiple users
            return None
        
        return None
    
    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None


class RateLimitBackend(ModelBackend):
    """
    Authentication backend with built-in rate limiting
    """
    
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        
        try:
            user = User.objects.get(Q(email__iexact=username) | Q(username__iexact=username))
            
            # Check if account is locked
            if user.is_account_locked():
                return None
            
            # Verify password
            if user.check_password(password):
                # Reset failed attempts on successful login
                user.failed_login_attempts = 0
                user.account_locked_until = None
                user.save(update_fields=['failed_login_attempts', 'account_locked_until'])
                return user
            else:
                # Increment failed attempts
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= 5:
                    from django.utils import timezone
                    from datetime import timedelta
                    user.account_locked_until = timezone.now() + timedelta(minutes=30)
                user.save(update_fields=['failed_login_attempts', 'account_locked_until'])
                return None
                
        except User.DoesNotExist:
            User().set_password(password)
            return None
        except User.MultipleObjectsReturned:
            return None
        
        return None

# Add to settings.py:
# AUTHENTICATION_BACKENDS = [
#     'accounts.backends.RateLimitBackend',
#     'django.contrib.auth.backends.ModelBackend',
# ]