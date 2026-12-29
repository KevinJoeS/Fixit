"""Small maintenance commands. Run: python -m app.cli <command>"""

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
OPENAPI = PROJECT / "docs" / "api" / "openapi.json"
CLIP_REVISION = "342fdf2f67aded64d138ff074745fb4a5d2bba5f"
CLIP_URL = f"https://huggingface.co/Xenova/clip-vit-base-patch16/resolve/{CLIP_REVISION}"
CLIP_FILES = {
    "vision_model_quantized.onnx": (
        "onnx/vision_model_quantized.onnx",
        "44eece4fe5fe4e0359a88268a327adf758633a1aade3917690b952bef1501f96",
    ),
    "text_model_quantized.onnx": (
        "onnx/text_model_quantized.onnx",
        "9106b51e6c663a56b99182ec617c2b3d53577b037e7e24a7717eb78048a0c97a",
    ),
    "tokenizer.json": ("tokenizer.json", "72ed5c96db5729294468543e4bc75fce14ca63f58e37300290189ba1c1e52b85"),
}


def _digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check_rules() -> None:
    from app.diagnostic_rules.loader import load_categories
    from app.services.safety.engine import load_safety_engine
    from app.services.safety.rule_check import check_rule_text

    categories = load_categories()
    check_rule_text(categories, load_safety_engine())
    for category in categories.values():
        print(
            f"{category.name}: {len(category.problems)} problems, {len(category.questions)} questions, "
            f"{len(category.faults)} faults. All references and safety checks passed."
        )


def fetch_clip(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in CLIP_FILES.items():
        target = folder / name
        if target.is_file() and _digest(target) == expected:
            print(f"{name}: already present")
            continue
        print(f"{name}: downloading")
        partial = target.with_suffix(".part")
        urllib.request.urlretrieve(f"{CLIP_URL}/{remote}", partial)  # noqa: S310 - fixed https URL
        if _digest(partial) != expected:
            partial.unlink()
            sys.exit(f"{name}: the checksum does not match, so the file was discarded")
        partial.replace(target)


def export_openapi(target: Path) -> None:
    """Keeps docs/api and the frontend's generated types in step with the code."""
    from app.main import app

    target.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {target}")


def demo(base_url: str) -> None:
    from app.demo import DemoError, fill, http_client

    try:
        lines = fill(http_client(base_url))
    except DemoError as error:
        sys.exit(str(error))
    print("Added sample laptops. The devices, answers and amounts are made up:", *lines, sep="\n  ")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check-rules", help="validate every rule file")
    fetch = commands.add_parser("fetch-clip", help="download the local vision model (about 155 MB)")
    fetch.add_argument("--folder", type=Path, default=PROJECT / "ml" / "models" / "clip-vit-base-patch16")
    export = commands.add_parser("export-openapi", help="write the API description used by the docs and the frontend")
    export.add_argument("--target", type=Path, default=OPENAPI)
    sample = commands.add_parser("demo", help="add sample laptops to an empty FixIt through the running API")
    # Not "localhost": Windows tries its IPv6 address first and loses two seconds with every request.
    sample.add_argument("--url", default="http://127.0.0.1:8000/api")
    arguments = parser.parse_args()
    if arguments.command == "check-rules":
        check_rules()
    elif arguments.command == "export-openapi":
        export_openapi(arguments.target)
    elif arguments.command == "demo":
        demo(arguments.url)
    else:
        fetch_clip(arguments.folder)


if __name__ == "__main__":
    main()
