from functools import partial
from smtplib import SMTPException

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404

from .models import Event, Question, Submission, User

LIMIT = 3


def questions_for(user):
    return Question.objects.filter(trial__kingdom_id=user.kingdom_id).select_related("trial")


def candidates_for(king):
    if king.role != User.Role.KING:
        raise PermissionDenied
    return (
        User.objects.filter(
            role=User.Role.SUBJECT,
            kingdom_id=king.kingdom_id,
            king__isnull=True,
            submission__isnull=False,
        )
        .select_related("submission")
        .order_by("submission__created_at")
    )


@transaction.atomic
def submit(user, answers):
    candidate = User.objects.select_for_update().get(pk=user.pk)
    if candidate.role != User.Role.SUBJECT:
        raise PermissionDenied
    if hasattr(candidate, "submission"):
        raise ValidationError("Испытание уже пройдено.")
    questions = list(questions_for(candidate).select_for_update())
    if not questions or set(answers) != {str(q.pk) for q in questions}:
        raise ValidationError("Ответьте на все вопросы текущего испытания.")
    code = questions[0].trial.code
    Submission.objects.create(
        candidate=candidate,
        code=code,
        answers=[{"question": q.text, "answer": answers[str(q.pk)]} for q in questions],
    )
    Event.objects.create(actor=user.username, action=Event.Action.SUBMIT, detail=code)


def notify(candidate, king):
    try:
        send_mail(
            "Вы зачислены в подданные",
            f"{candidate}, ваше испытание принято. Королевство — {king.kingdom}. Ваш король — {king}.",
            None,
            [candidate.email],
        )
    except (OSError, SMTPException):
        Event.objects.create(
            actor=king.username, action=Event.Action.MAIL_ERROR, detail=candidate.username
        )


@transaction.atomic
def enroll(user, pk):
    # Блокируем короля до подсчёта мест, кандидата — до назначения.
    king = User.objects.select_for_update().get(pk=user.pk)
    candidate = get_object_or_404(candidates_for(king).select_for_update(), pk=pk)
    if king.subjects.count() >= LIMIT:
        raise ValidationError(f"У короля может быть не более {LIMIT} подданных.")
    candidate.king = king
    candidate.save(update_fields=["king"])
    Event.objects.create(actor=king.username, action=Event.Action.ENROLL, detail=candidate.username)
    transaction.on_commit(partial(notify, candidate, king))
    return candidate
