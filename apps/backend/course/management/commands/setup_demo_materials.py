"""Development-only: add selected retained course materials from legacy/data to the demo courses.

The legacy folder is not part of any image. Mount it read-only and point LEGACY_DATA_ROOT at it:
    docker compose run --rm -v "$PWD/legacy/data:/legacy-data:ro" -e LEGACY_DATA_ROOT=/legacy-data \
        backend python manage.py setup_demo_materials
Files become private, checksummed assets; reference solutions go to the assessment bucket.
Legacy originals are only read. Student folders (user_directories, exercise_submissions) are never imported.
"""

import json
from pathlib import Path
import nbformat
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from course.models import Asset, Course, Exercise, Lesson, Module
from course.services.submissions import new_asset, validate_asset
from course.integrations.storage.client import client, bucket

CITY = "Ringvorlesung-Datei/City-Car Praxisprojekt"
TRUCK = "Ringvorlesung-Datei/Daimler Truck Praxisprojekt"

CATALOG = [
    {
        "course": "Data Science Foundations",
        "module": "Getting started",
        "lesson": "Plotly Express Guide",
        "content": "<h2>Plotly Express</h2><p>Interaktive Diagramme mit Plotly Express. "
        "Laden Sie das Notebook herunter, öffnen Sie es im Notebook-Labor und führen Sie die Beispiele aus.</p>",
        "materials": ["exercise_files/NewLesson33/Plotly_Express_-_Comprehensive_Guide.ipynb"],
        # No separate model solution exists in the legacy data: the complete guide is the reference.
        "solutions": ["exercise_files/NewLesson33/Plotly_Express_-_Comprehensive_Guide.ipynb"],
    },
    {
        "course": "Data Science",
        "module": "Ringvorlesung Praxisprojekte",
        "lesson": "City-Car Praxisprojekt",
        "content": "<h2>City-Car: Customer Funnel</h2><p>Analysieren Sie Downloads, Registrierungen, Fahrtanfragen, "
        "Transaktionen und Bewertungen. Laden Sie alle Dateien in denselben Ordner im Notebook-Labor; "
        "entpacken Sie <code>ride_requests.zip</code> dort.</p>",
        "materials": [
            f"{CITY}/{name}"
            for name in (
                "funnel.ipynb",
                "ride.ipynb",
                "funnel_function.py",
                "ride_function.py",
                "load_data.py",
                "app_downloads.csv",
                "signups.csv",
                "transactions.csv",
                "reviews.csv",
                "ride_requests.zip",
            )
        ],
        "solutions": [f"{CITY}/funnel_muster.ipynb"],
    },
    {
        "course": "Data Science",
        "module": "Ringvorlesung Praxisprojekte",
        "lesson": "Daimler Truck Praxisprojekt",
        "content": "<h2>Daimler Truck: Fahrzeugdaten</h2><p>Bereiten Sie Fahrzeug-, Verkaufscode- und Achsdaten auf "
        "und werten Sie sie aus. Laden Sie alle Dateien in denselben Ordner im Notebook-Labor.</p>",
        "materials": [
            f"{TRUCK}/{name}"
            for name in (
                "main.ipynb",
                "database.py",
                "load_data.py",
                "vehicle_database.json",
                "h_sales_code.csv",
                "h_vehicle.csv",
                "s_vehicle_axle_details.csv",
                "vedoc_asa.csv",
            )
        ],
        "solutions": [f"{TRUCK}/main_muster.ipynb"],
    },
]


def schema_valid(data):
    try:
        nbformat.validate(nbformat.reads(data.decode(), as_version=4))
        return True
    except Exception:
        return False


