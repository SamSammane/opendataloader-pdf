# Qrawlex PDF service — HTTP wrapper around opendataloader-pdf.
#
# The opendataloader-pdf pip package bundles the Java CLI jar and shells out
# to `java` for every conversion, so the image needs a JRE alongside Python.
#
# NOTE (latency): each /v1/convert request currently spawns a fresh JVM
# (~seconds of startup overhead per call). This is a known limitation; a
# resident-JVM revision (wrap the Java library / keep a warm worker pool
# instead of the CLI) is planned — see docs/AI_READY_PLATFORM_PLAN.md
# sections 4.1 and 7.3.

FROM python:3.11-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends default-jre-headless \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# opendataloader-pdf from PyPI bundles the shaded CLI jar (pin latest published).
RUN pip install --no-cache-dir opendataloader-pdf==2.4.7

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

EXPOSE 5011

CMD ["qrawlex-pdf-service", "--host", "0.0.0.0", "--port", "5011"]
