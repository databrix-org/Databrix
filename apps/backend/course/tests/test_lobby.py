from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APIClient

from course.models import Course, Enrollment, Group, Identity

from .base import PlatformCase, sso_state


class LobbyTests(PlatformCase):
    def setUp(self):
        super().setUp()
        Enrollment.objects.create(student=self.other, course=self.course)

    def as_(self, user):
        api = APIClient()
        api.force_authenticate(user)
        return api

    def lobby(self, user):
        return self.as_(user).get(f"/api/v1/courses/{self.course.pk}/lobby/").data

    def test_student_sees_teams_seats_and_who_is_looking(self):
        data = self.lobby(self.other)
        self.assertEqual(data["team_size"], 2)
        team = data["teams"][0]
        self.assertEqual([m["first_name"] for m in team["members"]], ["Test"])
        self.assertEqual(team["free"], 1)
        self.assertEqual([p["id"] for p in data["looking"]], [self.other.pk])
        self.assertNotIn("email", team["members"][0])
        self.assertFalse(data["manage"])

    def test_student_creates_team_then_abandoned_team_disappears(self):
        api = self.as_(self.other)
        r = api.post("/api/v1/groups/", {"course": self.course.pk, "name": "Pandas"}, format="json")
        self.assertEqual(r.status_code, 201)
        team = Group.objects.get(pk=r.data["id"])
        self.assertEqual((team.name, list(team.members.all())), ("Pandas", [self.other]))
        self.assertEqual(api.post("/api/v1/groups/", {"course": self.course.pk}, format="json").status_code, 400)
        api.post(f"/api/v1/groups/{team.pk}/leave/")
        self.assertFalse(Group.objects.filter(pk=team.pk).exists())

    def test_lock_stops_students_but_not_staff(self):
        Course.objects.filter(pk=self.course.pk).update(teams_locked=True)
        api = self.as_(self.other)
        self.assertEqual(api.post(f"/api/v1/groups/{self.group.pk}/join/").status_code, 400)
        self.assertEqual(api.post("/api/v1/groups/", {"course": self.course.pk}, format="json").status_code, 400)
        r = self.as_(self.teacher).post(f"/api/v1/groups/{self.group.pk}/assign/", {"user_id": self.other.pk})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.group.members.filter(pk=self.other.pk).exists())

    def test_staff_moves_students_and_capacity_still_applies(self):
        target = Group.objects.create(course=self.course)
        staff = self.as_(self.teacher)
        staff.post(f"/api/v1/groups/{target.pk}/assign/", {"user_id": self.student.pk})
        self.assertFalse(self.group.members.exists())
        self.assertTrue(Group.objects.filter(pk=self.group.pk).exists())  # staff moves keep teams
        third = get_user_model().objects.create_user(username="t3", email="t3@example.invalid", first_name="T", last_name="Three")
        Enrollment.objects.create(student=third, course=self.course)
        staff.post(f"/api/v1/groups/{target.pk}/assign/", {"user_id": self.other.pk})
        self.assertEqual(staff.post(f"/api/v1/groups/{target.pk}/assign/", {"user_id": third.pk}).status_code, 400)
        self.assertEqual(self.as_(self.student).post(f"/api/v1/groups/{target.pk}/assign/", {"user_id": third.pk}).status_code, 403)

    def test_members_may_only_rename_their_open_team(self):
        api = self.as_(self.student)
        self.assertEqual(api.patch(f"/api/v1/groups/{self.group.pk}/", {"name": "Owls"}, format="json").status_code, 200)
        self.assertEqual(api.patch(f"/api/v1/groups/{self.group.pk}/", {"lab_url": "https://hub.example.invalid/"}, format="json").status_code, 403)
        self.assertEqual(self.as_(self.other).patch(f"/api/v1/groups/{self.group.pk}/", {"name": "X"}, format="json").status_code, 403)

    def test_new_courses_need_one_of_three_levels(self):
        api = self.as_(self.teacher)
        self.assertEqual(api.post("/api/v1/courses/", {"title": "A"}, format="json").status_code, 400)
        self.assertEqual(api.post("/api/v1/courses/", {"title": "A", "difficulty_level": 5}, format="json").status_code, 400)
        r = api.post("/api/v1/courses/", {"title": "A", "difficulty_level": 2}, format="json")
        self.assertEqual((r.status_code, r.data["difficulty_level"]), (201, 2))


