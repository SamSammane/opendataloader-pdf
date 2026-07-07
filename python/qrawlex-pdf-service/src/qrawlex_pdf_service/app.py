"""FastAPI application for the Qrawlex PDF service.

Wraps the ``opendataloader_pdf`` Python API (which shells out to the bundled
Java CLI jar) behind a small HTTP contract:

- ``POST /v1/convert`` — multipart PDF upload -> ``{markdown, json, processing_time_ms}``
- ``GET /health`` — liveness + best-effort ``java`` availability

Environment variables:

- ``QRAWLEX_PDF_API_KEY`` — when set, requests must carry
  ``Authorization: Bearer <key>``.
- ``QRAWLEX_PDF_MAX_BYTES`` — max upload size in bytes (default 209715200).
"""

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile

import opendataloader_pdf

DEFAULT_MAX_BYTES = 209_715_200  # 200 MiB

SUPPORTED_FORMATS = ("markdown", "markdown-with-images")

app = FastAPI(title="Qrawlex PDF service", version="0.1.0")


def _java_available() -> bool:
    return shutil.which("java") is not None


def _max_bytes() -> int:
    raw = os.environ.get("QRAWLEX_PDF_MAX_BYTES")
    if not raw:
        return DEFAULT_MAX_BYTES
    try:
        return int(raw)
    except ValueError:
        return DEFAULT_MAX_BYTES


def _check_auth(authorization: Optional[str]) -> None:
    """Enforce bearer auth when QRAWLEX_PDF_API_KEY is set."""
    api_key = os.environ.get("QRAWLEX_PDF_API_KEY")
    if not api_key:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401, detail="Missing or malformed Authorization header"
        )
    if authorization[len("Bearer ") :] != api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")


def _read_output(output_dir: Path, stem: str, ext: str) -> Optional[Path]:
    """Find the produced output file, tolerating stem normalization."""
    candidate = output_dir / f"{stem}{ext}"
    if candidate.is_file():
        return candidate
    matching = sorted(
        f for f in output_dir.iterdir() if f.is_file() and f.suffix == ext
    )
    return matching[0] if matching else None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "java": _java_available()}


@app.post("/v1/convert")
async def convert(
    file: Optional[UploadFile] = File(None),
    format: str = Form("markdown"),
    embed_images: bool = Form(True),
    include_json: bool = Form(True),
    authorization: Optional[str] = Header(None),
) -> dict:
    _check_auth(authorization)

    if file is None:
        raise HTTPException(status_code=400, detail="Missing required 'file' field")

    if format not in SUPPORTED_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported format: {format!r}. "
                f"Supported: {', '.join(SUPPORTED_FORMATS)}"
            ),
        )

    content = await file.read()

    max_bytes = _max_bytes()
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {max_bytes} bytes",
        )

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if not content.lstrip()[:5].startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a PDF")

    if not _java_available():
        raise HTTPException(
            status_code=503,
            detail=(
                "'java' was not found on PATH. The Qrawlex PDF service requires "
                "a Java runtime (JRE 11+) because opendataloader-pdf runs a "
                "bundled Java CLI jar."
            ),
        )

    # Preserve the uploaded filename (basename only), fall back to a default.
    filename = Path(file.filename or "upload.pdf").name or "upload.pdf"
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"

    formats = [format] + (["json"] if include_json else [])

    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="qrawlex-pdf-") as tmp:
        tmp_dir = Path(tmp)
        input_dir = tmp_dir / "input"
        output_dir = tmp_dir / "output"
        input_dir.mkdir()
        output_dir.mkdir()

        input_file = input_dir / filename
        input_file.write_bytes(content)

        kwargs: dict[str, Any] = {
            "input_path": str(input_file),
            "output_dir": str(output_dir),
            "format": formats,
            "quiet": True,
        }
        if embed_images:
            # Embedded (base64 data URI) images keep the markdown
            # self-contained; external image files would be lost when the
            # temp directory is cleaned up.
            kwargs["image_output"] = "embedded"

        try:
            opendataloader_pdf.convert(**kwargs)
        except subprocess.CalledProcessError as err:
            raise HTTPException(
                status_code=422,
                detail=f"Conversion failed (exit code {err.returncode})",
            ) from err
        except FileNotFoundError as err:
            raise HTTPException(
                status_code=503,
                detail="'java' was not found on PATH while running the converter.",
            ) from err
        except Exception as err:  # noqa: BLE001 - map any converter error to 422
            raise HTTPException(
                status_code=422, detail=f"Conversion failed: {err}"
            ) from err

        stem = input_file.stem
        markdown_file = _read_output(output_dir, stem, ".md")
        if markdown_file is None:
            raise HTTPException(
                status_code=422,
                detail="Conversion completed but no markdown output was generated",
            )
        markdown = markdown_file.read_text(encoding="utf-8")

        json_data: Optional[dict] = None
        if include_json:
            json_file = _read_output(output_dir, stem, ".json")
            if json_file is None:
                raise HTTPException(
                    status_code=422,
                    detail="Conversion completed but no JSON output was generated",
                )
            try:
                json_data = json.loads(json_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as err:
                raise HTTPException(
                    status_code=422,
                    detail="Conversion produced invalid JSON output",
                ) from err

    processing_time_ms = (time.perf_counter() - started) * 1000.0
    return {
        "markdown": markdown,
        "json": json_data,
        "processing_time_ms": processing_time_ms,
    }
