"""Read-only course materials for the notebook Hub, authorised by a signed launch token.

The Hub calls these right after a launch to fill the team workspace. No session, no presigned URLs:
bytes are streamed from private storage. Only the current exercise's notebooks, Python and data files are
delivered; videos, images and model solutions (assessment) are never part of the manifest.
"""

from pathlib import Path

import jwt
from django.contrib.auth import get_user_model
from course.integrations.notebooks.launch import verify_launch, verify_submit
from course.integrations.storage.client import bucket, client
from course.models import Asset, Course, Group, Submission
from django.http import Http404, StreamingHttpResponse
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.parsers import MultiPartParser
from course.services.mail import link
from course.services.submissions import submit_from_workspace
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView


def safe_segment(text):
    """One path segment without separators, control characters or leading dots."""
    cleaned = "".join(ch for ch in text if ch.isprintable() and ch not in "/\\:").strip().lstrip(".")
    return cleaned[:120] or "untitled"


# What belongs in a notebook workspace: notebooks, Python helpers and data. Never videos, images or slides.
WORKSPACE_TYPES = {".ipynb", ".py", ".csv", ".json", ".txt", ".xlsx", ".parquet", ".zip"}


def workspace_file(name):
    return Path(name).suffix.lower() in WORKSPACE_TYPES


def _course_files(course_id):
    return (
        Asset.objects.filter(course_id=course_id, category="course", status="accepted", lesson__isnull=False)
        .select_related("lesson")
        .order_by("lesson__module__order", "lesson__order", "created_at")
    )


def current_exercise(course_id, team_id=None, user=None):
    """The first notebook exercise (course order) the team, or a solo student, has not completed yet.

    Completed means an accepted submission. When everything is done, the last exercise stays current.
    """
    exercises = []
    for asset in _course_files(course_id):
        exercise = getattr(asset.lesson, "lesson_exercise", None)
        if exercise and asset.name.lower().endswith(".ipynb") and exercise not in exercises:
            exercises.append(exercise)
    if not exercises:
        return None
    done = Submission.objects.filter(exercise__in=exercises, status="accepted")
    done = done.filter(group_id=team_id) if team_id else done.filter(student=user) if user else done.none()
    finished = set(done.values_list("exercise_id", flat=True))
    return next((e for e in exercises if e.pk not in finished), exercises[-1])


def materials(course_id, team_id=None, user=None):
    """Workspace files of the current exercise as (exercise, [assets], asset to open).

    Only notebooks, Python and data; names are flat (the workspace has no lesson folders).
    The first file wins on a name clash. The notebook to open is a "starter*" notebook, else the first one.
    """
    exercise = current_exercise(course_id, team_id, user)
    if exercise is None:
        return None, [], None
    files, names = [], set()
    for asset in _course_files(course_id).filter(lesson_id=exercise.lesson_id):
        name = safe_segment(asset.name)
        if workspace_file(name) and name not in names:
            names.add(name)
            files.append(asset)
    notebooks = [a for a in files if a.name.lower().endswith(".ipynb")]
    opened = next((a for a in notebooks if a.name.lower().startswith("starter")), notebooks[0] if notebooks else None)
    return exercise, files, opened


class HubView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "notebook_hub"

    def get_authenticate_header(self, request):
        return 'Bearer realm="notebook-hub"'  # keeps 401 (DRF would turn it into 403 without a scheme)

    def claims(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise AuthenticationFailed("Launch token required")
        try:
            return verify_launch(header.removeprefix("Bearer ").strip())
        except jwt.PyJWTError:
            raise AuthenticationFailed("Invalid or expired launch token")


def _launch_scope(claims):
    """(course id, team id, user) of a verified launch token."""
    user = get_user_model().objects.filter(pk=claims.get("uid")).first()
    return claims["course"]["id"], claims.get("team"), user


class MaterialsManifest(HubView):
    def get(self, request):
        course_id, team_id, user = _launch_scope(self.claims(request))
        exercise, files, opened = materials(course_id, team_id, user)
        return Response(
            {
                "exercise": {"id": exercise.pk, "title": exercise.lesson.title} if exercise else None,
                "files": [
                    {
                        "id": str(a.pk),
                        "path": safe_segment(a.name),
                        "sha256": a.sha256,
                        "size": a.size,
                        "open": a is opened,
                    }
                    for a in files
                ],
            }
        )


class MaterialFile(HubView):
    def get(self, request, pk):
        course_id, team_id, user = _launch_scope(self.claims(request))
        _, files, _ = materials(course_id, team_id, user)
        asset = next((a for a in files if str(a.pk) == str(pk)), None)
        if asset is None:
            raise Http404
        body = client(asset.category).get_object(Bucket=bucket(asset.category), Key=asset.object_key)["Body"]
        response = StreamingHttpResponse(body.iter_chunks(1 << 16), content_type="application/octet-stream")
        response["Content-Length"] = str(asset.size)
        return response


class WorkspaceSubmission(APIView):
    """POST a notebook from the workspace (Hub submit extension) with the person's submit token.

    It is handed in for the current exercise of the token's team, through the normal submission checks.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "notebook_hub"
    parser_classes = [MultiPartParser]

    def get_authenticate_header(self, request):
        return 'Bearer realm="notebook-submit"'

    def post(self, request):
        header = request.headers.get("Authorization", "")
        try:
            claims = verify_submit(header.removeprefix("Bearer ").strip())
        except jwt.PyJWTError:
            raise AuthenticationFailed("Open the lab again from Databrix to hand in")
        user = get_object_or_404(get_user_model(), pk=claims["uid"], is_active=True)
        course = get_object_or_404(Course, pk=claims["course"])
        team = Group.objects.filter(course=course, members=user).first()
        if team is None or team.pk != claims.get("team"):
            raise ValidationError("Your team changed; open the lab again from Databrix")
        upload = request.FILES.get("file")
        if upload is None or not upload.name.lower().endswith(".ipynb"):
            raise ValidationError("Hand in a Jupyter notebook (.ipynb)")
        exercise = current_exercise(course.pk, team.pk, user)
        if exercise is None:
            raise ValidationError("This course has no notebook exercise")
        sub = submit_from_workspace(user, exercise, upload.name, upload.read())
        return Response(
            {
                "status": sub.status,
                "exercise": exercise.lesson.title,
                "url": link(user.language, f"submissions/{sub.pk}"),
            },
            status=201,
        )
