"""Build a Docker-free Lambda ZIP and an S3-backed SAM template."""

import argparse
import stat
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import yaml

ROOT = Path(__file__).resolve().parents[1]
MAX_UNCOMPRESSED = 250 * 1024 * 1024


def node_for(mapping, key):
    return next(value for name, value in mapping.value if name.value == key)


def update_mapping(mapping, key, value):
    mapping.value = [(name, data) for name, data in mapping.value if name.value != key]
    if value is not None:
        mapping.value.append((yaml.compose(key), yaml.compose(value)))


def template_for_zip(destination):
    template = yaml.compose((ROOT / "template.yaml").read_text(encoding="utf-8-sig"))
    parameters = node_for(template, "Parameters")
    update_mapping(parameters, "ArtifactBucket", "{Type: String}")
    update_mapping(parameters, "ArtifactKey", "{Type: String}")
    resources = node_for(template, "Resources")
    for name, handler in (("Api", "api_handler"), ("Recovery", "recovery_handler")):
        function = node_for(resources, name)
        update_mapping(function, "Metadata", None)
        properties = node_for(function, "Properties")
        update_mapping(properties, "ImageConfig", None)
        update_mapping(properties, "PackageType", "Zip")
        update_mapping(properties, "Runtime", "python3.13")
        update_mapping(properties, "Handler", "backend.aws_entry." + handler)
        update_mapping(properties, "CodeUri", "Bucket: !Ref ArtifactBucket\nKey: !Ref ArtifactKey")
    destination.write_text(yaml.serialize(template), encoding="utf-8")


def build_archive(dependencies, destination):
    files = {path.relative_to(dependencies).as_posix(): path
             for path in dependencies.rglob("*")
             if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"}
    files.update({f"backend/{path.name}": path for path in (ROOT / "backend").glob("*.py")})
    total = sum(path.stat().st_size for path in files.values())
    if total > MAX_UNCOMPRESSED:
        raise SystemExit(f"Lambda ZIP expands to {total:,} bytes. Use the container deployment.")
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=5) as archive:
        for name, path in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=5)
    with ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise SystemExit("The Lambda ZIP checksum failed.")
    print(f"{destination.name}: {destination.stat().st_size:,} compressed / {total:,} expanded bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".aws-sam" / "zip")
    parser.add_argument("--dependencies", type=Path, help="Reuse an existing Linux x86_64 CPython 3.13 wheel target.")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batchpilot-lambda-") as directory:
        dependencies = args.dependencies or Path(directory)
        if not args.dependencies:
            subprocess.run([
                "uv", "pip", "install", "--python-version", "3.13",
                "--python-platform", "x86_64-manylinux_2_34", "--only-binary", ":all:",
                "--target", str(dependencies), "-r", str(ROOT / "backend" / "requirements.txt"),
            ], check=True)
        if not any(dependencies.glob("ortools/**/*.so")):
            raise SystemExit("Linux OR-Tools wheels were not found.")
        build_archive(dependencies, args.output / "batchpilot-lambda.zip")
    template_for_zip(args.output / "template.yaml")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
