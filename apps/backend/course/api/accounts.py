import hmac
import os
import secrets
from datetime import timedelta
from urllib.parse import urlencode
from django.conf import settings
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.authentication import SessionAuthentication
from drf_spectacular.utils import extend_schema
from . import contracts
from allauth.account.models import EmailAddress
from course.models import Invitation, CourseStaff, Enrollment, Identity
from course.policies.access import require
from course.services.submissions import queue_job
from course.services import mail


def profile(user):
    return {
        "id": user.pk,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_admin": user.is_superuser,
        "is_instructor": user.is_instructor,
        "language": user.language,
        "can_review_registrations": reviews_registrations(user),
    }


def reviews_registrations(user):
    """Administrators always; instructors only after an administrator granted it."""
    return bool(
        user.is_authenticated
        and user.is_active
        and (user.is_superuser or (user.is_instructor and user.can_review_registrations))
    )


def _student_account(u):
    return not u.is_superuser and not u.is_instructor


def _reviewers():
    User = get_user_model()
    return User.objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(is_instructor=True, can_review_registrations=True)
    )


@ensure_csrf_cookie
@extend_schema(request=None, responses=contracts.Session)
@api_view(["GET"])
@permission_classes([AllowAny])
def session(request):
    return Response(
        {
            "user": profile(request.user) if request.user.is_authenticated else None,
            "sso_enabled": settings.SSO_ENABLED,
        }
    )


@csrf_protect
@extend_schema(methods=["POST"], request=contracts.Login, responses=contracts.User)
@extend_schema(methods=["PATCH"], request=contracts.Profile, responses=contracts.User)
@extend_schema(methods=["DELETE"], request=None, responses=contracts.Message)
@api_view(["POST", "DELETE", "PATCH"])
@permission_classes([AllowAny])
def session_change(request):
    SessionAuthentication().enforce_csrf(request)
    if request.method == "POST":
        user = (
            get_user_model()
            .objects.filter(email__iexact=request.data.get("email", ""))
            .first()
        )
        valid = authenticate(
            request,
            username=user.username if user else "unknown_" + secrets.token_hex(16),
            password=request.data.get("password", ""),
        )
        # Specific reasons only for someone who knows the password; everyone else gets the generic answer.
        knows_password = user is not None and user.check_password(request.data.get("password", ""))
        if knows_password and user.approval_pending:
            return Response(
                {"detail": "Your registration is waiting for administrator approval", "code": "approval_pending"},
                status=403,
            )
        if (
            valid
            and valid.is_active
            and not EmailAddress.objects.filter(
                user=valid, verified=True, email__iexact=valid.email
            ).exists()
        ):
            return Response(
                {
                    "detail": "Confirm your email address first: open the link in the email we sent you",
                    "code": "email_unconfirmed",
                },
                status=403,
            )
        if (
            not valid
            or not valid.is_active
            or not EmailAddress.objects.filter(
                user=valid, verified=True, email__iexact=valid.email
            ).exists()
        ):
            return Response(
                {"detail": "Invalid credentials or email not verified"}, status=400
            )
        login(request, valid, backend="django.contrib.auth.backends.ModelBackend")
        _remember_language(valid, request)
        return Response(profile(valid))
    require(request.user.is_authenticated)
    if request.method == "DELETE":
        logout(request)
        return Response({"status": "signed_out"})
    for key in ("first_name", "last_name"):
        if key in request.data:
            setattr(request.user, key, str(request.data[key])[:100])
    if request.data.get("language") in mail.LANGUAGES:
        request.user.language = request.data["language"]
    request.user.save(update_fields=["first_name", "last_name", "language"])
    return Response(profile(request.user))


