# Best-of Router

Routes each document in a directory to the converter that handles it best,
per the workflow defined in
[`docs/repo-comparison-and-workflow.md`](../../../docs/repo-comparison-and-workflow.md):

| Input | Route |
|---|---|
| DOCX / XLSX / PPTX / HTML / EPUB / CSV / .msg / ZIP / ipynb / audio | markitdown |
| Born-digital PDF (text layer present) | opendataloader-pdf (single batched JVM call) |
| Scanned PDF / image | PaddleOCR PP-StructureV3 |

Each document produces `<name>.md` plus a `<name>.provenance.json` sidecar
recording the route taken.

## Usage

```bash
pip install -r requirements.txt
# For scanned inputs, also install the PaddlePaddle framework (CPU or GPU wheel).

python best_of_router.py ./inbox --out ./converted
```

PaddleOCR is initialized lazily, so runs without scanned inputs never download
its models.
