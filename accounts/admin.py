from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Expose the custom User model in Django admin."""

    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Additional Info", {"fields": ()}),
    )