@extend_schema(
    methods=["POST"],
    request=contracts.InvitationRequest,
    responses={201: contracts.InvitationCreated},
)
@extend_schema(methods=["GET"], responses=contracts.InvitationRecord(many=True))
@api_view(["GET", "POST"])
def invitations(request):
    require(request.user.is_superuser)
    if request.method == "GET":
        return Response(
            list(
                Invitation.objects.values(
                    "id", "email", "course_id", "role", "expires_at", "consumed_at"
                )
            )
        )
    from django.core.validators import validate_email

    email = str(request.data.get("email", "")).strip().lower()
    validate_email(email)
    role = request.data.get("role", "student")
    if role not in ("student", "instructor"):
        raise ValidationError("Invalid invitation role")
    inv = Invitation.objects.create(
        email=email,
        course_id=request.data.get("course") or None,
        role=role,
        expires_at=timezone.now() + timedelta(days=7),
    )
    path = f"account/invitation?token={inv.token}"
    queue_job(  # the invitee has no language yet: offer both
        "email",
        {
            "subject": "Databrix: Einladung / invitation",
            "body": f"Einladung annehmen: {mail.link('de', path)}\n\nAccept your invitation: {mail.link('en', path)}",
            "recipients": [email],
        },
    )
    return Response({"id": inv.pk, "status": "queued"}, status=201)


@csrf_protect
@extend_schema(
    request=contracts.InvitationAccept, responses=contracts.InvitationAccepted
)
@api_view(["POST"])
@permission_classes([AllowAny])
@transaction.atomic
def accept_invitation(request):
    SessionAuthentication().enforce_csrf(request)
    inv = get_object_or_404(
        Invitation.objects.select_for_update(), token=request.data.get("token")
    )
    if inv.consumed_at or inv.expires_at < timezone.now():
        raise ValidationError("Invitation expired or already used")
    User = get_user_model()
    existing = User.objects.filter(email__iexact=inv.email).first()
    if existing:
        require(
            request.user.is_authenticated and request.user.pk == existing.pk,
            "Sign in to the existing account before accepting",
        )
        user = existing
    else:
        first = str(request.data.get("first_name", "")).strip()
        last = str(request.data.get("last_name", "")).strip()
        if not first or not last:
            raise ValidationError("First and last name are required")
        password = request.data.get("password", "")
        validate_password(password)
        user = User.objects.create_user(
            email=inv.email,
            username="local_" + secrets.token_hex(12),
            first_name=first,
            last_name=last,
            password=password,
            is_instructor=inv.role == "instructor",
            language=mail.language_of(request),
        )
        EmailAddress.objects.create(
            user=user, email=inv.email, primary=True, verified=False
        )
        _send_verification(user)
    if inv.role == "instructor":
        user.is_instructor = True
        user.save(update_fields=["is_instructor"])
    if inv.course_id:
        if inv.role == "instructor":
            CourseStaff.objects.get_or_create(
                course=inv.course, user=user, defaults={"role": "instructor"}
            )
        else:
            Enrollment.objects.get_or_create(course=inv.course, student=user)
    inv.consumed_at = timezone.now()
    inv.save(update_fields=["consumed_at"])
    return Response({"status": "accepted", "verification_required": not existing})


def _send_verification(user):
    token = signing.dumps({"user": user.pk, "email": user.email}, salt="databrix-email")
    mail.send("verify", user.language, [user.email], f"account/verify-email?key={token}")


def _remember_language(user, request):
    """Store the UI language only when the client states it (login, language switch)."""
    language = request.data.get("locale")
    if language in mail.LANGUAGES and language != user.language:
        user.language = language
        user.save(update_fields=["language"])


class RegisterThrottle(ScopedRateThrottle):
    scope = "register"


@csrf_protect
@extend_schema(request=contracts.Register, responses={202: contracts.Message})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def register(request):
    """Self-registration: a pending, inactive student account that an administrator must accept."""
    SessionAuthentication().enforce_csrf(request)
    body = contracts.Register(data=request.data)
    body.is_valid(raise_exception=True)
    data = body.validated_data
    email = data["email"].strip().lower()
    User = get_user_model()
    answer = Response(
        {"status": "Registration received. Verify your email; an administrator will review it."},
        status=202,
    )
    existing = User.objects.filter(email__iexact=email).first()
    if existing is not None:
        # Same answer either way: never reveal which addresses have accounts. A still-pending registration
        # gets its confirmation link again (only to that address), so a lost email is not a dead end.
        if existing.approval_pending and not EmailAddress.objects.filter(
            user=existing, verified=True
        ).exists():
            _send_verification(existing)
        return answer
    first, last = data["first_name"].strip(), data["last_name"].strip()
    if not first or not last:
        raise ValidationError("First and last name are required")
    validate_password(data["password"], User(email=email, first_name=first, last_name=last))
    with transaction.atomic():
        user = User.objects.create_user(
            email=email,
            username="local_" + secrets.token_hex(12),
            first_name=first,
            last_name=last,
            password=data["password"],
            is_active=False,
            approval_pending=True,
            language=mail.language_of(request),
        )
        EmailAddress.objects.create(user=user, email=email, primary=True, verified=False)
    _send_verification(user)
    for language in mail.LANGUAGES:  # admins + authorised instructors, one email per language
        reviewers = list(_reviewers().filter(language=language).values_list("email", flat=True))
        if reviewers:
            mail.send(
                "review", language, reviewers, "registrations",
                name=f"{user.first_name} {user.last_name}", email=user.email,
            )
    return answer


