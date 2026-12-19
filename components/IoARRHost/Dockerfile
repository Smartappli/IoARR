FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b

RUN apk upgrade --no-cache

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    IOARRHOST_DB_PATH=/data/db.sqlite3

WORKDIR /app

RUN addgroup -S -g 10001 ioarrhost \
    && adduser -S -D -H -u 10001 -G ioarrhost ioarrhost

COPY requirements.lock /tmp/requirements.lock

RUN pip install --no-cache-dir --require-hashes --only-binary :all: \
        -r /tmp/requirements.lock \
    && rm /tmp/requirements.lock

# Package installation is complete. Omit pip and its bundled dependencies at runtime.
RUN python -m pip uninstall --yes pip \
    && rm -r /usr/local/lib/python*/ensurepip

COPY --chown=10001:10001 . /app

RUN mkdir -p /data /app/staticfiles \
    && chown -R 10001:10001 /data /app/staticfiles

USER 10001:10001

EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["granian", "--host", "0.0.0.0", "--port", "8000", "--interface", "asgi", "ioarrhost.asgi:application"]
