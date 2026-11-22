# LOCAL DHBW STAND-IN ONLY. Not a Databrix image and never deployed with the course platform.
FROM jupyterhub/jupyterhub:5.5.5@sha256:9c8a3378d87bbd8485857500117c591e688b3fb35bc219709ed148346b9cfa5c
RUN python3 -m pip install --no-cache-dir --break-system-packages \
      jupyterlab==4.6.6 pandas==3.1.1 matplotlib==3.11.2 \
 && useradd --uid 10002 --create-home sandbox \
 && mkdir -p /srv/jupyterhub/state /srv/jupyterhub/work \
 && chown -R sandbox:sandbox /srv/jupyterhub
COPY jupyterhub_config.py /srv/jupyterhub/jupyterhub_config.py
COPY entrypoint.sh /usr/local/bin/sandbox-entrypoint
USER sandbox
WORKDIR /srv/jupyterhub
EXPOSE 8443
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s CMD python3 -c "import ssl,urllib.request; urllib.request.urlopen('https://localhost:8443/jupyterhub/hub/health', context=ssl._create_unverified_context())"
ENTRYPOINT ["sh", "/usr/local/bin/sandbox-entrypoint"]
