# Repo Comparison & Combined Document-Processing Workflow

Comparison of four repositories — **markitdown**, **opendataloader-pdf**, **PaddleOCR**, and
**tessera** — followed by a workflow definition that routes each document to the tool that
handles it best.

---

## 1. What each repo is

| | markitdown | opendataloader-pdf | PaddleOCR | tessera |
|---|---|---|---|---|
| **Category** | Any-file → Markdown converter | PDF structure-extraction engine | OCR + vision document parser | Multi-agent coding workspace |
| **Owner / license** | Microsoft, MIT | Hancom + PDF Association, Apache-2.0 | PaddlePaddle, Apache-2.0 | Horang Labs, Apache-2.0 |
| **Language / stack** | Python (light deps, lazy extras) | Java core + Python/Node wrappers (JVM per call) | Python on PaddlePaddle (heavy; models auto-download) | Node/Next.js + Electron |
| **Inputs** | DOCX, XLSX/XLS, PPTX, PDF, HTML, CSV, EPUB, ZIP, .msg, images, audio, YouTube/RSS/Wikipedia URLs, notebooks | PDF only (digital, tagged, encrypted; scanned via hybrid OCR) | Images and PDFs (incl. scanned, photographed, handwritten, seals) | N/A (manages agent sessions, not documents) |
| **Outputs** | Markdown | Markdown, JSON (+bounding boxes), HTML, text, annotated PDF | Markdown, JSON (+cell/text coordinates), visualizations | N/A |
| **OCR** | None built-in (plugin or Azure only) | Via hybrid Docling backend (EasyOCR, 80+ langs) | Core competency — PP-OCRv5 (106 langs), PaddleOCR-VL (109 langs, handwriting) | N/A |
| **Hardware** | CPU, trivial install | CPU-only local mode (~0.05 s/page); hybrid needs PyTorch stack | CPU works; GPU strongly preferred for VL/structure | Any (spawns CLIs) |
| **MCP server** | `markitdown-mcp` (`convert_to_markdown`) | `opendataloader-pdf-mcp` | `paddleocr_mcp` (`ocr`, `pp_structurev3`, `paddleocr_vl`) | No (it *hosts* MCP-capable agents) |

## 2. Where each one wins and loses

### markitdown — best at *format breadth* (Office & web)
- **Wins:** one uniform API for ~20 formats; strong DOCX (mammoth style maps), XLSX (sheet → table),
  PPTX (reading order, notes, charts→tables); token-efficient Markdown for LLMs; plugin system;
  optional LLM image captioning.
- **Loses:** PDF is its weakest converter — no OCR, heuristic table detection, scanned PDFs yield
  nothing; no element coordinates (no click-to-source); audio path relies on an unauthenticated
  Google endpoint.

### opendataloader-pdf — best at *born-digital PDF structure*
- **Wins:** deterministic, CPU-only, ~0.05 s/page, data stays local; XY-Cut++ reading order for
  multi-column layouts; two table-detection methods; heading hierarchy; bounding boxes on every
  element (citation/click-to-source); native Tagged-PDF support; **hidden-text / prompt-injection
  filtering on by default** (transparent, off-page, tiny, hidden-OCG text stripped); hybrid mode
  triages hard pages (complex tables, formulas, charts, CID-font failures) to a Docling backend.
- **Loses:** PDF only — no Office formats; OCR/formula/picture-description require the heavy
  `[hybrid]` extra running as a separate server; each `convert()` spawns a JVM (batch files);
  enrichments silently no-op unless the client uses `--hybrid-mode full`.

### PaddleOCR — best at *scanned, photographed, and multilingual documents*
- **Wins:** state-of-the-art OCR for degraded inputs (warped, skewed, screen-photographed,
  handwritten, seals); doc preprocessor (orientation + unwarping); 100+ languages;
  PP-StructureV3 gives layout + tables + formulas with coordinates; PaddleOCR-VL is an end-to-end
  0.9B VLM parser; wide deployment surface (serving, ONNX, edge, MCP).
- **Loses:** heaviest stack (PaddlePaddle framework, CUDA version sensitivity, runtime model
  downloads); **re-OCRs born-digital PDFs from rendered pixels** — slower and lower fidelity than
  reading the text layer; serving caps long PDFs at 10 pages by default.

### tessera — best at *organizing the agents that run and evolve the pipeline*
Tessera is not a document tool and has no pipeline/DAG engine (its "workflow" is a kanban status
enum; its "hooks" are log-only). Its value here is as the **control plane**: each pipeline
component or document batch becomes a task bound to a git worktree, with Claude Code / Codex /
OpenCode sessions attached, PR state auto-tracked, and everything observable in one board. Since
all three document tools ship MCP servers, an agent session hosted in tessera can drive the whole
pipeline conversationally.

## 3. The combined workflow: "best-of" document ingestion pipeline

**Principle:** classify first, then route each document to the tool with the highest fidelity for
that input class. Never OCR what has a text layer; never text-extract what has no text layer.

