from django.contrib.auth import get_user_model
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from . import contracts
from course.models import (
    Course,
    Module,
    Lesson,
    Exercise,
    Group,
    Submission,
    Ticket,
    Asset,
    GradeRevision,
)
from course.policies.access import is_staff, manages
from course.services.content import clean_html


class CourseSerializer(serializers.ModelSerializer):
    enrollment_key = serializers.CharField(
        write_only=True, required=False, allow_blank=True, max_length=100
    )
    capabilities = serializers.SerializerMethodField()
    enrolled = serializers.SerializerMethodField()
    requires_key = serializers.SerializerMethodField()
    instructor_name = serializers.SerializerMethodField()
    lesson_count = serializers.SerializerMethodField()
    intro_watched = serializers.SerializerMethodField()
    work_mode = serializers.SerializerMethodField()
    intro_video = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.all(), allow_null=True, required=False
    )
    cover_image = serializers.PrimaryKeyRelatedField(
        queryset=Asset.objects.all(), allow_null=True, required=False
    )

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "instructor",
            "start_date",
            "end_date",
            "difficulty_level",
            "max_members",
            "teams_locked",
            "is_published",
            "frontend_enabled",
            "lab_url",
            "capabilities",
            "enrolled",
            "requires_key",
            "enrollment_key",
            "summary",
            "learning_outcomes",
            "duration_weeks",
            "weekly_hours",
            "pace",
            "intro_video",
            "cover_image",
            "instructor_name",
            "lesson_count",
            "intro_watched",
            "work_mode",
        ]
        read_only_fields = ["instructor"]

    def get_requires_key(self, obj) -> bool:
        """Whether joining needs a key; the key itself is never sent to students."""
        return bool(obj.enrollment_key)

    @extend_schema_field(contracts.Capabilities)
    def get_capabilities(self, obj) -> dict:
        u = self.context["request"].user
        return {"teach": is_staff(u, obj), "manage": manages(u, obj)}

    def get_enrolled(self, obj) -> bool:
        return obj.enrollments.filter(student=self.context["request"].user).exists()

    def get_instructor_name(self, obj) -> str:
        person = obj.instructor
        return f"{person.first_name} {person.last_name}".strip() if person else ""

    def get_lesson_count(self, obj) -> int:
        return Lesson.objects.filter(module__course=obj).count()

    def get_intro_watched(self, obj) -> bool:
        """True once the current student watched the intro video (or when the course has none)."""
        if not obj.intro_video_id:
            return True
        return obj.enrollments.filter(
            student=self.context["request"].user, intro_watched_at__isnull=False
        ).exists()

    @extend_schema_field(serializers.ChoiceField(choices=["solo", "team"], allow_null=True))
    def get_work_mode(self, obj):
        """How the current student works in this course: alone, in a team, or not decided yet."""
        group = obj.groups.filter(members=self.context["request"].user).first()
        return None if group is None else "solo" if group.solo else "team"

    def _course_asset(self, asset, kind):
        if asset is None:
            return None
        if self.instance is None or asset.course_id != self.instance.pk:
            raise serializers.ValidationError("Upload the file to this course first")
        if asset.category != "course" or asset.status != "accepted":
            raise serializers.ValidationError("The file is not accepted yet")
        if not (asset.content_type or "").startswith(kind + "/"):
            raise serializers.ValidationError(f"Choose a {kind} file")
        return asset

    def validate_intro_video(self, asset):
        return self._course_asset(asset, "video")

    def validate_cover_image(self, asset):
        return self._course_asset(asset, "image")

    def validate_duration_weeks(self, v):
        if v is not None and not 1 <= v <= 104:
            raise serializers.ValidationError("Duration must be 1–104 weeks")
        return v

    def validate_max_members(self, v):
        if v < 1 or v > 100:
            raise serializers.ValidationError("Team limit must be 1–100")
        return v

    def validate_difficulty_level(self, v):
        """New courses and changes pick Beginner/Intermediate/Advanced; retained legacy values stay readable."""
        unchanged = self.instance is not None and v == self.instance.difficulty_level
        if v not in (1, 2, 3) and not unchanged:
            raise serializers.ValidationError("Choose Beginner (1), Intermediate (2) or Advanced (3)")
        return v

    def validate(self, attrs):
        if self.instance is None and "difficulty_level" not in attrs:
            raise serializers.ValidationError({"difficulty_level": "Choose the course level"})
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError("End date precedes start date")
        return attrs


