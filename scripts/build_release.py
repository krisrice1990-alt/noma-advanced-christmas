"""Build the HACS/manual-install ZIP without including development files."""

from pathlib import Path
import argparse
import json
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "noma_advanced_christmas"


def build(output, tag=None):
    component = ROOT / "custom_components" / DOMAIN
    manifest = json.loads((component / "manifest.json").read_text())
    if tag and tag.removeprefix("v") != manifest["version"]:
        raise SystemExit("Release tag must match manifest version")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for path in sorted(component.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if path.suffix not in {".py", ".json", ".png", ".svg", ".md"}:
                continue
            archive.write(path, path.relative_to(component))
    print(f"Built {output} for {manifest['version']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist/noma-cloud.zip")
    parser.add_argument("--tag")
    args = parser.parse_args()
    build(args.output, args.tag)
