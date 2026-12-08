from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegistrationForm, TrialForm
from .models import User
from .services import LIMIT, candidates_for, enroll, questions_for, submit


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    register = request.GET.get("mode") == "register"
    data = request.POST if request.method == "POST" else None
    form = RegistrationForm(data) if register else LoginForm(request, data=data)
    if request.method == "POST" and form.is_valid():
        try:
            user = form.save() if register else form.get_user()
        except IntegrityError:
            form.add_error("username", "Этот логин уже занят.")
        else:
            login(request, user)
            return redirect("dashboard")
    return render(request, "home.html", {"form": form, "register": register})


@login_required
def dashboard(request):
    user = request.user
    if user.role == User.Role.KING:
        return render(
            request,
            "king.html",
            {
                "candidates": candidates_for(user),
                "subjects": user.subjects.order_by("username"),
                "limit": LIMIT,
            },
        )
    if user.role != User.Role.SUBJECT:
        if user.is_staff:
            return redirect("admin:index")
        return render(request, "unassigned.html", status=403)
    form = None
    if not hasattr(user, "submission"):
        questions = questions_for(user)
        if questions:
            form = TrialForm(questions, request.POST if request.method == "POST" else None)
            if request.method == "POST" and form.is_valid():
                try:
                    submit(user, form.cleaned_data)
                except ValidationError as error:
                    messages.error(request, error.messages[0])
                return redirect("dashboard")
    return render(request, "subject.html", {"form": form})


@login_required
def review(request, pk):
    candidate = get_object_or_404(candidates_for(request.user), pk=pk)
    return render(request, "review.html", {"candidate": candidate, "limit": LIMIT})


@login_required
@require_POST
def accept(request, pk):
    try:
        candidate = enroll(request.user, pk)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f"{candidate} теперь в числе ваших подданных.")
    return redirect("dashboard")
