from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier
from unittest.mock import patch

from django.core import mail
from django.core.exceptions import ValidationError
from django.db import connections
from django.http import Http404
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APIClient

from .models import Event, Kingdom, Question, Trial, User
from .services import enroll, submit


def make_user(kingdom, name, role="subject"):
    return User.objects.create_user(
        username=name,
        first_name=name,
        role=role,
        kingdom=kingdom,
        age=25,
        email=f"{name}@example.org",
    )


def apply(kingdom, name):
    user = make_user(kingdom, name)
    submit(user, {str(q.id): False for q in kingdom.trial.questions.all()})
    return user


class CourtTests(TestCase):
    def setUp(self):
        self.kingdom = Kingdom.objects.get(name="Альден")
        self.king = make_user(self.kingdom, "Arthur", "king")
        self.subject = make_user(self.kingdom, "Tom")
        self.questions = list(self.kingdom.trial.questions.all())
        self.answers = {str(q.id): False for q in self.questions}
        self.client = APIClient()

    def test_registration_login_and_logging(self):
        data = {
            "username": "alex",
            "first_name": "Алексей",
            "role": "subject",
            "kingdom": self.kingdom.pk,
            "password1": "Strong!9845",
            "password2": "Strong!9845",
        }
        url = "/?mode=register"
        self.assertContains(self.client.post(url, data), "Обязательное поле для подданного")
        response = self.client.post(url, dict(data, age=21, email="alex@example.org"), follow=True)
        self.assertContains(response, self.questions[0].text)
        self.client.post("/logout/")
        self.client.post("/", {"username": "alex", "password": "wrong"})
        self.assertRedirects(
            self.client.post("/", {"username": "alex", "password": data["password1"]}), "/cabinet/"
        )
        self.assertEqual(
            list(Event.objects.filter(actor="alex").values_list("action", flat=True)),
            ["login", "failed", "logout", "login", "register"],
        )

    def test_king_registration(self):
        response = self.client.post(
            "/?mode=register",
            {
                "username": "king",
                "first_name": "Лев",
                "role": "king",
                "kingdom": self.kingdom.pk,
                "password1": "Secure!992",
                "password2": "Secure!992",
            },
            follow=True,
        )
        self.assertContains(response, "Кандидаты")

    def test_full_workflow(self):
        self.client.force_login(self.subject)
        self.assertContains(self.client.get("/cabinet/"), "пока не зачислены")
        self.client.post("/cabinet/", {str(self.questions[0].pk): "true"})
        self.assertFalse(hasattr(User.objects.get(pk=self.subject.pk), "submission"))
        response = self.client.post(
            "/cabinet/", {key: "false" for key in self.answers}, follow=True
        )
        self.assertContains(response, "на рассмотрении")
        self.assertNotContains(response, self.questions[0].text)
        self.client.force_login(self.king)
        self.assertContains(self.client.get("/cabinet/"), "Tom")
        path = f"/candidates/{self.subject.pk}/"
        self.assertContains(self.client.get(path), "Нет")
        self.assertEqual(self.client.get(path + "enroll/").status_code, 405)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(path + "enroll/")
        self.assertEqual(mail.outbox[0].to, [self.subject.email])
        self.assertIn("Arthur", mail.outbox[0].body)
        self.assertEqual(self.client.post(path + "enroll/").status_code, 404)
        self.assertTrue(Event.objects.filter(action="enroll").exists())
        self.client.force_login(self.subject)
        self.assertContains(self.client.get("/cabinet/"), "Ваш король — Arthur")

    def test_api_validation_and_snapshot(self):
        self.client.force_login(self.subject)
        self.assertEqual(len(self.client.get("/api/me/").json()["questions"]), 3)
        for answers in [{}, {"999": True}, dict.fromkeys(self.answers, "false")]:
            self.assertEqual(
                self.client.post("/api/trial/", {"answers": answers}, format="json").status_code,
                400,
            )
        for status in (201, 400):
            self.assertEqual(
                self.client.post(
                    "/api/trial/", {"answers": self.answers}, format="json"
                ).status_code,
                status,
            )
        self.questions[0].delete()
        self.client.force_login(self.king)
        data = self.client.get(f"/api/candidates/{self.subject.pk}/").json()
        self.assertEqual(data["answers"][0], {"question": self.questions[0].text, "answer": False})

    def test_permissions(self):
        self.assertEqual(self.client.get("/api/me/").status_code, 403)
        self.client.force_login(self.subject)
        self.assertEqual(self.client.get("/api/candidates/").status_code, 403)
        self.assertEqual(
            self.client.post(f"/api/candidates/{self.subject.pk}/enroll/").status_code, 403
        )
        self.client.force_login(self.king)
        other = apply(Kingdom.objects.get(name="Вестмар"), "Bob")
        self.assertEqual(self.client.get("/api/candidates/").json(), [])
        for user in [other, self.subject]:
            self.assertEqual(
                self.client.post(f"/api/candidates/{user.pk}/enroll/").status_code, 404
            )
            self.assertEqual(self.client.get(f"/candidates/{user.pk}/").status_code, 404)
        self.assertEqual(
            self.client.post("/api/trial/", {"answers": self.answers}, format="json").status_code,
            403,
        )

    def test_limit(self):
        self.client.force_login(self.king)
        for index in range(4):
            candidate = apply(self.kingdom, f"person{index}")
            result = self.client.post(f"/api/candidates/{candidate.pk}/enroll/")
            self.assertEqual(result.status_code, 200 if index < 3 else 409)
        self.assertEqual(self.king.subjects.count(), 3)

    def test_mail_error_does_not_undo_enrollment(self):
        submit(self.subject, self.answers)
        with (
            patch("court.services.send_mail", side_effect=OSError),
            self.captureOnCommitCallbacks(execute=True),
        ):
            enroll(self.king, self.subject.pk)
        self.assertTrue(Event.objects.filter(action="mail_error").exists())
        self.assertEqual(self.king.subjects.count(), 1)

    def test_export(self):
        admin = User.objects.create_superuser(username="admin", password="secure-865")
        self.client.force_login(admin)
        event = Event.objects.create(actor="=1+2", action="failed")
        response = self.client.post(
            reverse("admin:court_event_changelist"),
            {"action": "export_excel", "_selected_action": [event.pk]},
        )
        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual(sheet.max_row, 2)
        self.assertEqual(sheet["B2"].data_type, "s")
        self.assertEqual(sheet["C2"].value, "Неудачный вход")


@skipUnlessDBFeature("has_select_for_update")
class ConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.kingdom = Kingdom.objects.create(name="Север")
        trial = Trial.objects.create(kingdom=self.kingdom, code="N")
        Question.objects.create(trial=trial, text="Готовы?")
        self.king = make_user(self.kingdom, "Leo", "king")

    def race(self, pairs):
        barrier = Barrier(2)

        def run(pair):
            try:
                barrier.wait(timeout=10)
                enroll(*pair)
                return True
            except (ValidationError, Http404):
                return False
            finally:
                connections.close_all()

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(run, pairs), [True, False])
        self.assertEqual(len(mail.outbox), 1)

    def test_last_slot(self):
        for name in ("one", "two"):
            make_user(self.kingdom, name)
        User.objects.filter(role="subject").update(king=self.king)
        self.race([(self.king, apply(self.kingdom, name).pk) for name in ("a", "b")])
        self.assertEqual(self.king.subjects.count(), 3)

    def test_same_candidate(self):
        other = make_user(self.kingdom, "Max", "king")
        candidate = apply(self.kingdom, "candidate")
        self.race([(self.king, candidate.pk), (other, candidate.pk)])
