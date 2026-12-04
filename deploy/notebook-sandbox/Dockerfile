# LOCAL DHBW STAND-IN ONLY. Not a Databrix image and never deployed with the course platform.
FROM jupyterhub/jupyterhub:5.5.5@sha256:9c8a3378d87bbd8485857500117c591e688b3fb35bc219709ed148346b9cfa5c
RUN python3 -m pip install --no-cache-dir --break-system-packages \
      dockerspawner==14.0.0 docker==7.2.0 pyjwt==2.15.1 \
 && mkdir -p /srv/jupyterhub/state
COPY jupyterhub_config.py /srv/jupyterhub/jupyterhub_config.py
COPY databrix_hub /srv/jupyterhub/databrix_hub
COPY entrypoint.sh /usr/local/bin/sandbox-entrypoint
# Runs as root only because DockerSpawner needs the local Docker socket (sandbox only, never production).
ENV PYTHONPATH=/srv/jupyterhub
WORKDIR /srv/jupyterhub
EXPOSE 8443
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s CMD python3 -c "import ssl,urllib.request; urllib.request.urlopen('https://localhost:8443/jupyterhub/hub/health', context=ssl._create_unverified_context())"
ENTRYPOINT ["sh", "/usr/local/bin/sandbox-entrypoint"]
