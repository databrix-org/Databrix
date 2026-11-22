"""Local stand-in for the DHBW JupyterHub. Testing only: shared password, one OS user, self-signed TLS."""

import os

c = get_config()  # noqa: F821 - provided by JupyterHub

# Same /jupyterhub/ base path as the historical DHBW destination, served over HTTPS.
c.JupyterHub.bind_url = "https://0.0.0.0:8443/jupyterhub/"
c.JupyterHub.ssl_cert = "/srv/jupyterhub/state/tls.crt"
c.JupyterHub.ssl_key = "/srv/jupyterhub/state/tls.key"
c.JupyterHub.db_url = "sqlite:////srv/jupyterhub/state/jupyterhub.sqlite"
c.JupyterHub.cookie_secret_file = "/srv/jupyterhub/state/cookie_secret"

# Any username + the shared sandbox password. DHBW uses institutional identities instead.
c.JupyterHub.authenticator_class = "dummy"
c.DummyAuthenticator.password = os.environ["SANDBOX_PASSWORD"]
c.Authenticator.allow_all = True

# All users run as the container's "sandbox" OS user, each in their own persistent folder.
c.JupyterHub.spawner_class = "simple"
c.SimpleLocalProcessSpawner.home_dir_template = "/srv/jupyterhub/work/{username}"
c.Spawner.default_url = "/lab"
