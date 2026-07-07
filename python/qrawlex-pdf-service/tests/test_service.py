"""Tests for the Qrawlex PDF service."""

import importlib.resources
import shutil

import pytest
from fastapi.testclient import TestClient

from qrawlex_pdf_service.app import app


def _jar_available() -> bool:
    try:
        jar = importlib.resources.files("opendataloader_pdf").joinpath(
            "jar", "opendataloader-pdf-cli.jar"
        )
        return jar.is_file()
    except Exception:
        return False


JAVA_AVAILABLE = shutil.which("java") is not None
CONVERSION_POSSIBLE = JAVA_AVAILABLE and _jar_available()


def make_minimal_pdf(text: str = "Hello Qrawlex") -> bytes:
    """Build a valid, minimal one-page PDF by hand (correct xref offsets)."""
    stream = f"BT /F1 24 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            b"5 0 obj\n<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(out))
        out += obj
    xref_pos = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode("ascii")
    out += (
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"
        + str(xref_pos).encode("ascii")
        + b"\n%%EOF\n"
    )
    return bytes(out)


@pytest.fixture()
def client():
    return TestClient(app)


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert isinstance(body["java"], bool)


def test_auth_missing_key_rejected(client, monkeypatch):
    monkeypatch.setenv("QRAWLEX_PDF_API_KEY", "sekrit")
    resp = client.post("/v1/convert")
    assert resp.status_code == 401


def test_auth_wrong_key_rejected(client, monkeypatch):
    monkeypatch.setenv("QRAWLEX_PDF_API_KEY", "sekrit")
    resp = client.post(
        "/v1/convert", headers={"Authorization": "Bearer wrong-key"}
    )
    assert resp.status_code == 401


def test_auth_correct_key_passes_auth(client, monkeypatch):
    monkeypatch.setenv("QRAWLEX_PDF_API_KEY", "sekrit")
    # No file attached -> once auth passes we must get 400, not 401.
    resp = client.post(
        "/v1/convert", headers={"Authorization": "Bearer sekrit"}
    )
    assert resp.status_code == 400


def test_no_file_returns_400(client, monkeypatch):
    monkeypatch.delenv("QRAWLEX_PDF_API_KEY", raising=False)
    resp = client.post("/v1/convert")
    assert resp.status_code == 400
    assert "file" in resp.json()["detail"].lower()


def test_non_pdf_returns_400(client, monkeypatch):
    monkeypatch.delenv("QRAWLEX_PDF_API_KEY", raising=False)
    resp = client.post(
        "/v1/convert",
        files={"file": ("notes.txt", b"just some text", "text/plain")},
    )
    assert resp.status_code == 400
    assert "not a pdf" in resp.json()["detail"].lower()


def test_unsupported_format_returns_400(client, monkeypatch):
    monkeypatch.delenv("QRAWLEX_PDF_API_KEY", raising=False)
    resp = client.post(
        "/v1/convert",
        files={"file": ("doc.pdf", make_minimal_pdf(), "application/pdf")},
        data={"format": "html"},
    )
    assert resp.status_code == 400


def test_oversize_returns_413(client, monkeypatch):
    monkeypatch.delenv("QRAWLEX_PDF_API_KEY", raising=False)
    monkeypatch.setenv("QRAWLEX_PDF_MAX_BYTES", "10")
    resp = client.post(
        "/v1/convert",
        files={"file": ("doc.pdf", make_minimal_pdf(), "application/pdf")},
    )
    assert resp.status_code == 413


@pytest.mark.skipif(
    not CONVERSION_POSSIBLE,
    reason="requires 'java' on PATH and the opendataloader-pdf bundled jar",
)
def test_real_conversion(client, monkeypatch):
    monkeypatch.delenv("QRAWLEX_PDF_API_KEY", raising=False)
    monkeypatch.delenv("QRAWLEX_PDF_MAX_BYTES", raising=False)
    resp = client.post(
        "/v1/convert",
        files={"file": ("hello.pdf", make_minimal_pdf(), "application/pdf")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert isinstance(body["markdown"], str)
    assert body["markdown"].strip()
    assert "Hello Qrawlex" in body["markdown"]
    assert isinstance(body["json"], dict)
    assert isinstance(body["processing_time_ms"], (int, float))
    assert body["processing_time_ms"] > 0


@pytest.mark.skipif(
    not CONVERSION_POSSIBLE,
    reason="requires 'java' on PATH and the opendataloader-pdf bundled jar",
)
def test_real_conversion_without_json(client, monkeypatch):
    monkeypatch.delenv("QRAWLEX_PDF_API_KEY", raising=False)
    monkeypatch.delenv("QRAWLEX_PDF_MAX_BYTES", raising=False)
    resp = client.post(
        "/v1/convert",
        files={"file": ("hello.pdf", make_minimal_pdf(), "application/pdf")},
        data={"include_json": "false"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["markdown"].strip()
    assert body["json"] is None
