"""Create an Ed25519 key pair for signed notebook launches.

Prints two KEY=value lines: the private seed for Databrix (.env) and the public key for the Hub.
Use scripts/notebook-keys.sh to write them into both env files without showing them on screen.
"""

import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Print a new notebook launch key pair as env lines (private for Databrix, public for the Hub)"

    def handle(self, *args, **options):
        key = Ed25519PrivateKey.generate()
        seed = key.private_bytes(
            serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
        )
        public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.stdout.write(f"NOTEBOOK_LAUNCH_PRIVATE_KEY={base64.b64encode(seed).decode()}")
        self.stdout.write(f"DATABRIX_LAUNCH_PUBLIC_KEY={base64.b64encode(public).decode()}")
