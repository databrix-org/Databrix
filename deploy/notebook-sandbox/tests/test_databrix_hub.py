"""Sandbox Hub plugin checks. Run from the repository root:
uv run --with jupyterhub==5.5.5 --with "pyjwt[crypto]==2.15.1" --with pytest pytest deploy/notebook-sandbox/tests -q
"""

import base64
import io
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tornado import web

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from databrix_hub import DatabrixAuthenticator  # noqa: E402

SYNC = HERE / "singleuser" / "databrix-sync"
AUD, ISS = "https://jupyter.localhost:8443", "http://localhost:8080"


@pytest.fixture
def signer():
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    auth = DatabrixAuthenticator(public_key=base64.b64encode(public).decode(), issuer=ISS, audience=AUD)

    def sign(**changes):
        now = int(time.time())
        claims = {"iss": ISS, "aud": AUD, "sub": "student", "course": {"id": 2}, "workspace": "team-2-1",
                  "role": "student", "iat": now, "exp": now + 120, "jti": os.urandom(8).hex(), **changes}
        return jwt.encode(claims, key, algorithm="EdDSA")

    return auth, sign


def test_valid_token_is_single_use(signer):
    auth, sign = signer
    token = sign()
    assert auth.verify(token)["workspace"] == "team-2-1"
    with pytest.raises(web.HTTPError):
        auth.verify(token)


@pytest.mark.parametrize("change", [{"aud": "https://evil.example"}, {"iss": "https://other"}, {"exp": 1}])
def test_wrong_audience_issuer_or_expired_is_refused(signer, change):
    auth, sign = signer
    with pytest.raises(web.HTTPError):
        auth.verify(sign(**change))


def test_foreign_key_is_refused(signer):
    auth, _ = signer
    now = int(time.time())
    forged = jwt.encode({"iss": ISS, "aud": AUD, "sub": "x", "course": {"id": 2}, "workspace": "team-2-2",
                         "role": "staff", "iat": now, "exp": now + 60, "jti": "x"},
                        Ed25519PrivateKey.generate(), algorithm="EdDSA")
    with pytest.raises(web.HTTPError):
        auth.verify(forged)


def run_sync(tmp_path, exercise, files):
    """Deliver files ({id: (name, bytes, open)}) like the Hub does and run databrix-sync."""
    incoming = tmp_path / "in"
    (incoming / "files").mkdir(parents=True, exist_ok=True)
    listing = {"exercise": exercise, "files": []}
    for fid, (name, data, opened) in files.items():
        (incoming / "files" / fid).write_bytes(data)
        listing["files"].append({"id": fid, "name": name, "open": opened})
    (incoming / "manifest.json").write_text(json.dumps(listing))
    env = {**os.environ, "DATABRIX_INCOMING": str(incoming), "DATABRIX_WORKSPACE": str(tmp_path / "work")}
    out = subprocess.run([sys.executable, str(SYNC)], env=env, check=True, capture_output=True, text=True).stdout
    return json.loads(out.strip().splitlines()[-1])


def zipped(**members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, data in members.items():
            z.writestr(name.replace("__", "/"), data)
    return buffer.getvalue()


def test_sync_is_flat_keeps_student_work_and_opens_the_starter(tmp_path):
    work = tmp_path / "work"
    data = zipped(**{"rides__ride_requests.csv": "a,b\n", "video.mp4": "x", "..__escape.py": "nope"})
    first = run_sync(tmp_path, "City-Car", {
        "1": ("starter.ipynb", b"v1", True), "2": ("load_data.py", b"py", False), "3": ("rides.zip", data, False),
    })
    assert first == {"added": 5, "open": "starter.ipynb"}  # 3 delivered + csv and py from the zip (not the video)
    names = sorted(p.name for p in work.iterdir() if not p.name.startswith("."))
    assert names == ["escape.py", "load_data.py", "ride_requests.csv", "starter.ipynb"]  # flat, no media/zip
    (work / "starter.ipynb").write_text("student edits")
    again = run_sync(tmp_path, "City-Car", {"1": ("starter.ipynb", b"v2", True)})
    assert again == {"added": 0, "open": "starter.ipynb"}
    assert (work / "starter.ipynb").read_text() == "student edits"


def test_next_exercise_with_the_same_name_gets_its_title(tmp_path):
    run_sync(tmp_path, "City-Car", {"1": ("starter.ipynb", b"one", True)})
    result = run_sync(tmp_path, "Daimler Truck", {"9": ("starter.ipynb", b"two", True)})
    assert result["open"] == "starter (Daimler Truck).ipynb"
    assert (tmp_path / "work" / "starter (Daimler Truck).ipynb").read_bytes() == b"two"
    assert (tmp_path / "work" / "starter.ipynb").read_bytes() == b"one"


def test_deleted_notebook_is_not_redelivered_or_opened(tmp_path):
    run_sync(tmp_path, "City-Car", {"1": ("starter.ipynb", b"one", True)})
    (tmp_path / "work" / "starter.ipynb").unlink()
    assert run_sync(tmp_path, "City-Car", {"1": ("starter.ipynb", b"one", True)}) == {"added": 0, "open": None}


def test_sync_result_only_accepts_a_flat_name():
    from databrix_hub import sync_result

    assert sync_result(b'noise\n{"added": 1, "open": "starter.ipynb"}\n') == "starter.ipynb"
    assert sync_result(b'{"open": "../etc/passwd"}') is None
    assert sync_result(b"garbage") is None
