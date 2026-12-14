"""Build the Claude Desktop extension on any supported Python platform."""

from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    packaging_dir = Path(__file__).resolve().parent
    root = packaging_dir.parents[1]
    output = root / "dist" / "claude-live-cam.mcpb"
    output.parent.mkdir(exist_ok=True)

    with TemporaryDirectory(dir=output.parent) as staging:
        bundle = Path(staging) / output.name
        with ZipFile(bundle, "w", ZIP_DEFLATED) as archive:
            archive.write(packaging_dir / "manifest.json", "manifest.json")
            archive.write(packaging_dir / "main.py", "server/main.py")
            archive.write(root / "LICENSE", "LICENSE")
            for module in sorted((root / "claude_live_cam").glob("*.py")):
                archive.write(module, f"server/claude_live_cam/{module.name}")
        bundle.replace(output)

    print(f"Built {output}")


if __name__ == "__main__":
    main()
