# Build from the repo root:  docker build -f plcbridge-app/Dockerfile .
ARG BUILD_FROM=ghcr.io/home-assistant/base-python:3.14-alpine3.24
FROM ${BUILD_FROM}

COPY src/core/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

COPY src/core/plcbridge /opt/plcbridge/plcbridge
COPY packaging/plcbridge.example.yaml /opt/plcbridge/plcbridge.example.yaml
COPY plcbridge-app/run.py /opt/plcbridge/run.py

ENV PYTHONPATH=/opt/plcbridge PYTHONUNBUFFERED=1
# s6-overlay /init (base image entrypoint) runs CMD with an empty env; with-contenv restores SUPERVISOR_TOKEN.
CMD ["with-contenv", "python3", "/opt/plcbridge/run.py"]

ARG BUILD_ARCH=amd64
ARG BUILD_VERSION=1.0.0
LABEL io.hass.type="app" io.hass.arch="${BUILD_ARCH}" io.hass.version="${BUILD_VERSION}" \
      org.opencontainers.image.source="https://github.com/b3nb0x/plcbridge"
