"""Command-line interface for the naming studio."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

import yaml

from .client import create_client
from .generator import run_pipeline
from .models import Brief
from .report import to_json, to_markdown


def load_brief(path: str | Path) -> Brief:
    source = Path(path)
    text = source.read_text(encoding="utf-8")
    if source.suffix.lower() in (".yaml", ".yml"):
        payload = yaml.safe_load(text)
    else:
        payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Brief must be a YAML or JSON object")
    return Brief.model_validate(payload)


async def _run(args: argparse.Namespace) -> int:
    brief = load_brief(args.brief)
    client = create_client(offline=args.offline)
    result = await run_pipeline(
        brief, client, check_domains=not args.no_domains
    )

    output = Path(args.out)
    output.mkdir(parents=True, exist_ok=True)
    markdown_path = output / "report.md"
    json_path = output / "report.json"
    markdown_path.write_text(to_markdown(result), encoding="utf-8")
    json_path.write_text(to_json(result), encoding="utf-8")

    print(f"{'Name':18}{'Territory':16}{'Overall':>8}")
    print("-" * 42)
    for item in result.scored[: args.top]:
        print(
            f"{item.name:18}{item.territory:16}{item.score.overall:>8.2f}"
        )
    print(f"\nMarkdown: {markdown_path}")
    print(f"JSON:     {json_path}")
    return 0


def _serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .web import create_app

    host = args.host or os.getenv("BRAND_NAMER_HOST", "127.0.0.1")
    port = args.port or int(os.getenv("BRAND_NAMER_PORT", "8000"))
    uvicorn.run(create_app(offline=args.offline), host=host, port=port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="brand-namer",
        description="Generate and score brand names with an OpenAI-compatible model.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run = subparsers.add_parser("run", help="Run the pipeline for a brief")
    run.add_argument("brief", help="Path to a YAML or JSON brief")
    run.add_argument("--out", default="out")
    run.add_argument("--top", type=int, default=12)
    run.add_argument("--offline", action="store_true", help="Use the demo client")
    run.add_argument("--no-domains", action="store_true")
    run.set_defaults(func=lambda args: asyncio.run(_run(args)))

    serve = subparsers.add_parser("serve", help="Start the web interface")
    serve.add_argument("--host")
    serve.add_argument("--port", type=int)
    serve.add_argument("--offline", action="store_true")
    serve.set_defaults(func=_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