@csrf_protect
@extend_schema(request=contracts.Key, responses=contracts.Verified)
@api_view(["POST"])
@permission_classes([AllowAny])
def verify_email(request):
    SessionAuthentication().enforce_csrf(request)
    try:
        data = signing.loads(
            request.data.get("key", ""), salt="databrix-email", max_age=172800
        )
    except signing.BadSignature:
        raise ValidationError("Invalid or expired verification link")
    address = get_object_or_404(EmailAddress, user_id=data["user"], email=data["email"])
    address.verified = True
    address.save(update_fields=["verified"])
    # The signed link already carries this address; returning it lets the page prefill the sign-in form.
    return Response(
        {"status": "verified", "email": address.email, "approval_pending": address.user.approval_pending}
    )


@csrf_protect
@extend_schema(request=contracts.Reset, responses=contracts.Message)
@api_view(["POST"])
@permission_classes([AllowAny])
def password_reset(request):
    SessionAuthentication().enforce_csrf(request)
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.http import urlsafe_base64_encode
    from django.utils.encoding import force_bytes

    user = (
        get_user_model()
        .objects.filter(email__iexact=request.data.get("email", ""), is_active=True)
        .first()
    )
    if user and user.has_usable_password():
        key = (
            urlsafe_base64_encode(force_bytes(user.pk))
            + "-"
            + default_token_generator.make_token(user)
        )
        mail.send("reset", user.language, [user.email], f"account/reset-password?key={key}")
    return Response({"status": "If an account exists, instructions will be sent"})


@csrf_protect
@extend_schema(request=contracts.ResetConfirm, responses=contracts.Message)
@api_view(["POST"])
@permission_classes([AllowAny])
def password_reset_confirm(request):
    SessionAuthentication().enforce_csrf(request)
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.http import urlsafe_base64_decode

    try:
        uid, ts, signature = str(request.data.get("key", "")).split("-", 2)
        user = get_user_model().objects.get(pk=int(urlsafe_base64_decode(uid)))
    except Exception:
        raise ValidationError("Invalid reset link")
    if not default_token_generator.check_token(user, ts + "-" + signature):
        raise ValidationError("Expired reset link")
    validate_password(request.data.get("password", ""), user)
    user.set_password(request.data["password"])
    user.save(update_fields=["password"])
    return Response({"status": "password_updated"})


