# LOCAL DHBW STAND-IN ONLY: the per-workspace JupyterLab image started by the sandbox Hub (DockerSpawner).
# hub-5.5.1 is the newest scipy-notebook line built for JupyterHub 5.5; jupyterhub is pinned to the Hub's 5.5.5.
ARG BASE=quay.io/jupyter/scipy-notebook:hub-5.5.1@sha256:41e9176dc64072976c43c037f853ae9a95ca34aeb0170c58a1b304d62fbde486

# Build the "Abgeben" extension (JupyterLab button + server handler) into a wheel; Node stays in this stage.
FROM ${BASE} AS submit-build
RUN mamba install -y -q -c conda-forge nodejs=22 && pip install --no-cache-dir jupyterlab==4.6.6 hatchling==1.27.0
COPY --chown=jovyan:users databrix-submit /tmp/databrix-submit
WORKDIR /tmp/databrix-submit
RUN jlpm install && jupyter labextension build . && pip wheel --no-deps --no-build-isolation -w /tmp/wheels .

FROM ${BASE}
RUN pip install --no-cache-dir jupyterhub==5.5.5 jupyterlab==4.6.6 jupyter-collaboration==5.0.4 plotly==7.1.0 \
 && mkdir -p /home/jovyan/.databrix-incoming /home/jovyan/.databrix/submit
RUN --mount=type=bind,from=submit-build,source=/tmp/wheels,target=/tmp/wheels \
    pip install --no-cache-dir /tmp/wheels/*.whl
COPY --chmod=755 databrix-sync /usr/local/bin/databrix-sync
# Students start straight in the notebook: Python kernel without a chooser, no Jupyter news/update prompts.
COPY overrides.json /opt/conda/share/jupyter/lab/settings/overrides.json
