"""Notebook lab destination and signed one-click Hub launches.

Databrix only decides *who* may open *which* workspace. The Hub (DHBW or the local sandbox) verifies the
signed token with the public key, provisions the workspace and pulls read-only materials itself.
Databrix never writes into workspaces and never reads the Hub database.
"""

import base64
import time
import uuid
from urllib.parse import urlparse

import jwt
from course.models import Enrollment, Group, NotebookAccess
from course.policies.access import is_staff, learns, manages, require
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.conf import settings
from django.core.exceptions import ValidationError

ALGORITHM = "EdDSA"
SUBMIT_AUDIENCE = "databrix-submit"
SUBMIT_TTL = 12 * 3600  # one working session; the next launch issues a fresh one


def _private_key():
    seed = settings.NOTEBOOK_LAUNCH_PRIVATE_KEY
    return Ed25519PrivateKey.from_private_bytes(base64.b64decode(seed)) if seed else None


def public_key():
    key = _private_key()
    return key.public_key() if key else None


def workspace_name(course, group, user):
    """Hub username of the server to open: one shared server per team, otherwise the user's own."""
    return f"team-{course.pk}-{group.pk}" if group else hub_username(user)


def hub_username(user):
    name = user.username.lower()
    return f"u-{name}" if name.startswith("team-") else name  # personal names never collide with teams


def automatic_access():
    """With signed launches the Hub creates accounts and workspaces itself, so enrollment is enough.

    Without a launch key the lab is a plain link to a Hub whose accounts DHBW creates by hand; only then
    must an operator confirm each enrollment after setting the account up.
    """
    return bool(settings.NOTEBOOK_LAUNCH_PRIVATE_KEY)


def has_access(confirmed):
    """Effective access from a NotebookAccess value: None means "never decided", False is an explicit block."""
    return confirmed is True or (confirmed is None and automatic_access())


def launch(user, course, group=None):
    require(learns(user, course))
    if group is None:
        group = Group.objects.filter(course=course, members=user).first()
    enrollment = Enrollment.objects.filter(course=course, student=user).first()
    decision = (
        NotebookAccess.objects.filter(enrollment=enrollment).values_list("confirmed", flat=True).first()
        if enrollment
        else None
    )
    confirmed = is_staff(user, course) or (enrollment is not None and has_access(decision))
    url = (group.lab_url if group else "") or course.lab_url
    if not url and course.domain_name:
        suffix = f"group_{group.pk}" if group else user.username
        url = f"https://{course.domain_name}/jupyterhub/hub/user/{suffix}/lab"
    if not confirmed:
        return {"status": "pending", "url": None}
    if not is_staff(user, course):  # guided start: intro video, then alone or team, then the lab
        if course.intro_video_id and enrollment.intro_watched_at is None:
            return {"status": "intro", "url": None}
        if group is None:
            return {"status": "choose", "url": None}
    if not url:
        return {"status": "unconfigured", "url": None}
    parsed = urlparse(url)
    # Local development may embed the sandbox Hub under the platform's own http origin (same-origin frame).
    own_local = (
        settings.ENVIRONMENT != "production"
        and parsed.scheme == "http"
        and parsed.netloc == urlparse(settings.PUBLIC_ORIGIN).netloc
    )
    if (
        (parsed.scheme != "https" and not own_local)
        or parsed.username
        or parsed.password
        or (parsed.hostname not in settings.NOTEBOOK_ALLOWED_HOSTS and not own_local)
    ):
        raise ValidationError(
            "Notebook destination must use HTTPS and an operator-approved host"
        )
    return {"status": "ready", "url": url}


def issue_launch(user, course, team_id=None):
    """Like launch(), plus a short-lived signed token when a launch key is configured.

    Students always open their own team. Course managers may name any team of the course.
    """
    group = None
    if team_id is not None:
        require(manages(user, course))
        group = Group.objects.filter(course=course, pk=team_id).first()
        if group is None:
            raise ValidationError("Team not found in this course")
    result = launch(user, course, group)
    key = _private_key()
    if result["status"] != "ready" or key is None:
        return result
    if group is None and not is_staff(user, course):
        group = Group.objects.filter(course=course, members=user).first()
    parsed = urlparse(result["url"])
    path = parsed.path.split("/hub/")[0].rstrip("/") + "/"  # Hub base path, e.g. /jupyterhub/
    origin = f"{parsed.scheme}://{parsed.netloc}"
    now = int(time.time())
    claims = {
        "iss": settings.PUBLIC_ORIGIN,
        "aud": origin,
        "sub": hub_username(user),
        "uid": user.pk,  # Databrix account (sub is the Hub name, which may be prefixed)
        "name": f"{user.first_name} {user.last_name}".strip() or user.username,
        "course": {"id": course.pk, "title": course.title},
        "workspace": workspace_name(course, group, user),
        "team": group.pk if group else None,
        "role": "staff" if is_staff(user, course) else "student",
        "iat": now,
        "exp": now + settings.NOTEBOOK_LAUNCH_TTL,
        "jti": uuid.uuid4().hex,
        # Lets the workspace hand in notebooks for this person and team (Hub stores it per visiting user).
        "submit": jwt.encode(
            {
                "iss": settings.PUBLIC_ORIGIN,
                "aud": SUBMIT_AUDIENCE,
                "uid": user.pk,
                "course": course.pk,
                "team": group.pk if group else None,
                "iat": now,
                "exp": now + SUBMIT_TTL,
            },
            key,
            algorithm=ALGORITHM,
        ),
    }
    return {
        "status": "ready",
        "url": f"{origin}{path}hub/databrix/launch",
        "token": jwt.encode(claims, key, algorithm=ALGORITHM),
    }


def verify_launch(token):
    """Decode a launch token issued by this platform (used by the Hub's materials requests)."""
    key = public_key()
    if key is None:
        raise jwt.InvalidTokenError("Signed launches are not configured")
    return jwt.decode(
        token,
        key,
        algorithms=[ALGORITHM],
        issuer=settings.PUBLIC_ORIGIN,
        options={"require": ["exp", "iat", "sub", "course", "workspace"], "verify_aud": False},
    )


def verify_submit(token):
    """Claims of a workspace submit token; raises jwt.PyJWTError when invalid or expired."""
    key = public_key()
    if key is None:
        raise jwt.InvalidTokenError("Signed launches are not configured")
    return jwt.decode(
        token, key, algorithms=[ALGORITHM], audience=SUBMIT_AUDIENCE, issuer=settings.PUBLIC_ORIGIN,
        options={"require": ["exp", "iat", "uid", "course"]},
    )
