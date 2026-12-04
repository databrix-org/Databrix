import json
import tempfile
from io import StringIO
from pathlib import Path
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from moto import mock_aws
import nbformat
from course.models import Asset, Course
from course.management.commands.setup_demo_materials import CATALOG
from course.integrations.storage.client import client, bucket
from .base import PlatformCase


@override_settings(S3_ENDPOINT_URL=None, S3_PUBLIC_ENDPOINT_URL=None, S3_REGION="us-east-1", DEBUG=True)
class DemoMaterialsTests(PlatformCase):
    def setUp(self):
        super().setUp()
        self.mock = mock_aws()
        self.mock.start()
        self.addCleanup(self.mock.stop)
        for category in ["course", "assessment"]:
            client(category).create_bucket(Bucket=bucket(category))
        for title in {e["course"] for e in CATALOG}:
            Course.objects.create(title=title, instructor=self.teacher)
        self.root = Path(tempfile.mkdtemp())
        notebook = nbformat.writes(nbformat.v4.new_notebook()).encode()
        for entry in CATALOG:
            for rel in entry["materials"] + entry["solutions"]:
                path = self.root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(notebook if rel.endswith(".ipynb") else b"a,b\n1,2\n")
        # Same defects as the retained Plotly guide: markdown outputs, no execution_count, no metadata.
        self.legacy_plotly = json.dumps({"nbformat": 4, "nbformat_minor": 4, "cells": [
            {"cell_type": "markdown", "id": "a", "outputs": [], "source": "# Guide"},
            {"cell_type": "code", "id": "b", "metadata": {}, "outputs": [], "source": "1 + 1"},
        ]}).encode()
        (self.root / CATALOG[0]["materials"][0]).write_bytes(self.legacy_plotly)

    def run_command(self):
        out = StringIO()
        with override_settings(LEGACY_DATA_ROOT=str(self.root)):
            call_command("setup_demo_materials", stdout=out)
        return out.getvalue()

    def test_imports_materials_privately_and_is_idempotent(self):
        total = sum(len(e["materials"]) + len(e["solutions"]) for e in CATALOG)
        self.assertIn(f"{total} files added", self.run_command())
        self.assertIn("0 files added", self.run_command())
        self.assertEqual(Asset.objects.filter(status="accepted").count(), total)
        solutions = Asset.objects.filter(category="assessment")
        # The Plotly guide has no separate model solution; the complete guide is its reference.
        self.assertEqual(
            sorted(a.name for a in solutions),
            ["Plotly_Express_-_Comprehensive_Guide.ipynb", "funnel_muster.ipynb", "main_muster.ipynb"],
        )
        self.assertFalse(Asset.objects.filter(legacy_source__contains="user_directories").exists())
        guide = Asset.objects.get(name=Path(CATALOG[0]["materials"][0]).name, category="course")
        stored = client("course").get_object(Bucket=bucket("course"), Key=guide.object_key)["Body"].read()
        self.assertEqual([c["source"] for c in json.loads(stored)["cells"]], ["# Guide", "1 + 1"])
        self.assertEqual((self.root / CATALOG[0]["materials"][0]).read_bytes(), self.legacy_plotly)

    def test_refuses_without_mount_or_outside_development(self):
        with override_settings(LEGACY_DATA_ROOT=str(self.root / "absent")):
            with self.assertRaisesMessage(CommandError, "mount legacy/data read-only"):
                call_command("setup_demo_materials", stdout=StringIO())
        with override_settings(DEBUG=False), self.assertRaisesMessage(CommandError, "development-only"):
            call_command("setup_demo_materials", stdout=StringIO())
