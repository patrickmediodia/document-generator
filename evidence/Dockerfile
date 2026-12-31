# Verifies an offline wheel layer on a local converter.
ARG PRIOR=scratch
FROM ${PRIOR}
USER root
RUN --mount=type=bind,target=/inputs \
    python -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --no-index --no-deps --only-binary=:all: --require-hashes --no-compile \
    --ignore-installed -r /inputs/requirements.txt && python -m pip check
COPY --chmod=644 render.py /render.py
USER 10001:10001
