import base64
import time

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.test import override_settings
from moto import mock_aws
from rest_framework.test import APIClient

from course.integrations.notebooks.launch import public_key
from course.integrations.storage.client import bucket, client
from course.models import Asset, Course, Enrollment, Group, NotebookAccess

from .base import PlatformCase

SEED = base64.b64encode(bytes(range(32))).decode()
HUB = "https://hub.example.invalid/jupyterhub/"


@override_settings(
    NOTEBOOK_LAUNCH_PRIVATE_KEY=SEED,
    NOTEBOOK_ALLOWED_HOSTS=["hub.example.invalid"],
    S3_ENDPOINT_URL=None,
    S3_PUBLIC_ENDPOINT_URL=None,
    S3_REGION="us-east-1",
)
class NotebookLaunchTests(PlatformCase):
    def setUp(self):
        super().setUp()
        self.course.lab_url = HUB
        self.course.save()
        NotebookAccess.objects.create(enrollment=Enrollment.objects.get(student=self.student), confirmed=True)

    def start(self, user=None, **body):
        api = APIClient()
        api.force_authenticate(user or self.student)
        return api.post(f"/api/v1/courses/{self.course.pk}/notebook/launch/", body, format="json")

    def claims(self, response):
        return jwt.decode(response.data["token"], public_key(), algorithms=["EdDSA"], audience="https://hub.example.invalid")

    def hub(self, token, path=""):
        return APIClient().get(f"/api/v1/notebook-hub/materials/{path}", HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_student_gets_short_lived_token_for_own_team(self):
        r = self.start()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["url"], "https://hub.example.invalid/jupyterhub/hub/databrix/launch")
        c = self.claims(r)
        self.assertEqual((c["sub"], c["role"], c["team"]), ("student", "student", self.group.pk))
        self.assertEqual(c["workspace"], f"team-{self.course.pk}-{self.group.pk}")
        self.assertLessEqual(c["exp"] - c["iat"], 120)
        self.assertNotIn(r.data["token"], r.data["url"])

    def test_team_choice_is_staff_only(self):
        other = Group.objects.create(course=self.course)
        self.assertEqual(self.start(team=other.pk).status_code, 403)
        c = self.claims(self.start(self.teacher, team=other.pk))
        self.assertEqual((c["workspace"], c["role"]), (f"team-{self.course.pk}-{other.pk}", "staff"))
        self.assertEqual(self.start(self.stranger, team=other.pk).status_code, 403)

    def test_enrollment_grants_access_unless_an_instructor_blocks_it(self):
        NotebookAccess.objects.all().delete()  # nobody ever decided: enrolled is enough with signed launch
        self.assertEqual(self.start().status_code, 200)
        self.assertIn("token", self.start().data)
        teacher = APIClient()
        teacher.force_authenticate(self.teacher)
        listed = teacher.get(f"/api/v1/courses/{self.course.pk}/students/").json()
        self.assertTrue(next(r for r in listed if r["student_id"] == self.student.pk)["notebook_access__confirmed"])
        teacher.post(
            f"/api/v1/courses/{self.course.pk}/notebook-access/",
            {"user_id": self.student.pk, "confirmed": False},
            format="json",
        )
        self.assertEqual(self.start().data, {"status": "pending", "url": None})  # explicit block wins
        NotebookAccess.objects.all().delete()
        with override_settings(NOTEBOOK_LAUNCH_PRIVATE_KEY=""):  # plain link: DHBW creates accounts by hand
            self.assertEqual(self.start().data, {"status": "pending", "url": None})

    def test_gates_and_plain_link_fallback_are_unchanged(self):
        NotebookAccess.objects.filter(enrollment__student=self.student).update(confirmed=False)
        self.assertEqual(self.start().data, {"status": "pending", "url": None})
        NotebookAccess.objects.update(confirmed=True)
        with override_settings(NOTEBOOK_LAUNCH_PRIVATE_KEY=""):
            self.assertEqual(self.start().data, {"status": "ready", "url": HUB})

    def test_materials_need_a_valid_token(self):
        self.assertEqual(APIClient().get("/api/v1/notebook-hub/materials/").status_code, 401)
        foreign = Ed25519PrivateKey.generate()
        now = int(time.time())
        forged = jwt.encode(
            {"iss": "http://localhost:8080", "sub": "x", "course": {"id": self.course.pk}, "workspace": "x",
             "iat": now, "exp": now + 60}, foreign, algorithm="EdDSA")
        self.assertEqual(self.hub(forged).status_code, 401)
        token = self.start().data["token"]
        expired = jwt.encode({**self.claims(self.start()), "exp": now - 1}, self.private(), algorithm="EdDSA")
        self.assertEqual(self.hub(expired).status_code, 401)
        self.assertEqual(self.hub(token).status_code, 200)

    def private(self):
        return Ed25519PrivateKey.from_private_bytes(base64.b64decode(SEED))

    def storage_with(self, body=b"a,b\n1,2\n"):
        mock = mock_aws()
        mock.start()
        self.addCleanup(mock.stop)
        client("course").create_bucket(Bucket=bucket("course"))
        client("course").put_object(Bucket=bucket("course"), Key="accepted/file", Body=body)

    def asset(self, name, **extra):
        fields = {"category": "course", "course": self.course, "lesson": self.lesson, "status": "accepted",
                  "owner": self.teacher, "name": name, "object_key": "accepted/file", "size": 8}
        return Asset.objects.create(**{**fields, **extra})

    def test_manifest_is_the_current_exercise_flat_without_media(self):
        self.storage_with()
        starter = self.asset("starter.ipynb")
        data = self.asset("data.csv")
        self.asset("intro.mp4")
        self.asset("diagram.png")
        self.asset("muster.ipynb", category="assessment")
        self.asset("pending.csv", status="pending")
        other = Course.objects.create(title="Other", instructor=self.teacher)
        foreign = self.asset("foreign.csv", course=other)
        token = self.start().data["token"]
        manifest = self.hub(token).data
        self.assertEqual(manifest["exercise"]["id"], self.exercise.pk)
        self.assertEqual([f["path"] for f in manifest["files"]], ["starter.ipynb", "data.csv"])
        self.assertEqual([f["path"] for f in manifest["files"] if f["open"]], ["starter.ipynb"])
        r = self.hub(token, f"{data.pk}/")
        self.assertEqual(b"".join(r.streaming_content), b"a,b\n1,2\n")
        self.assertEqual(self.hub(token, f"{foreign.pk}/").status_code, 404)
        self.assertEqual(self.hub(token, f"{starter.pk}/").status_code, 200)

    def test_next_exercise_after_an_accepted_team_submission(self):
        from course.models import Exercise, Lesson, Submission

        self.storage_with()
        self.asset("starter.ipynb")
        second = Lesson.objects.create(module=self.module, title="Second", order=1, lesson_type="exercise")
        second_exercise = Exercise.objects.create(lesson=second, exercise_type="jupyter")
        self.asset("starter.ipynb", lesson=second)
        self.asset("helper.py", lesson=second)
        first = self.hub(self.start().data["token"]).data
        self.assertEqual(first["exercise"]["id"], self.exercise.pk)
        Submission.objects.create(exercise=self.exercise, student=self.student, group=self.group, status="pending")
        self.assertEqual(self.hub(self.start().data["token"]).data["exercise"]["id"], self.exercise.pk)
        Submission.objects.create(exercise=self.exercise, student=self.student, group=self.group, status="accepted")
        nxt = self.hub(self.start().data["token"]).data
        self.assertEqual(nxt["exercise"]["id"], second_exercise.pk)
        self.assertEqual([f["path"] for f in nxt["files"]], ["starter.ipynb", "helper.py"])

    def test_unsafe_titles_become_single_path_segments(self):
        from course.integrations.notebooks.hub_api import safe_segment

        self.assertEqual(safe_segment("../a/b\\c"), "abc")
        self.assertEqual(safe_segment("..."), "untitled")


class LocalEmbedTests(PlatformCase):
    def test_http_lab_only_on_the_own_origin_outside_production(self):
        from course.integrations.notebooks.launch import launch

        for url, env, ok in (
            ("http://localhost:8080/jupyterhub/", "development", True),
            ("http://localhost:8080/jupyterhub/", "production", False),
            ("http://evil.example/jupyterhub/", "development", False),
        ):
            self.course.lab_url = url
            self.course.save()
            with override_settings(ENVIRONMENT=env, PUBLIC_ORIGIN="http://localhost:8080", NOTEBOOK_ALLOWED_HOSTS=[]):
                if ok:
                    self.assertEqual(launch(self.teacher, self.course)["status"], "ready")
                else:
                    with self.assertRaises(Exception):
                        launch(self.teacher, self.course)