@override_settings(SSO_ENABLED=True, SSO_EMAIL_DOMAINS=["lehre.dhbw-stuttgart.de"])
@patch.dict("os.environ", {"SSO_GATEWAY_SECRET": "test-gateway-secret"})
class ShibbolethTests(PlatformCase):
    def callback(self, email, subject="s-1"):
        nonce = sso_state(self.client.get("/auth/institutional/login/"))
        return self.client.get(
            "/auth/institutional/callback/",
            {"state": nonce},
            HTTP_X_DATABRIX_SSO_SECRET="test-gateway-secret",
            HTTP_X_DATABRIX_SSO_ISSUER="https://idp.dhbw.example/idp",
            HTTP_X_DATABRIX_SSO_SUBJECT=subject,
            HTTP_X_DATABRIX_SSO_EMAIL=email,
            HTTP_X_DATABRIX_SSO_FIRST_NAME="Ada",
            HTTP_X_DATABRIX_SSO_LAST_NAME="Lovelace",
        )

    def test_state_cookie_survives_the_idp_cross_site_post(self):
        cookie = self.client.get("/auth/institutional/login/").cookies["databrix_sso_state"]
        self.assertEqual((cookie["samesite"], cookie["secure"], cookie["httponly"]), ("None", True, True))
        self.assertEqual(cookie["path"], "/auth/institutional/")

    def test_other_domains_are_refused(self):
        self.assertEqual(self.callback("ada@example.org").status_code, 403)

    def test_new_lehre_account_is_a_student_and_lands_on_dashboard(self):
        r = self.callback("ada@lehre.dhbw-stuttgart.de")
        self.assertEqual(r["Location"], "http://localhost:8080/de/")
        user = get_user_model().objects.get(email="ada@lehre.dhbw-stuttgart.de")
        self.assertFalse(user.is_instructor)

    def test_old_shibboleth_account_links_once_but_password_accounts_do_not(self):
        legacy = get_user_model().objects.create(username="ada@lehre.dhbw-stuttgart.de",
                                                 email="ada@lehre.dhbw-stuttgart.de", password="")
        self.assertEqual(self.callback("ada@lehre.dhbw-stuttgart.de").status_code, 302)
        self.assertTrue(Identity.objects.filter(user=legacy, subject="s-1").exists())
        self.client.logout()
        get_user_model().objects.create_user(username="bob", email="bob@lehre.dhbw-stuttgart.de", first_name="Bob",
                                             last_name="B", password="Long-test-pass-449!")
        self.assertEqual(self.callback("bob@lehre.dhbw-stuttgart.de", subject="s-2").status_code, 409)


class JoinCourseTests(PlatformCase):
    def test_students_see_whether_a_key_is_needed_but_never_the_key(self):
        api = APIClient()
        api.force_authenticate(self.other)
        data = api.get(f"/api/v1/courses/{self.course.pk}/").json()
        self.assertTrue(data["requires_key"])
        self.assertNotIn("enrollment_key", data)
        self.assertNotIn("invite", str(data))
        self.assertEqual(api.post(f"/api/v1/courses/{self.course.pk}/enroll/", {"key": "wrong"}).status_code, 400)
        Course.objects.filter(pk=self.course.pk).update(enrollment_key="")
        self.assertFalse(api.get(f"/api/v1/courses/{self.course.pk}/").json()["requires_key"])
        self.assertEqual(api.post(f"/api/v1/courses/{self.course.pk}/enroll/", {}).status_code, 200)
        self.assertTrue(api.get(f"/api/v1/courses/{self.course.pk}/").json()["enrolled"])
