# Builds the converter. The last stage is the real one, so it is the default.
FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS base
RUN install -d -o 10001 -g 10001 /run/converter /opt/docgen/profile
WORKDIR /opt/docgen
COPY converter_service converter_service
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "-u", "-m", "converter_service"]

# The real service, with a stand-in at LibreOffice's place.
FROM base AS test
RUN apt-get update \
    && apt-get install --yes --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=755 tests/stand_in.py /usr/lib/libreoffice/program/soffice.bin
COPY tests/harm.py /usr/local/lib/python3.14/site-packages/harm.py
COPY tests/app_side.py /app_side.py
COPY tests/pdf_reading.py /pdf_reading.py
USER 10001:10001

FROM base
USER 10001:10001
