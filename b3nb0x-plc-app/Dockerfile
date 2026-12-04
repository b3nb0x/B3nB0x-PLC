# Build from the repo root:  docker build -f b3nb0x-plc-app/Dockerfile .
# ghcr.io/home-assistant/base-python:3.14-alpine3.24 (multi-arch index digest)
ARG BUILD_FROM=ghcr.io/home-assistant/base-python:3.14-alpine3.24@sha256:46e6dcc59946421e1b6e3736cde545dab88d53f72654824230a38cbbaf0088ab
FROM ${BUILD_FROM}

COPY b3nb0x-plc-app/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock && rm /tmp/requirements.lock

COPY src/core/b3nb0x_plc /opt/b3nb0x-plc/b3nb0x_plc
COPY packaging/b3nb0x-plc.example.yaml /opt/b3nb0x-plc/b3nb0x-plc.example.yaml
COPY b3nb0x-plc-app/run.py /opt/b3nb0x-plc/run.py

ENV PYTHONPATH=/opt/b3nb0x-plc PYTHONUNBUFFERED=1
# s6-overlay /init (base image entrypoint) runs CMD with an empty env; with-contenv restores SUPERVISOR_TOKEN.
CMD ["with-contenv", "python3", "/opt/b3nb0x-plc/run.py"]

ARG BUILD_ARCH=amd64
ARG BUILD_VERSION=2.0.0
LABEL io.hass.type="app" io.hass.arch="${BUILD_ARCH}" io.hass.version="${BUILD_VERSION}" \
      org.opencontainers.image.source="https://github.com/b3nb0x/B3nB0x-PLC"