def _users(request, pk=None):
    """Administrators manage every account; authorised instructors only student accounts, never roles."""
    admin = request.user.is_superuser
    require(admin or reviews_registrations(request.user))
    User = get_user_model()
    if request.method == "GET":
        accounts = User.objects.order_by("-approval_pending", "id")
        if not admin:
            accounts = accounts.filter(is_superuser=False, is_instructor=False)
        verified = set(
            EmailAddress.objects.filter(verified=True).values_list("user_id", flat=True)
        )
        return Response(
            [
                profile(u)
                | {
                    "is_active": u.is_active,
                    "approval_pending": u.approval_pending,
                    "email_verified": u.pk in verified,
                }
                for u in accounts
            ]
        )
    u = get_object_or_404(User, pk=pk)
    require(u.pk != request.user.pk, "Use another administrator for self changes")
    require(admin or (_student_account(u) and request.method != "PATCH"))
    if request.method == "POST":  # accept a registration or reactivate a deactivated account
        require(not u.is_active, "Account is already active")
        was_pending = u.approval_pending
        u.approval_pending, u.is_active = False, True
        u.save(update_fields=["approval_pending", "is_active"])
        mail.send("accepted" if was_pending else "reactivated", u.language, [u.email], "login")
        return Response(profile(u))
    if request.method == "DELETE" and not u.is_active:
        return _delete_permanently(u)
    if request.method == "DELETE":
        u.is_active = False
        u.save(update_fields=["is_active"])
        return Response({"status": "deactivated; academic history retained"})
    if "can_review_registrations" in request.data:
        granted = request.data["can_review_registrations"] is True
        require(not granted or u.is_instructor, "Only instructors can review registrations")
        u.can_review_registrations = granted
        u.save(update_fields=["can_review_registrations"])
        return Response(profile(u))
    role = request.data.get("role")
    if role not in ("student", "instructor", "admin"):
        raise ValidationError("Invalid role")
    u.is_superuser = u.is_staff = role == "admin"
    u.is_instructor = role in ("instructor", "admin")
    u.is_student = role == "student"
    if role == "student":
        u.can_review_registrations = False  # the permission never outlives the instructor role
    u.save()
    return Response(profile(u))


def _academic_history(u):
    """Anything that must survive the person: learning, grading, teaching, support and file records."""
    from course.models import Asset, GradeRevision, Course, Module, Group

    return any(
        qs.exists()
        for qs in (
            u.enrollments.all(),
            u.submissions.all(),
            u.lesson_progress.all(),
            u.tickets.all(),
            u.teaching_memberships.all(),
            Course.objects.filter(instructor=u),
            Module.objects.filter(instructor=u),
            Group.objects.filter(members=u),
            Asset.objects.filter(owner=u),
            GradeRevision.objects.filter(grader=u),
        )
    )


def _delete_permanently(u):
    """Only inactive accounts without academic history; everyone else stays deactivated."""
    from django.db.models import ProtectedError

    if _academic_history(u):
        return Response(
            {"detail": "This account has course, grade or support history; it stays deactivated"},
            status=409,
        )
    try:
        with transaction.atomic():
            Identity.objects.filter(user=u).delete()
            EmailAddress.objects.filter(user=u).delete()
            u.delete()
    except ProtectedError:
        return Response({"detail": "This account is still referenced and stays deactivated"}, status=409)
    return Response({"status": "deleted"})


def _legacy_sso_account(user, email):
    """True only for accounts the previous Shibboleth integration created; never for password accounts."""
    return (
        bool(settings.SSO_EMAIL_DOMAINS)
        and email.rsplit("@", 1)[-1] in settings.SSO_EMAIL_DOMAINS
        and (not user.password or not user.has_usable_password())
        and not Identity.objects.filter(user=user).exists()
    )


SSO_STATE_COOKIE = "databrix_sso_state"


@require_GET
def sso_start(request):
    if not settings.SSO_ENABLED:
        return JsonResponse(
            {"detail": "Institutional SSO is not configured"}, status=503
        )
    nonce = secrets.token_urlsafe(32)
    target = (
        settings.PUBLIC_ORIGIN
        + "/auth/institutional/callback/?"
        + urlencode({"state": nonce})
    )
    response = HttpResponseRedirect(
        settings.SSO_LOGIN_URL + "?" + urlencode({"target": target})
    )
    # A dedicated signed one-time cookie (not the session) binds the browser to this login attempt.
    # SameSite=None keeps it valid after the IdP's cross-site POST, whatever a browser does with Lax there.
    response.set_cookie(
        SSO_STATE_COOKIE,
        signing.dumps(nonce, salt=SSO_STATE_COOKIE),
        max_age=600,
        path="/auth/institutional/",
        secure=True,
        httponly=True,
        samesite="None",
    )
    return response


