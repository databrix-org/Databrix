"""Databrix launch plugin for JupyterHub 5 (runs inside the Hub; reference for the DHBW integration).

POST /hub/databrix/launch with a short-lived Ed25519 token signed by Databrix:
  1. verify signature, issuer, audience, expiry and single use (jti);
  2. log the user in and grant access to exactly one workspace server (team or personal);
  3. pull the course materials read-only from Databrix, start the workspace and add missing files;
  4. redirect into JupyterLab. Team members share one server; jupyter-collaboration shows each name.
Tokens, file contents and download responses are never logged.
"""

import asyncio
import base64
import hashlib
import io
import json
import os
import tarfile
import time
from pathlib import Path
from urllib.parse import quote
import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from jupyterhub import orm, roles
from jupyterhub.auth import Authenticator
from jupyterhub.handlers import BaseHandler
from jupyterhub.utils import url_path_join
from tornado import web
from tornado.httpclient import AsyncHTTPClient, HTTPRequest
from traitlets import Unicode

INCOMING = "/home/jovyan/.databrix-incoming"
SUBMIT_TOKENS = "/home/jovyan/.databrix/submit"  # outside the visible work folder


def sync_result(output):
    """The notebook databrix-sync asks to open (its last stdout line is JSON); None if unknown."""
    lines = (output or b"").decode("utf-8", "replace").strip().splitlines()
    try:
        opened = json.loads(lines[-1]).get("open") if lines else None
    except ValueError:
        return None
    return opened if isinstance(opened, str) and opened and "/" not in opened else None


class DatabrixAuthenticator(Authenticator):
    public_key = Unicode(os.environ.get("DATABRIX_LAUNCH_PUBLIC_KEY", ""), config=True)
    issuer = Unicode(os.environ.get("DATABRIX_ISSUER", ""), config=True)
    audience = Unicode(os.environ.get("DATABRIX_HUB_ORIGIN", ""), config=True)
    api_url = Unicode(os.environ.get("DATABRIX_API_URL", ""), config=True)
    cache_dir = Unicode("/srv/jupyterhub/state/materials", config=True)
    login_service = "Databrix"
    _seen: dict = {}

    def get_handlers(self, app):
        return [(r"/databrix/launch", LaunchHandler)]

    def login_url(self, base_url):
        return url_path_join(base_url, "databrix/launch")

    def verify(self, token):
        if not (self.public_key and self.issuer and self.audience):
            raise web.HTTPError(503, "Databrix launches are not configured on this Hub")
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(self.public_key))
        try:
            claims = jwt.decode(  # several audiences: the Hub may be reached under more than one origin
                token, key, algorithms=["EdDSA"], audience=[a.strip() for a in self.audience.split(",") if a.strip()],
                issuer=self.issuer,
                options={"require": ["exp", "iat", "jti", "sub", "course", "workspace", "role"]},
            )
        except jwt.PyJWTError:
            raise web.HTTPError(403, "Invalid or expired launch; open the lab again from Databrix")
        now = time.time()
        self._seen = {j: exp for j, exp in self._seen.items() if exp > now}
        if claims["jti"] in self._seen:
            raise web.HTTPError(403, "This launch was already used; open the lab again from Databrix")
        self._seen[claims["jti"]] = claims["exp"]
        return claims

    async def authenticate(self, handler, data):
        return None  # only the signed launch handler logs users in


