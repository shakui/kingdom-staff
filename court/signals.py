from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.dispatch import receiver

from .models import Event


@receiver(user_logged_in)
def log_login(sender, user, **kwargs):
    Event.objects.create(actor=user.username, action=Event.Action.LOGIN)


@receiver(user_logged_out)
def log_logout(sender, user, **kwargs):
    if user:
        Event.objects.create(actor=user.username, action=Event.Action.LOGOUT)


@receiver(user_login_failed)
def log_failure(sender, credentials, **kwargs):
    Event.objects.create(
        actor=str(credentials.get("username", ""))[:150], action=Event.Action.FAILED
    )