@require_GET
def sso_callback(request):
    secret = os.environ.get("SSO_GATEWAY_SECRET", "")
    try:
        nonce = signing.loads(request.COOKIES.get(SSO_STATE_COOKIE, ""), salt=SSO_STATE_COOKIE, max_age=600)
    except signing.BadSignature:
        nonce = ""
    if (
        not settings.SSO_ENABLED
        or not secret
        or not hmac.compare_digest(
            secret, request.headers.get("X-Databrix-Sso-Secret", "")
        )
        or not nonce
        or not hmac.compare_digest(nonce, request.GET.get("state", ""))
    ):
        return JsonResponse({"detail": "Untrusted SSO callback"}, status=403)
    issuer = request.headers.get("X-Databrix-Sso-Issuer", "")
    subject = request.headers.get("X-Databrix-Sso-Subject", "")
    email = request.headers.get("X-Databrix-Sso-Email", "").lower()
    if not issuer or not subject or not email:
        return JsonResponse(
            {"detail": "Missing verified identity attributes"}, status=400
        )
    domains = settings.SSO_EMAIL_DOMAINS
    if domains and email.rsplit("@", 1)[-1] not in domains:
        return JsonResponse(
            {"detail": "Only " + ", ".join("@" + d for d in domains) + " accounts can sign in here"},
            status=403,
        )
    identity = Identity.objects.filter(issuer=issuer, subject=subject).first()
    existing = get_user_model().objects.filter(email__iexact=email).first()
    if identity:
        user = identity.user
    elif request.user.is_authenticated:
        user = request.user
        Identity.objects.create(issuer=issuer, subject=subject, user=user)
    elif existing is not None and _legacy_sso_account(existing, email):
        # Accounts the old Shibboleth login created (institutional address, never a password) link once.
        user = existing
        Identity.objects.create(issuer=issuer, subject=subject, user=user)
    elif existing is not None:
        return JsonResponse(
            {
                "detail": "Sign in to link the existing account or contact an administrator"
            },
            status=409,
        )
    else:
        if not request.headers.get(
            "X-Databrix-Sso-First-Name"
        ) or not request.headers.get("X-Databrix-Sso-Last-Name"):
            return JsonResponse(
                {
                    "detail": "Verified first and last names are required for a new account"
                },
                status=400,
            )
        from django.core.validators import validate_email

        try:
            validate_email(email)
        except ValidationError:
            return JsonResponse(
                {"detail": "Invalid verified email attribute"}, status=400
            )
        with transaction.atomic():
            user = get_user_model().objects.create_user(
                username="sso_" + secrets.token_hex(12),
                email=email,
                language=mail.language_of(request),
                first_name=request.headers.get("X-Databrix-Sso-First-Name", ""),
                last_name=request.headers.get("X-Databrix-Sso-Last-Name", ""),
            )
            Identity.objects.create(issuer=issuer, subject=subject, user=user)
            EmailAddress.objects.create(
                user=user, email=email, verified=True, primary=True
            )
    if not user.is_active:
        return JsonResponse({"detail": "Inactive account"}, status=403)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    # Absolute: the callback reaches Django through the SSO gateway, not the public host.
    response = HttpResponseRedirect(mail.link(user.language, ""))
    response.delete_cookie(SSO_STATE_COOKIE, path="/auth/institutional/", samesite="None")
    return response


@extend_schema(responses=contracts.User(many=True))
@api_view(["GET"])
def users_list(request):
    return _users(request)


@extend_schema(methods=["PATCH"], request=contracts.UserChange, responses=contracts.User)
@extend_schema(methods=["DELETE"], request=None, responses=contracts.Message)
@extend_schema(methods=["POST"], request=None, responses=contracts.User)
@api_view(["PATCH", "DELETE", "POST"])
def user_detail(request, pk):
    return _users(request, pk)


@extend_schema(request=contracts.AdminAnnouncement, responses=contracts.Message)
@api_view(["POST"])
def admin_announcement(request):
    require(request.user.is_superuser)
    body = contracts.AdminAnnouncement(data=request.data)
    body.is_valid(raise_exception=True)
    data = body.validated_data
    users = get_user_model().objects.filter(is_active=True)
    if data["recipients"] == "students":
        users = users.filter(is_student=True)
    elif data["recipients"] == "instructors":
        users = users.filter(is_instructor=True)
    elif data["recipients"] == "selected":
        users = users.filter(pk__in=data.get("selected_users", []))
    for email in users.values_list("email", flat=True):
        queue_job(
            "email",
            {"subject": data["subject"], "body": data["body"], "recipients": [email]},
        )
    return Response({"status": "queued"}, status=202)
