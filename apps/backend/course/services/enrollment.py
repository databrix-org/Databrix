import hmac
from django.core.exceptions import ValidationError
from django.db import transaction
from course.models import Enrollment, Group, TeamMembership
from course.policies.access import require


@transaction.atomic
def enroll(user, course, key=""):
    require(course.is_published)
    if course.enrollment_key and not hmac.compare_digest(course.enrollment_key, key):
        raise ValidationError("Invalid enrollment key")
    return Enrollment.objects.get_or_create(student=user, course=course)[0]


def _require_open(group, staff):
    if group.course.teams_locked and not staff:
        raise ValidationError("Teams are locked for this course")


def _submitted(group):
    return group.submission_snapshots.filter(status="accepted").exists()


def _release_solo(user, course):
    """Someone working alone who now joins a team gives up the one-person team (until it has submitted)."""
    solo = Group.objects.filter(course=course, members=user, solo=True).first()
    if solo is None:
        return
    if _submitted(solo):
        raise ValidationError("You already submitted alone; ask your instructor to change teams")
    TeamMembership.objects.filter(enrollment__student=user, group=solo).delete()
    solo.members.remove(user)
    if not solo.submission_snapshots.exists():
        solo.delete()


@transaction.atomic
def join(user, group, staff=False):
    group = Group.objects.select_for_update().select_related("course").get(pk=group.pk)
    if group.solo:
        raise ValidationError("This student works alone; the team cannot be joined")
    _require_open(group, staff)
    _release_solo(user, group.course)
    enrollment = (
        Enrollment.objects.select_for_update()
        .filter(student=user, course=group.course)
        .first()
    )
    require(enrollment is not None, "Enroll in the course first")
    if TeamMembership.objects.filter(enrollment=enrollment).exists():
        raise ValidationError("Already in a team")
    if group.members.count() >= group.course.max_members:
        raise ValidationError("Team is full")
    TeamMembership.objects.create(enrollment=enrollment, group=group)
    group.members.add(user)
    return group


@transaction.atomic
def leave(user, group, staff=False):
    group = Group.objects.select_for_update().select_related("course").get(pk=group.pk)
    _require_open(group, staff)
    TeamMembership.objects.filter(enrollment__student=user, group=group).delete()
    group.members.remove(user)
    # A team students opened and abandoned disappears; teams with history or staff settings stay.
    if not staff and not group.members.exists() and not group.lab_url and not group.submission_snapshots.exists():
        group.delete()


@transaction.atomic
def create_team(user, course, name=""):
    """Lobby: an enrolled student without a team opens a new team and is its first member."""
    course = type(course).objects.select_for_update().get(pk=course.pk)
    if course.teams_locked:
        raise ValidationError("Teams are locked for this course")
    _release_solo(user, course)
    group = Group.objects.create(course=course, name=name.strip()[:60])
    return join(user, group)


@transaction.atomic
def work_alone(user, course):
    """The student works alone: a closed team of one (own workspace and submissions), changeable later."""
    course = type(course).objects.select_for_update().get(pk=course.pk)
    require(Enrollment.objects.filter(student=user, course=course).exists(), "Enroll in the course first")
    current = Group.objects.filter(course=course, members=user).first()
    if current is not None and current.solo:
        return current
    if current is not None:
        if _submitted(current):
            raise ValidationError("Your team already submitted; ask your instructor to change teams")
        leave(user, current)  # refused while teams are locked
    group = Group.objects.create(course=course, solo=True)
    TeamMembership.objects.create(
        enrollment=Enrollment.objects.get(student=user, course=course), group=group
    )
    group.members.add(user)
    return group


@transaction.atomic
def move(user, group):
    """Staff allocation: put a student into a team, leaving any previous team of the course."""
    current = Group.objects.filter(course=group.course, members=user).exclude(pk=group.pk).first()
    if current is not None:
        leave(user, current, staff=True)
    if not group.members.filter(pk=user.pk).exists():
        join(user, group, staff=True)
    return group
