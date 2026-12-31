# Builds the converter. The last stage is the real one, so it is the default.
FROM python:3.14-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0 AS base
RUN install -d -o 10001 -g 10001 /run/converter /opt/docgen/profile
WORKDIR /opt/docgen
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "-u", "-m", "converter_service"]

# The real service, with a stand-in at LibreOffice's place.
FROM base AS test
RUN apt-get update \
    && apt-get install --yes --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=755 backend/converter/tests/inside/stand_in.py \
    /usr/lib/libreoffice/program/soffice.bin
COPY backend/converter/tests/inside/clutter.py \
    backend/converter/tests/inside/harm.py \
    backend/converter/tests/inside/meddling.py \
    /usr/local/lib/python3.14/site-packages/
COPY backend/converter/tests/inside/app_side.py /app_side.py
COPY backend/converter/tests/inside/pdf_reading.py /pdf_reading.py
COPY backend/converter/converter_service converter_service
USER 10001:10001

FROM base
COPY backend/converter/fonts.conf /etc/fonts/conf.d/29-docgen.conf
# Change the date to install the newest LibreOffice.
ENV PACKAGES_UPDATED=2026-12-25
RUN apt-get update \
    && apt-get install --yes --no-install-recommends \
        libreoffice-writer-nogui libreoffice-math-nogui libreoffice-draw-nogui \
        fonts-crosextra-carlito fonts-crosextra-caladea fonts-liberation \
        fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*
# A new profile makes LibreOffice end with status 81, so it is made here, and
# the check is for the profile rather than the status.
# Nothing may stay in /tmp: a runtime would copy it into the memory there.
RUN mkdir /tmp/home \
    && HOME=/tmp/home /usr/lib/libreoffice/program/soffice.bin \
        -env:UserInstallation=file:///opt/docgen/profile \
        --headless --terminate_after_init \
    ; test -f /opt/docgen/profile/user/registrymodifications.xcu \
    && chmod -R a+rX /opt/docgen/profile \
    && find /tmp /var/tmp -mindepth 1 -delete
# Last, so that a change of the service installs nothing again.
COPY backend/converter/converter_service converter_service
USER 10001:10001
