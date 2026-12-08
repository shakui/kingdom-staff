from typing import ClassVar

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserCreationForm,
    UsernameField,
)
from django.db import transaction

from .models import Event, Kingdom, User


class LoginForm(AuthenticationForm):
    error_messages: ClassVar = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверный логин или пароль. Проверьте раскладку и регистр букв.",
    }
    username = UsernameField(
        label="Логин",
        widget=forms.TextInput(attrs={"autocomplete": "username", "spellcheck": "false"}),
    )


class RegistrationForm(UserCreationForm):
    role = forms.ChoiceField(
        label="Роль", choices=User.Role.choices, widget=forms.RadioSelect, initial=User.Role.SUBJECT
    )
    kingdom = forms.ModelChoiceField(
        label="Королевство", queryset=Kingdom.objects.all(), empty_label="Выберите королевство"
    )
    first_name = forms.CharField(
        label="Имя", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "given-name"})
    )

    class Meta(UserCreationForm.Meta):
        model = User
        labels: ClassVar = {"username": "Логин", "email": "Голубь (email)"}
        widgets: ClassVar = {
            "username": forms.TextInput(attrs={"autocomplete": "username", "spellcheck": "false"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "spellcheck": "false"}),
            "age": forms.NumberInput(attrs={"min": 1, "max": 150, "inputmode": "numeric"}),
        }
        fields = ("role", "kingdom", "username", "first_name", "age", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.pop("autofocus", None)
        self.fields["password1"].widget.attrs["aria-describedby"] = "password-hint"

    def clean(self):
        data = super().clean()
        if data.get("role") == User.Role.SUBJECT:
            for field in ("email", "age"):
                if not data.get(field):
                    self.add_error(field, "Обязательное поле для подданного.")
        return data

    @transaction.atomic
    def save(self):
        user = super().save()
        Event.objects.create(actor=user.username, action=Event.Action.REGISTER, detail=user.role)
        return user


class TrialForm(forms.Form):
    def __init__(self, questions, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for question in questions:
            self.fields[str(question.pk)] = forms.TypedChoiceField(
                label=question.text,
                choices=[("true", "Да"), ("false", "Нет")],
                coerce=lambda value: value == "true",
                widget=forms.RadioSelect,
            )
