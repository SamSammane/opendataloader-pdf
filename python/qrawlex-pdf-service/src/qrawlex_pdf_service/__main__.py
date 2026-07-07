"""Command-line entry point for the Qrawlex PDF service."""

import argparse

import uvicorn


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="qrawlex-pdf-service",
        description="Qrawlex PDF service — HTTP wrapper around opendataloader-pdf.",
    )
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument(
        "--port", type=int, default=5011, help="Bind port (default: 5011)"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Number of uvicorn worker processes (default: 1)",
    )
    args = parser.parse_args(argv)

    uvicorn.run(
        "qrawlex_pdf_service.app:app",
        host=args.host,
        port=args.port,
        workers=args.workers,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