class ModuleSerializer(serializers.ModelSerializer):
    # Course policies determine teaching authority, including superusers without the legacy instructor flag.
    instructor = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True)
    )

    class Meta:
        model = Module
        fields = [
            "id",
            "course",
            "instructor",
            "title",
            "description",
            "order",
            "difficulty_level",
        ]


class ExerciseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exercise
        fields = ["id", "exercise_type", "maximum_points", "pass_points", "version"]
        read_only_fields = ["id", "version"]

    def validate(self, attrs):
        maximum = attrs.get(
            "maximum_points", getattr(self.instance, "maximum_points", 10)
        )
        threshold = attrs.get("pass_points", getattr(self.instance, "pass_points", 0))
        if threshold > maximum:
            raise serializers.ValidationError("Pass points exceed maximum")
        return attrs


class LessonSerializer(serializers.ModelSerializer):
    exercise = ExerciseSerializer(source="lesson_exercise", read_only=True)
    completed = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = [
            "id",
            "module",
            "title",
            "order",
            "lesson_type",
            "duration",
            "lesson_content",
            "exercise",
            "completed",
        ]

    def validate_lesson_content(self, value):
        from course.services.inline_images import legacy_sources

        if (
            legacy_sources(value)
            or self.instance
            and legacy_sources(self.instance.lesson_content)
        ):
            raise serializers.ValidationError(
                "Migrate existing embedded/local images first; use private image upload for new images"
            )
        return clean_html(value)

    def get_completed(self, obj) -> bool:
        return obj.student_progress.filter(
            student=self.context["request"].user, is_completed=True
        ).exists()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["lesson_content"] = clean_html(data["lesson_content"])
        return data


class GroupSerializer(serializers.ModelSerializer):
    members = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ["id", "course", "group_number", "name", "members", "lab_url"]
        read_only_fields = ["group_number"]

    @extend_schema_field(contracts.GroupMember(many=True))
    def get_members(self, obj) -> list[dict]:
        return list(obj.members.values("id", "first_name", "last_name"))


class AssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asset
        fields = [
            "id",
            "category",
            "course",
            "lesson",
            "ticket",
            "submission",
            "name",
            "size",
            "sha256",
            "content_type",
            "status",
        ]


class GradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeRevision
        fields = [
            "id",
            "grader",
            "score",
            "feedback",
            "created_at",
            "is_legacy_snapshot",
        ]


class SubmissionSerializer(serializers.ModelSerializer):
    assets = AssetSerializer(many=True, read_only=True)
    grade_history = GradeSerializer(many=True, read_only=True)
    can_grade = serializers.SerializerMethodField()
    processing_delayed = serializers.SerializerMethodField()

    def get_processing_delayed(self, obj) -> bool:
        from course.models import Job

        return (
            obj.status == "validating"
            and Job.objects.filter(
                kind="submission", payload__submission_id=obj.pk, status="failed"
            ).exists()
        )

    def get_can_grade(self, obj) -> bool:
        from course.policies.access import can_grade

        return (
            can_grade(self.context["request"].user, obj)
            if "request" in self.context
            else False
        )

    exercise_title = serializers.CharField(
        source="exercise.lesson.title", read_only=True
    )

    class Meta:
        model = Submission
        fields = [
            "id",
            "exercise",
            "exercise_title",
            "student",
            "group",
            "roster",
            "submitted_at",
            "accepted_at",
            "finalized_at",
            "status",
            "rejection_reason",
            "exercise_version",
            "score",
            "passed",
            "feedback",
            "assets",
            "grade_history",
            "material_manifest",
            "deadline_date",
            "maximum_points",
            "pass_points",
            "can_grade",
            "processing_delayed",
        ]


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = [
            "id",
            "user",
            "course",
            "subject",
            "description",
            "status",
            "assigned_to",
            "resolution_notes",
            "created_at",
        ]
        read_only_fields = ["user", "created_at"]
