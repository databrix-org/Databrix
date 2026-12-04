from unittest.mock import patch
from django.core import signing
from django.core.cache import cache
from allauth.account.models import EmailAddress
from rest_framework.test import APIClient
from course.models import CustomUserModel
from .base import PlatformCase

PASSWORD = "Fresh-Password-583!"


class RegistrationTests(PlatformCase):
    def setUp(self):
        super().setUp()
        cache.clear()  # registration throttle
        self.admin = CustomUserModel.objects.create_superuser(
            username="root",
            email="root@example.invalid",
            first_name="Ada",
            last_name="Admin",
            password="Long-test-pass-449!",
        )
        self.anon = APIClient()

    def register(self, email="new.person@gmail.example", **extra):
        return self.anon.post(
            "/api/v1/session/register/",
            {"first_name": "Nora", "last_name": "Neu", "email": email, "password": PASSWORD} | extra,
            format="json",
        )

    def login(self, email="new.person@gmail.example"):
        return self.anon.post(
            "/api/v1/session/change/", {"email": email, "password": PASSWORD}, format="json"
        )

    def verify(self, user):
        key = signing.dumps({"user": user.pk, "email": user.email}, salt="databrix-email")
        return self.anon.post("/api/v1/session/verify/", {"key": key}, format="json")

    def test_registration_is_pending_until_verified_and_accepted(self):
        self.assertEqual(self.register().status_code, 202)
        user = CustomUserModel.objects.get(email="new.person@gmail.example")
        self.assertTrue(user.approval_pending)
        self.assertFalse(user.is_active)
        self.assertFalse(user.is_instructor or user.is_superuser)
        r = self.login()
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["code"], "approval_pending")
        verified = self.verify(user).json()
        self.assertEqual(verified["email"], user.email)
        self.assertTrue(verified["approval_pending"])
        self.assertEqual(self.login().status_code, 403)  # verified, still not accepted

        admin = APIClient()
        admin.force_authenticate(self.admin)
        listed = admin.get("/api/v1/users/").json()
        self.assertEqual(listed[0]["email"], user.email)  # pending requests first
        self.assertTrue(listed[0]["approval_pending"] and listed[0]["email_verified"])
        EmailAddress.objects.filter(user=user).update(verified=False)
        self.assertEqual(admin.post(f"/api/v1/users/{user.pk}/").status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_active and not user.approval_pending)
        r = self.login()  # accepted, email not yet confirmed: say so
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["code"], "email_unconfirmed")
        self.verify(user)
        self.assertEqual(self.login().status_code, 200)

    def test_wrong_password_does_not_reveal_pending_state(self):
        self.register()
        r = self.anon.post(
            "/api/v1/session/change/",
            {"email": "new.person@gmail.example", "password": "wrong-password-123"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)

    def test_existing_email_gets_same_answer_and_no_change(self):
        before = self.student.password
        r = self.register(email=self.student.email.upper())
        self.assertEqual(r.status_code, 202)
        self.student.refresh_from_db()
        self.assertEqual(self.student.password, before)
        self.assertEqual(CustomUserModel.objects.filter(email__iexact=self.student.email).count(), 1)

    def test_weak_password_and_missing_name_rejected(self):
        self.assertEqual(self.register(password="short").status_code, 400)
        self.assertEqual(self.register(first_name=" ").status_code, 400)
        self.assertFalse(CustomUserModel.objects.filter(email="new.person@gmail.example").exists())

    def test_reject_deletes_only_pending_and_only_admins_decide(self):
        self.register()
        user = CustomUserModel.objects.get(email="new.person@gmail.example")
        self.assertEqual(self.api.post(f"/api/v1/users/{user.pk}/").status_code, 403)  # a student
        admin = APIClient()
        admin.force_authenticate(self.admin)
        self.assertEqual(admin.post(f"/api/v1/users/{self.student.pk}/").status_code, 403)
        self.assertEqual(admin.delete(f"/api/v1/users/{user.pk}/").status_code, 200)
        self.assertFalse(CustomUserModel.objects.filter(pk=user.pk).exists())
        admin.delete(f"/api/v1/users/{self.student.pk}/")  # active accounts are only deactivated
        self.assertTrue(CustomUserModel.objects.filter(pk=self.student.pk).exists())
        r = admin.delete(f"/api/v1/users/{self.student.pk}/")  # deactivated, but enrolled: kept
        self.assertEqual(r.status_code, 409)
        self.assertTrue(CustomUserModel.objects.filter(pk=self.student.pk).exists())
        self.assertFalse(EmailAddress.objects.filter(email="new.person@gmail.example").exists())

    def test_deactivated_account_can_be_reactivated_or_deleted_without_history(self):
        admin = APIClient()
        admin.force_authenticate(self.admin)
        self.register()
        user = CustomUserModel.objects.get(email="new.person@gmail.example")
        self.verify(user)
        admin.post(f"/api/v1/users/{user.pk}/")
        admin.delete(f"/api/v1/users/{user.pk}/")  # deactivate
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertEqual(self.register().status_code, 202)  # re-registering changes nothing
        self.assertEqual(self.login().status_code, 400)
        self.assertEqual(admin.post(f"/api/v1/users/{user.pk}/").status_code, 200)  # reactivate
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(admin.post(f"/api/v1/users/{user.pk}/").status_code, 403)  # already active
        admin.delete(f"/api/v1/users/{user.pk}/")
        self.assertEqual(admin.delete(f"/api/v1/users/{user.pk}/").status_code, 200)
        self.assertFalse(CustomUserModel.objects.filter(pk=user.pk).exists())
        self.assertEqual(self.register().status_code, 202)  # the address is free again
        self.assertTrue(CustomUserModel.objects.get(email="new.person@gmail.example").approval_pending)

    def test_registering_again_resends_link_only_while_pending_and_unverified(self):
        self.register()
        user = CustomUserModel.objects.get(email="new.person@gmail.example")
        with patch("course.services.submissions.queue_job") as queued:
            self.assertEqual(self.register(password="Other-Password-991!").status_code, 202)
        self.assertEqual(queued.call_args.args[1]["recipients"], [user.email])
        self.assertIn("verify-email", queued.call_args.args[1]["body"])
        user.refresh_from_db()
        self.assertTrue(user.check_password(PASSWORD))  # nothing about the account changed
        self.verify(user)
        with patch("course.services.submissions.queue_job") as queued:
            self.register()
        queued.assert_not_called()

    def test_emails_and_links_follow_the_users_language(self):
        with patch("course.services.submissions.queue_job") as queued:
            self.register(locale="en")
        user = CustomUserModel.objects.get(email="new.person@gmail.example")
        self.assertEqual(user.language, "en")
        mails = {tuple(c.args[1]["recipients"]): c.args[1] for c in queued.call_args_list}
        self.assertIn("http://localhost:8080/en/account/verify-email?key=", mails[(user.email,)]["body"])
        self.assertIn("confirm your email", mails[(user.email,)]["subject"])
        self.assertIn("/de/registrations", mails[(self.admin.email,)]["body"])  # admin keeps German
        self.assertIn("Registrierung", mails[(self.admin.email,)]["subject"])

        self.verify(user)
        admin = APIClient()
        admin.force_authenticate(self.admin)
        with patch("course.services.submissions.queue_job") as queued:
            admin.post(f"/api/v1/users/{user.pk}/")
        self.assertIn("/en/login", queued.call_args.args[1]["body"])
        # signing in from the German UI switches later emails to German
        self.anon.post(
            "/api/v1/session/change/",
            {"email": user.email, "password": PASSWORD, "locale": "de"},
            format="json",
        )
        user.refresh_from_db()
        self.assertEqual(user.language, "de")
        with patch("course.services.submissions.queue_job") as queued:
            APIClient().post("/api/v1/session/reset/", {"email": user.email}, format="json")
        self.assertIn("/de/account/reset-password?key=", queued.call_args.args[1]["body"])
        self.assertEqual(self.anon.patch("/api/v1/session/change/", {"language": "en"}, format="json").json()["language"], "en")

    def test_language_defaults_from_cookie_then_browser(self):
        self.anon.cookies["locale"] = "en"
        self.register()
        self.assertEqual(CustomUserModel.objects.get(email="new.person@gmail.example").language, "en")
        browser = APIClient(HTTP_ACCEPT_LANGUAGE="de-DE,de;q=0.9")
        browser.post(
            "/api/v1/session/register/",
            {"first_name": "A", "last_name": "B", "email": "b@example.org", "password": PASSWORD},
            format="json",
        )
        self.assertEqual(CustomUserModel.objects.get(email="b@example.org").language, "de")


class ReviewerTests(PlatformCase):
    """Instructors an administrator authorised: student accounts only, notified like administrators."""

    def setUp(self):
        super().setUp()
        cache.clear()
        self.admin = CustomUserModel.objects.create_superuser(
            username="root", email="root@example.invalid", first_name="Ada", last_name="Admin",
            password="Long-test-pass-449!",
        )
        self.admin_api = APIClient()
        self.admin_api.force_authenticate(self.admin)
        self.reviewer_api = APIClient()
        self.reviewer_api.force_authenticate(self.teacher)

    def grant(self, user, value=True):
        r = self.admin_api.patch(
            f"/api/v1/users/{user.pk}/", {"can_review_registrations": value}, format="json"
        )
        user.refresh_from_db()  # force_authenticate keeps this object; real requests load it fresh
        return r

    def register(self, name="Nora\nBcc: x@evil.example"):
        with patch("course.services.submissions.queue_job") as queued:
            APIClient().post(
                "/api/v1/session/register/",
                {"first_name": name, "last_name": "Neu", "email": "nora@example.org", "password": PASSWORD},
                format="json",
            )
        return CustomUserModel.objects.get(email="nora@example.org"), queued

    def test_only_admins_grant_and_only_to_instructors(self):
        self.assertEqual(self.reviewer_api.get("/api/v1/users/").status_code, 403)
        self.assertEqual(self.grant(self.student).status_code, 403)
        self.assertEqual(self.grant(self.teacher).json()["can_review_registrations"], True)
        self.assertEqual(
            self.reviewer_api.patch(
                f"/api/v1/users/{self.stranger.pk}/", {"can_review_registrations": True}, format="json"
            ).status_code,
            403,
        )
        self.admin_api.patch(f"/api/v1/users/{self.teacher.pk}/", {"role": "student"}, format="json")
        self.teacher.refresh_from_db()
        self.assertFalse(self.teacher.can_review_registrations)  # removed with the instructor role

    def test_reviewer_is_notified_and_manages_only_students(self):
        self.grant(self.teacher)
        user, queued = self.register()
        notices = [c.args[1] for c in queued.call_args_list if "registrations" in c.args[1]["body"]]
        recipients = {r for n in notices for r in n["recipients"]}
        self.assertEqual(recipients, {self.admin.email, self.teacher.email})
        self.assertIn("nora@example.org", notices[0]["body"])
        self.assertNotIn("\n", notices[0]["subject"])  # a crafted name cannot add headers

        listed = {u["email"] for u in self.reviewer_api.get("/api/v1/users/").json()}
        self.assertIn(user.email, listed)
        self.assertNotIn(self.admin.email, listed)
        self.assertNotIn(self.stranger.email, listed)  # other instructors are not theirs to manage
        self.assertEqual(self.reviewer_api.post(f"/api/v1/users/{user.pk}/").status_code, 200)
        self.assertEqual(self.reviewer_api.delete(f"/api/v1/users/{user.pk}/").status_code, 200)  # deactivate
        self.assertEqual(self.reviewer_api.delete(f"/api/v1/users/{user.pk}/").status_code, 200)  # delete
        self.assertFalse(CustomUserModel.objects.filter(pk=user.pk).exists())
        for target in (self.stranger, self.admin):
            self.assertEqual(self.reviewer_api.delete(f"/api/v1/users/{target.pk}/").status_code, 403)
        self.assertEqual(
            self.reviewer_api.patch(f"/api/v1/users/{self.student.pk}/", {"role": "admin"}, format="json").status_code,
            403,
        )

    def test_revoked_reviewer_loses_access(self):
        self.grant(self.teacher)
        self.grant(self.teacher, False)
        self.assertEqual(self.reviewer_api.get("/api/v1/users/").status_code, 403)
