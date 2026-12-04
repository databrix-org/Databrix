"""Workspace side of "Abgeben": POST /databrix/submit {path} hands the saved notebook in to Databrix.

The visiting person is the authenticated Hub user (team servers are shared), and their Databrix submit token
was placed in ~/.databrix/submit/<user> by the Hub at launch. Tokens and notebook contents are never logged.
"""

import json
import os
import uuid
from pathlib import Path

from jupyter_server.base.handlers import APIHandler
from jupyter_server.utils import url_path_join
from tornado import web
from tornado.httpclient import AsyncHTTPClient, HTTPClientError, HTTPRequest

TOKENS = Path.home() / ".databrix" / "submit"
MAX_BYTES = 64 * 1024**2


def _multipart(name, data):
    boundary = uuid.uuid4().hex
    safe = name.replace('"', "").replace("\r", "").replace("\n", "")
    head = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{safe}\"\r\n"
        "Content-Type: application/x-ipynb+json\r\n\r\n"
    ).encode()
    return f"multipart/form-data; boundary={boundary}", head + data + f"\r\n--{boundary}--\r\n".encode()


class SubmitHandler(APIHandler):
    @web.authenticated
    async def post(self):
        body = self.get_json_body() or {}
        root = Path(self.contents_manager.root_dir).resolve()
        target = (root / str(body.get("path", ""))).resolve()
        if root not in target.parents or target.suffix.lower() != ".ipynb" or not target.is_file():
            raise web.HTTPError(400, "Only notebooks in your workspace can be handed in")
        if target.stat().st_size > MAX_BYTES:
            raise web.HTTPError(400, "Notebook exceeds 64 MiB; clear large outputs first")
        token_file = TOKENS / Path(self.current_user.username).name
        if not token_file.is_file():
            raise web.HTTPError(403, "Open the lab again from Databrix, then hand in")
        content_type, payload = _multipart(target.name, target.read_bytes())
        request = HTTPRequest(
            os.environ["DATABRIX_API_URL"].rstrip("/") + "/api/v1/notebook-hub/submissions/",
            method="POST",
            body=payload,
            headers={"Authorization": f"Bearer {token_file.read_text().strip()}", "Content-Type": content_type},
            request_timeout=120,
        )
        try:
            response = await AsyncHTTPClient().fetch(request)
        except HTTPClientError as error:
            detail = "Databrix did not accept the notebook"
            if error.response is not None:
                try:
                    data = json.loads(error.response.body)
                    detail = data.get("detail") or next(iter(data.values()), detail)
                    detail = detail[0] if isinstance(detail, list) else detail
                except (ValueError, AttributeError, StopIteration):
                    pass
            self.set_status(error.code if 400 <= error.code < 500 else 502)
            self.finish(json.dumps({"detail": str(detail)}))
            return
        self.finish(response.body)


def _jupyter_labextension_paths():
    return [{"src": "labextension", "dest": "databrix-submit"}]


def _jupyter_server_extension_points():
    return [{"module": "databrix_submit"}]


def _load_jupyter_server_extension(server_app):
    web_app = server_app.web_app
    route = url_path_join(web_app.settings["base_url"], "databrix", "submit")
    web_app.add_handlers(".*$", [(route, SubmitHandler)])
