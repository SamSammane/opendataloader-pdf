# Qrawlex PDF service

HTTP wrapper around [opendataloader-pdf](https://github.com/opendataloader-project/opendataloader-pdf)
exposing structure-aware PDF → AI-ready Markdown/JSON conversion to the
Qrawlex crawler (and any other HTTP client).

Requires Python 3.10+ and a Java runtime (JRE 11+) on PATH — the underlying
`opendataloader-pdf` package runs a bundled Java CLI jar.

## API

### `POST /v1/convert`

`multipart/form-data`:

| Field | Type | Default | Description |
|---|---|---|---|
| `file` | file | required | The PDF to convert (filename preserved) |
| `format` | string | `markdown` | `markdown` or `markdown-with-images` |
| `embed_images` | bool | `true` | Embed images as base64 data URIs so markdown is self-contained |
| `include_json` | bool | `true` | Also produce the structured JSON output (bounding boxes, headings, tables) |

Optional header `Authorization: Bearer <key>`, checked against
`QRAWLEX_PDF_API_KEY` when that env var is set (no auth otherwise).

Response `200`:

```json
{ "markdown": "…", "json": { }, "processing_time_ms": 1234.5 }
```

`json` is `null` when `include_json=false`.

Errors: `401` bad/missing key (when auth enabled), `400` no file / not a PDF /
unsupported format, `413` file over `QRAWLEX_PDF_MAX_BYTES`, `422` conversion
failure, `503` when `java` is not on PATH.

### `GET /health`

```json
{ "status": "ok", "java": true }
```

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `QRAWLEX_PDF_API_KEY` | unset | When set, requests must send `Authorization: Bearer <key>` |
| `QRAWLEX_PDF_MAX_BYTES` | `209715200` (200 MiB) | Maximum upload size in bytes |

## Running

```bash
pip install .
qrawlex-pdf-service --host 0.0.0.0 --port 5011 --workers 2
```

## Docker

```bash
docker build -t qrawlex-pdf-service .
docker run -p 5011:5011 -e QRAWLEX_PDF_API_KEY=secret qrawlex-pdf-service
curl -F file=@doc.pdf -H "Authorization: Bearer secret" http://localhost:5011/v1/convert
```

## Latency note

Each conversion currently spawns a fresh JVM (the pip package shells out to
the bundled CLI jar), adding seconds of startup overhead per request. A
resident-JVM revision is planned (see `docs/AI_READY_PLATFORM_PLAN.md`
§4.1 / §7.3) before this service sits in a scrape hot path.

## License

Apache-2.0