```
                          ┌────────────────────────────────────────┐
   incoming file ───────► │ 1. CLASSIFY (Magika / extension probe) │
                          └────────────────┬───────────────────────┘
        ┌──────────────────┬───────────────┴────────┬─────────────────────┐
        ▼                  ▼                        ▼                     ▼
  Office / HTML /       PDF ──► text-layer      image / photo /       audio / video
  email / EPUB /            probe (pdfminer)    scan (png/jpg/tiff)
  CSV / ZIP / ipynb      ┌──────┴──────┐              │
        │                ▼             ▼              ▼
        │          born-digital     scanned      ┌───────────┐        markitdown
        │                │          (no/low      │ PaddleOCR │        (or Azure CU
        ▼                ▼           text)       │ PP-Struct │        for video)
  ┌────────────┐  ┌──────────────┐     │         │ V3 / VL   │
  │ markitdown │  │ opendata-    │     └───────► └───────────┘
  └────────────┘  │ loader-pdf   │  (alt: ODL hybrid --force-ocr
        │         │ local+hybrid │   when staying CPU-only/JVM-side)
        │         └──────────────┘
        └────────┬───────┴──────────────┬─────────────────────┘
                 ▼                      ▼
       ┌──────────────────────────────────────────┐
       │ 2. NORMALIZE: Markdown + JSON sidecar    │
       │    (bboxes/page numbers where available) │
       ├──────────────────────────────────────────┤
       │ 3. SAFETY: hidden-text & sanitize pass   │
       │    (ODL does this natively for PDFs)     │
       ├──────────────────────────────────────────┤
       │ 4. SINK: chunking / RAG index / LLM      │
       └──────────────────────────────────────────┘
```

### Routing rules

| Input class | Tool | Why |
|---|---|---|
| DOCX, XLSX, PPTX, HTML, EPUB, CSV, .msg, ZIP, ipynb | **markitdown** | Only tool that reads Office XML natively; structure-preserving, token-efficient |
| Born-digital PDF (has text layer) | **opendataloader-pdf** local mode | Fastest (~0.05 s/page, CPU), best reading order + tables + bboxes, safety filtering built in |
| Born-digital PDF with complex tables / formulas / charts | **opendataloader-pdf** `--hybrid docling-fast --hybrid-mode auto` | Java triage keeps easy pages local, sends only hard pages to the AI backend |
| Scanned PDF (no/low text layer) | **PaddleOCR PP-StructureV3** (or PaddleOCR-VL on GPU) | Purpose-built OCR + layout; handles skew, warping, handwriting, 100+ languages |
| Scanned PDF, CPU-only environment | **opendataloader-pdf hybrid** `--force-ocr` | EasyOCR via Docling backend; keeps one output schema |
| Standalone image / photo of a document | **PaddleOCR** | markitdown has no OCR at all for images |
| Audio | **markitdown** | Only tool with a transcription path |
| Enrichment: formula → LaTeX, picture alt-text | **opendataloader-pdf hybrid** `--enrich-formula --enrich-picture-description` (client **must** pass `--hybrid-mode full`) | Silently skipped otherwise — documented gotcha |

### Text-layer probe (the key branch)

A PDF is treated as *scanned* when extractable text is near zero, or as *damaged* when the
replacement-character ratio is high (opendataloader's own triage uses ≥30% U+FFFD as a CID-font
failure signal). A ~1-page sample with `pdfminer.six`/`pdfplumber` is enough:

```python
def pdf_kind(path, sample_pages=3, min_chars_per_page=64):
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        pages = pdf.pages[:sample_pages]
        text = "".join((p.extract_text() or "") for p in pages)
    if len(text) < min_chars_per_page * len(pages):
        return "scanned"
    if text.count("�") / max(len(text), 1) > 0.3:
        return "damaged"        # route like scanned → OCR
    return "born-digital"
```

### Reference implementation

A runnable router is provided at
[`examples/python/best_of_router/`](../examples/python/best_of_router/):

```bash
pip install markitdown[all] opendataloader-pdf pdfplumber paddleocr  # + paddlepaddle
python examples/python/best_of_router/best_of_router.py ./inbox --out ./converted
```

It batches PDFs into a single `opendataloader_pdf.convert()` call (one JVM spawn), runs
markitdown in-process, and lazily initializes PP-StructureV3 only if a scanned input is seen.

### Output contract

Every document ends as a pair:

- `<name>.md` — Markdown for LLM consumption (all three tools emit this natively).
- `<name>.json` — provenance sidecar: source path, route taken, tool + version, and, when the
  route provides them (opendataloader-pdf, PP-StructureV3), per-element page numbers and bounding
  boxes for click-to-source citation. markitdown routes carry document-level provenance only.

### Safety pass

opendataloader-pdf strips hidden/off-page/tiny/hidden-OCG text **by default** — keep that on for
any PDF that will reach an LLM (prompt-injection defense). For markitdown/PaddleOCR routes, apply
`--sanitize`-equivalent regex masking (emails/phones/cards) at the sink if the corpus is untrusted.

## 4. Where tessera fits

Two supported patterns (tessera has no job scheduler, so it does not *run* the pipeline itself):

1. **Agent front-end (recommended).** Register the three MCP servers in the Claude Code config
   that tessera launches (`markitdown-mcp`, `opendataloader-pdf-mcp`, `paddleocr_mcp`). A session
   in tessera then handles ad-hoc requests like "convert this folder" with the agent applying the
   routing rules above, while tessera provides tabs, history, and observability.
2. **Development control plane.** Each pipeline improvement (new converter, triage tweak, bench
   run) is a tessera task → managed worktree → agent session → tracked PR, moved across
   Todo/Doing/Review/Done. This is exactly the parallel-agent workflow tessera was built for.

## 5. Known gotchas carried into this workflow

- **opendataloader-pdf:** batch all PDFs into one `convert()` call (JVM spawn per call);
  enrichments require client `--hybrid-mode full`; after changing Java CLI options run
  `npm run sync`.
- **PaddleOCR:** don't feed it born-digital PDFs (it re-OCRs pixels); PDFs must be passed as file
  paths, not directories; serving mode caps PDFs at 10 pages by default.
- **markitdown:** never route scanned PDFs or images-with-text to it (no OCR); audio transcription
  hits an external Google endpoint.
- **Benchmarking the router:** opendataloader-pdf's `./scripts/bench.sh` (NID, TEDS, MHS, Table
  Detection F1, Speed) can validate that routing changes don't regress PDF quality.
