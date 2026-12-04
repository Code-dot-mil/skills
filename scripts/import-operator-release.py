#!/usr/bin/env python3
"""Import a published SkLC Operator kit into this checkout."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

UPSTREAM = "Code-dot-mil/SkLC"
ROOT = Path(__file__).resolve().parents[1]
KIT_DIRECTORIES = ("assessment", "ci", "site", "src", "upstream")
KIT_FILES = (".gitlab-ci.yml", "pyproject.toml", "VERSION")
MANAGED_PATHS = (*KIT_DIRECTORIES, *KIT_FILES)
SPONSOR_FILES = (".gitignore", "README.md")


def run(*args, cwd=ROOT):
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def download(tag, staging):
    release = json.loads(run("gh", "api", f"repos/{UPSTREAM}/releases/tags/{tag}"))
    if release["draft"] or release["tag_name"] != tag:
        raise ValueError(f"{tag} is not a published SkLC release")

    name = f"deployment-kit-operator-{tag[1:]}.zip"
    assets = [asset for asset in release["assets"] if asset["name"] == name]
    if len(assets) != 1 or not re.fullmatch(r"sha256:[0-9a-f]{64}", assets[0].get("digest") or ""):
        raise ValueError(f"Expected exactly one {name} asset with a GitHub SHA-256 digest")

    run("gh", "release", "download", tag, "--repo", UPSTREAM, "--pattern", name, "--dir", str(staging))
    archive = staging / name
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if f"sha256:{digest}" != assets[0]["digest"]:
        raise ValueError(f"Checksum mismatch for {name}")
    return archive


def unpack(archive, destination, version):
    with ZipFile(archive) as kit:
        seen = set()
        for member in kit.infolist():
            path = PurePosixPath(member.filename)
            if (
                not path.parts
                or path.is_absolute()
                or ".." in path.parts
                or "\\" in member.filename
                or path in seen
                or stat.S_ISLNK(member.external_attr >> 16)
                or (
                    path.parts[0] not in KIT_DIRECTORIES
                    and str(path) not in (*KIT_FILES, *SPONSOR_FILES)
                )
            ):
                raise ValueError(f"Unexpected Operator archive entry {member.filename!r}")
            seen.add(path)
        kit.extractall(destination)

    if any(not (destination / path).is_dir() for path in KIT_DIRECTORIES):
        raise ValueError("Operator archive is missing a kit directory")
    if any(not (destination / path).is_file() for path in KIT_FILES):
        raise ValueError("Operator archive is missing a kit file")
    if (destination / "VERSION").read_text().strip() != version:
        raise ValueError("Operator VERSION does not match the requested release tag")


def import_release(tag):
    if run("git", "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Start from a clean checkout")
    if run("git", "status", "--porcelain", "--ignored", "--untracked-files=all", "--", *MANAGED_PATHS):
        raise ValueError("Start from a checkout without ignored files in the kit paths")

    with tempfile.TemporaryDirectory(prefix="operator-import-") as temporary:
        staging = Path(temporary)
        kit = staging / "kit"
        unpack(download(tag, staging), kit, tag[1:])

        patch = ROOT / "scripts/sponsor-rc.patch"
        run("git", "apply", str(patch), cwd=kit)

        for directory in KIT_DIRECTORIES:
            shutil.rmtree(ROOT / directory)
            shutil.copytree(kit / directory, ROOT / directory)
        for file in KIT_FILES:
            shutil.copyfile(kit / file, ROOT / file)

    print(f"Imported {tag}. Review git diff and verify the Pages build before deployment.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="Exact published SkLC release tag, for example v1.3.0")
    args = parser.parse_args()
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?", args.tag):
        parser.error("provide an exact SkLC release tag such as v1.3.0")
    try:
        import_release(args.tag)
    except (OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as error:
        print(f"Import failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