class LaunchHandler(BaseHandler):
    def check_xsrf_cookie(self):
        """Cross-site POST from Databrix by design; the signed single-use token replaces the XSRF cookie."""

    async def get(self):
        self.set_status(401)
        self.finish("<p>Please open the notebook lab from Databrix (Notebook-Labor öffnen).</p>")

    async def post(self):
        token = self.get_body_argument("token", "")
        claims = self.authenticator.verify(token)
        user = await self.auth_to_user({"name": claims["sub"]})
        self.set_login_cookie(user)
        workspace = user if claims["workspace"] == user.name else self.workspace_user(user, claims)
        opened = await self.sync_materials(workspace, token)
        await self.store_submit_token(workspace, user.name, claims.get("submit"))
        # Straight into the exercise notebook; plain JupyterLab when there is none.
        target = url_path_join(workspace.url, "lab", "tree", quote(opened)) if opened else url_path_join(workspace.url, "lab")
        self.redirect(target)

    def workspace_user(self, user, claims):
        """The shared team server owner, plus exactly the roles this launch justifies."""
        course = claims["course"]["id"]
        team = self.find_user(claims["workspace"]) or self.user_from_username(claims["workspace"])
        group_name = f"course-{course}-workspaces"
        group = orm.Group.find(self.db, group_name) or orm.Group(name=group_name)
        self.db.add(group)
        if team.orm_user not in group.users:
            group.users.append(team.orm_user)
        if claims["role"] == "staff":
            name, scopes = f"databrix-course-{course}-staff", [f"access:servers!group={group_name}"]
        else:
            name, scopes = f"databrix-{team.name}", [f"access:servers!user={team.name}"]
        roles.create_role(self.db, {"name": name, "scopes": scopes, "description": "Databrix workspace"}, commit=False)
        stale = (f"databrix-team-{course}-", f"databrix-course-{course}-staff")
        for role in list(user.orm_user.roles):  # left a team or lost staff rights: access ends with this launch
            if role.name.startswith(stale) and role.name != name:
                roles.strip_role(self.db, user.orm_user, role.name, commit=False)
        roles.grant_role(self.db, user.orm_user, name, commit=False)
        self.db.commit()
        # The signed launch is the consent: skip JupyterHub's "authorize access to team-…" page for this server.
        self.settings.setdefault("oauth_no_confirm_list", set()).add(team.spawner.oauth_client_id)
        return team

    async def store_submit_token(self, owner, visitor, submit):
        """Give the workspace this person's submit token (for the "Abgeben" button); never logged."""
        if not submit:
            return
        spawner = await self.ensure_running(owner)
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w") as tar:
            data = submit.encode()
            info = tarfile.TarInfo(visitor)
            info.size, info.mtime = len(data), int(time.time())
            info.uid, info.gid, info.uname, info.gname, info.mode = 1000, 100, "jovyan", "users", 0o600
            tar.addfile(info, io.BytesIO(data))
        await spawner.docker("put_archive", spawner.container_id, SUBMIT_TOKENS, archive.getvalue())

    async def ensure_running(self, owner):
        spawner = owner.spawner
        if spawner.ready and not spawner.pending and await spawner.poll() is not None:
            # The container is gone although the Hub still lists it (stopped outside the Hub): start afresh.
            await self.stop_single_user(owner)
        if not spawner.ready and not spawner.pending:
            await self.spawn_single_user(owner)
        for _ in range(180):
            if spawner.ready:
                return spawner
            if not spawner.pending:
                raise web.HTTPError(500, "The workspace could not be started")
            await asyncio.sleep(1)
        raise web.HTTPError(504, "The workspace is still starting; try again in a minute")

    async def sync_materials(self, owner, token):
        auth = self.authenticator
        headers = {"Authorization": f"Bearer {token}"}
        http = AsyncHTTPClient()
        response = await http.fetch(HTTPRequest(auth.api_url + "/api/v1/notebook-hub/materials/", headers=headers))
        manifest = json.loads(response.body)
        files = manifest["files"]
        cache = Path(auth.cache_dir)
        cache.mkdir(parents=True, exist_ok=True)
        for f in files:  # download each version once per Hub, shared by all teams of the course
            target = cache / f["sha256"]
            if f["sha256"] and target.is_file():
                continue
            part = cache / f"{f['id']}.part"
            digest = hashlib.sha256()
            with part.open("wb") as out:
                def write(chunk, out=out):
                    digest.update(chunk)
                    out.write(chunk)
                await http.fetch(HTTPRequest(
                    f"{auth.api_url}/api/v1/notebook-hub/materials/{f['id']}/", headers=headers,
                    streaming_callback=write, request_timeout=600,
                ))
            if f["sha256"] and digest.hexdigest() != f["sha256"]:
                part.unlink()
                raise web.HTTPError(502, "A course file failed its checksum; try again")
            part.replace(cache / digest.hexdigest())
            f["sha256"] = digest.hexdigest()
        spawner = await self.ensure_running(owner)
        listing = {
            "exercise": (manifest.get("exercise") or {}).get("title", ""),
            "files": [{"id": f["id"], "name": f["path"], "open": f.get("open", False)} for f in files],
        }
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w") as tar:
            def add(name, data):
                info = tarfile.TarInfo(name)
                info.size, info.mtime = len(data), int(time.time())
                info.uid, info.gid, info.uname, info.gname, info.mode = 1000, 100, "jovyan", "users", 0o644
                tar.addfile(info, io.BytesIO(data))

            add("manifest.json", json.dumps(listing).encode())
            for f in files:
                add(f"files/{f['id']}", (cache / f["sha256"]).read_bytes())
        await spawner.docker("put_archive", spawner.container_id, INCOMING, archive.getvalue())
        run = await spawner.docker("exec_create", spawner.container_id, ["databrix-sync"], user="jovyan")
        output = await spawner.docker("exec_start", run["Id"])
        return sync_result(output)
