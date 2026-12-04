import base64
import nbformat
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from course.models import Course, Lesson, Asset
from course.services.submissions import new_asset, validate_asset
from course.integrations.storage.client import client, bucket

VIDEO_BASE64 = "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"


def cover_png(title):
    """A calm two-colour gradient with the course title (synthetic demo artwork)."""
    import io

    from PIL import Image, ImageDraw, ImageFont

    width, height = 1200, 675
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for x in range(width):
        for y in range(height):
            t = (x / width + y / height) / 2
            pixels[x, y] = (int(37 + 30 * t), int(99 - 40 * t), int(235 - 60 * t))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=64)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((72, height - 160), title, fill=(255, 255, 255), font=font)
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def demo_details(course):
    """Course page details for the demo; only empty fields are filled, instructor edits stay."""
    from datetime import date, timedelta

    start = date.today().replace(day=1)
    demo = DETAILS[course.title]
    values = {
        "summary": demo["summary"],
        "learning_outcomes": "\n".join(demo["outcomes"]),
        "duration_weeks": demo["weeks"],
        "weekly_hours": demo["hours"],
        "pace": demo["pace"],
        "start_date": start,
        "difficulty_level": demo["level"],
        # Local sandbox Hub under the platform origin, so the lab can be embedded (deploy/nginx-local.d).
        "lab_url": settings.PUBLIC_ORIGIN.rstrip("/") + "/jupyterhub/",
    }
    # No end date for the demo: submitting stays open and grading is possible at any time (both depend on it).
    # Earlier seeds set one; clear only that exact seeded value, never an instructor's own date.
    if course.end_date == start + timedelta(weeks=demo["weeks"] + 8):
        course.end_date = None
        course.save(update_fields=["end_date"])
    changed = [k for k, v in values.items() if not getattr(course, k) or (k == "difficulty_level" and course.difficulty_level == 1)]
    for key in changed:
        setattr(course, key, values[key])
    if changed:
        course.save(update_fields=changed)


DETAILS = {
    "Data Science Foundations": {
        "summary": "Your first steps in data analysis with Python: load data, explore it and tell its story with interactive charts.",
        "outcomes": [
            "Load and inspect tabular data with pandas",
            "Build interactive charts with Plotly Express",
            "Choose the right chart for a question",
        ],
        "weeks": 4, "hours": "2-3 hours per week", "pace": "self_paced", "level": 1,
    },
    "Data Science": {
        "summary": "Real industry projects from the Ringvorlesung: analyse City-Car and Daimler Truck data in teams.",
        "outcomes": [
            "Clean and join real-world datasets",
            "Analyse funnels and vehicle data with Python",
            "Present findings as a reproducible notebook",
        ],
        "weeks": 8, "hours": "4-5 hours per week", "pace": "instructor_led", "level": 2,
    },
}


class Command(BaseCommand):
    help = "Add synthetic private demo videos, starter notebooks and instructor reference notebooks"

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo media is development-only")
        for lesson in Lesson.objects.filter(
            module__course__frontend_enabled=True
        ).select_related("module__course"):
            if lesson.module.course.title not in [
                "Data Science Foundations",
                "Data Science",
            ]:
                continue
            if lesson.lesson_type == "video":
                self.asset(lesson, "course", "demo.mp4", base64.b64decode(VIDEO_BASE64))
            elif lesson.lesson_type == "exercise":
                notebook = nbformat.v4.new_notebook(
                    cells=[
                        nbformat.v4.new_markdown_cell(
                            "# Databrix\nSave this notebook in your DHBW workspace. Export it after completing the exercise."
                        ),
                        nbformat.v4.new_code_cell("print(1 + 1)"),
                    ]
                )
                data = nbformat.writes(notebook).encode()
                self.asset(lesson, "course", "starter.ipynb", data)
                self.asset(lesson, "assessment", "reference.ipynb", data)
        for course in Course.objects.filter(title__in=["Data Science Foundations", "Data Science"]):
            self.course_media(course)
        self.stdout.write(
            "Synthetic private demo media is ready; DHBW working folders were not changed"
        )

    def course_media(self, course):
        """Course-level intro video (unlocks the lab) and a generated cover image, selected if unset."""
        demo_details(course)
        video = self.course_asset(course, "intro.mp4", base64.b64decode(VIDEO_BASE64))
        cover = self.course_asset(course, "cover.png", cover_png(course.title))
        changed = []
        if course.intro_video_id is None:
            course.intro_video, changed = video, changed + ["intro_video"]
        if course.cover_image_id is None:
            course.cover_image, changed = cover, changed + ["cover_image"]
        if changed:
            course.save(update_fields=changed)

    def course_asset(self, course, name, data):
        source = f"demo:course-{course.pk}:{name}"
        found = Asset.objects.filter(legacy_source=source, status="accepted").first()
        if found:
            return found
        owner = course.instructor or course.staff_memberships.first().user
        a, _ = new_asset(owner, name, len(data), "course", course=course)
        a.legacy_source = source
        a.save(update_fields=["legacy_source"])
        client("course").put_object(
            Bucket=bucket("course"), Key=a.staging_key, Body=data, ContentType=a.content_type
        )
        validate_asset(a)
        a.refresh_from_db()
        return a

    def asset(self, lesson, category, name, data):
        source = f"demo:{lesson.pk}:{category}:{name}"
        if Asset.objects.filter(legacy_source=source).exists():
            return  # accepted, or retired because real materials replaced it
        a, _ = new_asset(
            lesson.module.instructor,
            name,
            len(data),
            category,
            course=lesson.module.course,
            lesson=lesson,
        )
        a.legacy_source = source
        a.save(update_fields=["legacy_source"])
        client(category).put_object(
            Bucket=bucket(category),
            Key=a.staging_key,
            Body=data,
            ContentType=a.content_type,
        )
        validate_asset(a)
