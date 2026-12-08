from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Kingdom(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "королевство"
        verbose_name_plural = "Королевства"

    def __str__(self):
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        KING = "king", "Король"
        SUBJECT = "subject", "Подданный"

    role = models.CharField("Роль", max_length=10, choices=Role.choices, blank=True)
    kingdom = models.ForeignKey(
        Kingdom, models.PROTECT, null=True, blank=True, verbose_name="Королевство"
    )
    age = models.PositiveSmallIntegerField(
        "Возраст", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(150)]
    )
    king = models.ForeignKey(
        "self",
        models.PROTECT,
        related_name="subjects",
        null=True,
        blank=True,
        verbose_name="Король",
    )

    def __str__(self):
        return self.first_name or self.username


class Trial(models.Model):
    kingdom = models.OneToOneField(Kingdom, models.CASCADE, verbose_name="Королевство")
    code = models.SlugField("Уникальный код", unique=True)

    class Meta:
        verbose_name = "испытание"
        verbose_name_plural = "Испытания"

    def __str__(self):
        return f"{self.kingdom} · {self.code}"


class Question(models.Model):
    trial = models.ForeignKey(Trial, models.CASCADE, related_name="questions")
    text = models.CharField("Текст вопроса", max_length=500)

    class Meta:
        ordering = ["id"]
        verbose_name = "вопрос"
        verbose_name_plural = "Вопросы"

    def __str__(self):
        return self.text


class Submission(models.Model):
    candidate = models.OneToOneField(User, models.CASCADE, related_name="submission")
    code = models.CharField(max_length=50)
    # Снимок сохраняет формулировки даже после редактирования испытания.
    answers = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class Event(models.Model):
    class Action(models.TextChoices):
        LOGIN = "login", "Вход"
        LOGOUT = "logout", "Выход"
        FAILED = "failed", "Неудачный вход"
        REGISTER = "register", "Регистрация"
        SUBMIT = "submit", "Испытание пройдено"
        ENROLL = "enroll", "Зачисление"
        MAIL_ERROR = "mail_error", "Ошибка отправки письма"

    created_at = models.DateTimeField("Время", auto_now_add=True)
    actor = models.CharField("Логин", max_length=150)
    action = models.CharField("Действие", choices=Action.choices, max_length=20)
    detail = models.CharField("Подробности", max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "событие"
        verbose_name_plural = "Журнал событий"
