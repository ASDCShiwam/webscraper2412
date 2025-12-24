from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model to allow future extensibility.
    Currently mirrors Django's AbstractUser with a unique email field.
    """

    email = models.EmailField(unique=True)

    def __str__(self) -> str:
        return self.get_username()