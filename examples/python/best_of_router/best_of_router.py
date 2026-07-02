#!/usr/bin/env python3
"""
Best-of Router Example

Routes each incoming document to the tool that handles it with the
highest fidelity:

  - Office / HTML / EPUB / CSV / email / notebooks  -> markitdown
  - Born-digital PDFs (text layer present)          -> opendataloader-pdf
  - Scanned PDFs and images (no text layer)         -> PaddleOCR PP-StructureV3
  - Audio                                           -> markitdown (transcription)

Every document ends up as Markdown plus a JSON provenance sidecar
recording which route produced it. See
docs/repo-comparison-and-workflow.md for the full workflow definition.

Requires Python 3.10+.

Usage:
    pip install -r requirements.txt   # plus paddlepaddle for scanned inputs
    python best_of_router.py ./inbox --out ./converted
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

MARKITDOWN_SUFFIXES = {
    ".docx", ".xlsx", ".xls", ".pptx", ".html", ".htm", ".epub",
    ".csv", ".msg", ".zip", ".ipynb", ".txt", ".json",
    ".wav", ".mp3", ".m4a", ".mp4",
}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


def pdf_kind(path: Path, sample_pages: int = 3, min_chars_per_page: int = 64) -> str:
    """Classify a PDF as born-digital, scanned, or damaged by probing its text layer."""
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        pages = pdf.pages[:sample_pages]
        text = "".join((p.extract_text() or "") for p in pages)
    if len(text) < min_chars_per_page * len(pages):
        return "scanned"
    # High replacement-character ratio signals CID-font extraction failure;
    # the same >=30% threshold opendataloader-pdf's hybrid triage uses.
    if text.count("�") / max(len(text), 1) > 0.3:
        return "damaged"
    return "born-digital"


def route(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        kind = pdf_kind(path)
        return "opendataloader-pdf" if kind == "born-digital" else "paddleocr"
    if suffix in IMAGE_SUFFIXES:
        return "paddleocr"
    if suffix in MARKITDOWN_SUFFIXES:
        return "markitdown"
    return "markitdown"  # markitdown's Magika-based detection is the safest fallback


def run_markitdown(files: list[Path], out_dir: Path) -> None:
    from markitdown import MarkItDown

    md = MarkItDown(enable_plugins=False)
    for path in files:
        result = md.convert(str(path))
        (out_dir / f"{path.stem}.md").write_text(result.markdown, encoding="utf-8")
        write_sidecar(out_dir, path, "markitdown")


def run_opendataloader(files: list[Path], out_dir: Path) -> None:
    """Batch all PDFs into a single convert() call: one JVM spawn total."""
    import opendataloader_pdf

    opendataloader_pdf.convert(
        input_path=[str(p) for p in files],
        output_dir=str(out_dir),
        format="markdown,json",
    )
    for path in files:
        write_sidecar(out_dir, path, "opendataloader-pdf")


def run_paddleocr(files: list[Path], out_dir: Path) -> None:
    """Lazily initialized: models download on first use only."""
    from paddleocr import PPStructureV3

    pipeline = PPStructureV3()
    for path in files:
        results = pipeline.predict(str(path))
        pages = []
        for res in results:
            res.save_to_json(str(out_dir))
            pages.append(res.markdown)
        merged = pipeline.concatenate_markdown_pages(pages)
        (out_dir / f"{path.stem}.md").write_text(merged, encoding="utf-8")
        write_sidecar(out_dir, path, "paddleocr:pp-structurev3")


def write_sidecar(out_dir: Path, source: Path, tool: str) -> None:
    sidecar = {"source": str(source.resolve()), "route": tool}
    (out_dir / f"{source.stem}.provenance.json").write_text(
        json.dumps(sidecar, indent=2), encoding="utf-8"
    )


RUNNERS = {
    "markitdown": run_markitdown,
    "opendataloader-pdf": run_opendataloader,
    "paddleocr": run_paddleocr,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Route documents to the best converter")
    parser.add_argument("input_dir", type=Path, help="Directory of incoming documents")
    parser.add_argument("--out", type=Path, default=Path("converted"), help="Output directory")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    batches: dict[str, list[Path]] = {name: [] for name in RUNNERS}
    for path in sorted(args.input_dir.iterdir()):
        if path.is_file():
            batches[route(path)].append(path)

    for tool, files in batches.items():
        if not files:
            continue
        print(f"[{tool}] {len(files)} file(s): {', '.join(p.name for p in files)}")
        RUNNERS[tool](files, args.out)

    print(f"Done. Markdown + provenance sidecars written to {args.out}/")


if __name__ == "__main__":
    main()
