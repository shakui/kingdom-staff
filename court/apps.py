from django.apps import AppConfig


class CourtConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "court"
    verbose_name = "Кадровая служба"

    def ready(self):
        from . import signals  # noqa: F401
