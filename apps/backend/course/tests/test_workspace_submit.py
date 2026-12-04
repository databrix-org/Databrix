import jwt
import nbformat
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from moto import mock_aws
from rest_framework.test import APIClient

from course.integrations.notebooks.launch import public_key
from course.integrations.storage.client import bucket, client
from course.models import Asset, Enrollment, Group, Job, Submission
from course.policies.access import sees_asset
from course.tasks import run_job

from .base import PlatformCase
from .test_notebook_launch import HUB, SEED


@override_settings(
    NOTEBOOK_LAUNCH_PRIVATE_KEY=SEED,
    NOTEBOOK_ALLOWED_HOSTS=["hub.example.invalid"],
    S3_ENDPOINT_URL=None,
    S3_PUBLIC_ENDPOINT_URL=None,
    S3_REGION="us-east-1",
)
class WorkspaceSubmitTests(PlatformCase):
    def setUp(self):
        super().setUp()
        mock = mock_aws()
        mock.start()
        self.addCleanup(mock.stop)
        for category in ("course", "notebooks", "assessment"):
            client(category).create_bucket(Bucket=bucket(category))
        self.course.lab_url = HUB
        self.course.save()
        Asset.objects.create(category="course", course=self.course, lesson=self.lesson, status="accepted",
                             owner=self.teacher, name="starter.ipynb", object_key="k", size=1)
        self.solution = Asset.objects.create(category="assessment", course=self.course, lesson=self.lesson,
                                             status="accepted", owner=self.teacher, name="reference.ipynb",
                                             object_key="r", size=1)
        self.notebook = nbformat.writes(nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell("1 + 1")]))

    def token(self, user=None):
        api = APIClient()
        api.force_authenticate(user or self.student)
        launch = api.post(f"/api/v1/courses/{self.course.pk}/notebook/launch/", {}, format="json").data
        claims = jwt.decode(launch["token"], public_key(), algorithms=["EdDSA"], audience="https://hub.example.invalid")
        return claims["submit"]

    def submit(self, token, name="starter.ipynb", body=None):
        upload = SimpleUploadedFile(name, (body or self.notebook).encode(), content_type="application/x-ipynb+json")
        return APIClient().post(
            "/api/v1/notebook-hub/submissions/", {"file": upload}, format="multipart",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )

    def test_hand_in_from_the_workspace_then_solution_unlocks(self):
        token = self.token()
        self.assertFalse(sees_asset(self.student, self.solution))
        r = self.submit(token)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.data["status"], "validating")
        self.assertIn("/de/submissions/", r.data["url"])
        sub = Submission.objects.get(student=self.student)
        self.assertEqual((sub.exercise_id, sub.group_id), (self.exercise.pk, self.group.pk))
        run_job(str(Job.objects.get(kind="submission").pk))
        sub.refresh_from_db()
        self.assertEqual(sub.status, "accepted")
        self.assertTrue(sees_asset(self.student, self.solution))  # final, so the model solution is shown
        self.assertFalse(sees_asset(self.other, self.solution))  # not for other students
        again = self.submit(token)
        self.assertEqual(again.status_code, 400)
        self.assertIn("Already submitted", str(again.content))
        initiate = APIClient()
        initiate.force_authenticate(self.student)
        r = initiate.post("/api/v1/submissions/initiate/", {
            "exercise_id": self.exercise.pk, "idempotency_key": "6f1d3c1e-1b2a-4c3d-9e8f-0a1b2c3d4e5f",
            "files": [{"name": "x.ipynb", "size": 10}]}, format="json")
        self.assertEqual(r.status_code, 400)  # the browser upload is final too

    def test_bad_token_team_change_and_non_notebooks_are_refused(self):
        self.assertEqual(self.submit("garbage").status_code, 401)
        token = self.token()
        self.assertEqual(self.submit(token, name="notes.txt").status_code, 400)
        Enrollment.objects.create(student=self.other, course=self.course)
        other_team = Group.objects.create(course=self.course)
        from course.services.enrollment import move

        move(self.student, other_team)
        r = self.submit(token)
        self.assertEqual(r.status_code, 400)
        self.assertIn("team changed", str(r.content))
        self.assertFalse(Submission.objects.exists())
