"""Local stand-in for the DHBW JupyterHub. Testing only: self-signed TLS, local Docker, Databrix-signed logins."""

import json
import os

c = get_config()  # noqa: F821 - provided by JupyterHub

# Same /jupyterhub/ base path as the historical DHBW destination, served over HTTPS.
c.JupyterHub.bind_url = "https://0.0.0.0:8443/jupyterhub/"
c.JupyterHub.ssl_cert = "/srv/jupyterhub/state/tls.crt"
c.JupyterHub.ssl_key = "/srv/jupyterhub/state/tls.key"
c.JupyterHub.db_url = "sqlite:////srv/jupyterhub/state/jupyterhub.sqlite"
c.JupyterHub.cookie_secret_file = "/srv/jupyterhub/state/cookie_secret"
c.JupyterHub.cookie_max_age_days = 0.5  # membership changes apply at the next launch from Databrix

# Only signed one-click launches from Databrix log users in (see databrix_hub).
c.JupyterHub.authenticator_class = "databrix_hub.DatabrixAuthenticator"
c.Authenticator.allow_all = True  # the Databrix signature is the authorisation

# One container + one volume per workspace: a team's files are unreachable from other teams' servers.
c.JupyterHub.spawner_class = "dockerspawner.DockerSpawner"
c.DockerSpawner.image = os.environ.get("SINGLEUSER_IMAGE", "databrix/notebook-singleuser:local")
c.DockerSpawner.network_name = os.environ["DOCKER_NETWORK_NAME"]
c.DockerSpawner.use_internal_ip = True
c.DockerSpawner.remove = True  # containers are disposable; the volume keeps the work
c.DockerSpawner.volumes = {"databrix-workspace-{username}": "/home/jovyan/work"}
c.DockerSpawner.notebook_dir = "/home/jovyan/work"
c.DockerSpawner.mem_limit = "2G"
# The workspace's "Abgeben" button forwards notebooks to Databrix (see singleuser/databrix-submit).
c.DockerSpawner.environment = {"DATABRIX_API_URL": os.environ.get("DATABRIX_API_URL", "")}
c.DockerSpawner.extra_host_config = {"extra_hosts": {"host.docker.internal": "host-gateway"}}
c.Spawner.default_url = "/lab"
c.JupyterHub.hub_ip = "0.0.0.0"
c.JupyterHub.hub_connect_ip = "hub"

# Embedding in the Databrix course page: only Databrix may frame the Hub and the workspaces
# (JupyterHub's default for user servers is frame-ancestors 'none').
frame_ancestors = os.environ.get("DATABRIX_FRAME_ANCESTORS", "'self'")
frame_policy = {"headers": {"Content-Security-Policy": f"frame-ancestors {frame_ancestors}"}}
c.JupyterHub.tornado_settings = frame_policy
c.Spawner.args = [f"--ServerApp.tornado_settings={json.dumps(frame_policy)}"]