def repaired_notebook(data):
    """Fix only structural keys that older editors left out or misplaced; sources and outputs stay unchanged."""
    nb = json.loads(data)
    nb.setdefault("metadata", {})
    if any("id" in cell for cell in nb.get("cells", [])) and nb.get("nbformat_minor", 0) < 5:
        nb["nbformat_minor"] = 5  # cell ids exist since format 4.5; the file already uses them
    for cell in nb.get("cells", []):
        cell.setdefault("metadata", {})
        if cell.get("cell_type") == "code":
            cell.setdefault("execution_count", None)
            cell.setdefault("outputs", [])
        else:
            cell.pop("outputs", None)
            cell.pop("execution_count", None)
    return (json.dumps(nb, ensure_ascii=False, indent=1) + "\n").encode()


class Command(BaseCommand):
    help = "Add the Plotly guide and Ringvorlesung projects from a read-only legacy/data mount to the demo courses"

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo materials are development-only")
        root = Path(settings.LEGACY_DATA_ROOT)
        wanted = [p for e in CATALOG for p in e["materials"] + e["solutions"]]
        missing = [p for p in wanted if not (root / p).is_file()]
        if missing:
            raise CommandError(
                f"{len(missing)} of {len(wanted)} files not found below LEGACY_DATA_ROOT={root}; "
                f"mount legacy/data read-only (first missing: {missing[0]})"
            )
        added = 0
        for entry in CATALOG:
            lesson = self.lesson(entry)
            for rel in entry["materials"]:
                added += self.asset(lesson, "course", root, rel)
            for rel in entry["solutions"]:
                added += self.asset(lesson, "assessment", root, rel)
            # Real notebooks replace the synthetic placeholders (setup_dev_media) of this course's exercises,
            # so the one-exercise-at-a-time workspace starts with the real project. Retired, not deleted.
            Asset.objects.filter(
                course=lesson.module.course, legacy_source__startswith="demo:", lesson__isnull=False,
                lesson__lesson_type="exercise", status="accepted",
            ).update(status="retired")
        self.stdout.write(
            f"Demo materials ready: {added} files added, {len(wanted) - added} already present; legacy originals unchanged"
        )

    def lesson(self, entry):
        course = Course.objects.filter(title=entry["course"]).first()
        if course is None:
            raise CommandError(f"Course {entry['course']!r} not found; run setup_dev_data first")
        module, _ = Module.objects.get_or_create(
            course=course,
            title=entry["module"],
            defaults={"instructor": course.instructor, "order": course.modules.count() + 1},
        )
        lesson, _ = Lesson.objects.get_or_create(
            module=module,
            title=entry["lesson"],
            defaults={
                "order": module.lessons.count() + 1,
                "lesson_type": "exercise",
                "lesson_content": entry["content"],
            },
        )
        Exercise.objects.get_or_create(
            lesson=lesson,
            defaults={"exercise_type": "jupyter", "maximum_points": 10, "pass_points": 5},
        )
        return lesson

    def asset(self, lesson, category, root, rel):
        """Idempotent: an accepted asset is kept; an interrupted one is re-uploaded to its own staging key."""
        source = f"demo-legacy:{category}:{rel}"
        existing = Asset.objects.filter(legacy_source=source).first()
        if existing and existing.status == "accepted":
            return 0
        data = (root / rel).read_bytes()
        if rel.endswith(".ipynb") and not schema_valid(data):
            data = repaired_notebook(data)
            if not schema_valid(data):
                raise CommandError(f"{rel} is not a repairable notebook")
            self.stdout.write(f"Stored a structurally repaired copy of {rel}; the original is unchanged")
        if existing is not None and existing.size != len(data):
            existing.size = len(data)
            existing.save(update_fields=["size"])
        if existing is None:
            owner = lesson.module.instructor or lesson.module.course.instructor
            existing, _ = new_asset(
                owner, Path(rel).name, len(data), category,
                course=lesson.module.course, lesson=lesson,
            )
            existing.legacy_source = source
            existing.save(update_fields=["legacy_source"])
        client(category).put_object(
            Bucket=bucket(category),
            Key=existing.staging_key,
            Body=data,
            ContentType=existing.content_type,
        )
        validate_asset(existing)
        return 1
