"""Fail closed on CI lock syntax, bootstrap drift and installed package drift."""
from __future__ import annotations

import argparse
from importlib import metadata
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LINE = re.compile(r"([a-z0-9][a-z0-9_.-]*)==([^\s;*]+)((?: --hash=sha256:[0-9a-f]{64})+)")
VERSION = re.compile(r"[0-9][a-zA-Z0-9.+!_-]*")
BOOTSTRAP = {"pip", "setuptools"}


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_lock(text):
    packages = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = LINE.fullmatch(line)
        if not match:
            raise ValueError(f"Unhashed, non-exact or unsupported CI lock line: {line[:100]}")
        name, version, hashes = match.groups()
        if not VERSION.fullmatch(version):
            raise ValueError(f"Invalid exact version for {name}")
        name = normalize(name)
        if name in packages:
            raise ValueError(f"Duplicate locked distribution: {name}")
        digests = hashes.split()
        if len(set(digests)) != len(digests):
            raise ValueError(f"Duplicate file hash: {name}")
        packages[name] = (version, frozenset(digests))
    if not packages:
        raise ValueError("Empty CI lock")
    return packages


def validate_bootstrap(full, bootstrap):
    if set(bootstrap) != BOOTSTRAP or any(full.get(n) != v for n, v in bootstrap.items()):
        raise ValueError("Bootstrap must contain exactly the hash-pinned pip and setuptools from the full lock")


def compare_versions(full, installed):
    expected = {name: pair[0] for name, pair in full.items()}
    if expected != installed:
        missing = sorted(expected.keys() - installed.keys())
        extra = sorted(installed.keys() - expected.keys())
        changed = sorted(name for name in expected.keys() & installed.keys()
                         if expected[name] != installed[name])
        raise ValueError(f"CI lock graph drift: missing={missing}, extra={extra}, changed={changed}")


def installed_versions():
    result = {}
    for dist in metadata.distributions():
        name = normalize(dist.metadata["Name"])
        if name in result:
            raise ValueError(f"Duplicate installed distribution: {name}")
        result[name] = dist.version
    return result


def load_locks(python):
    folder = ROOT / "requirements" / "ci"
    full = parse_lock((folder / f"python-{python}.txt").read_text(encoding="utf-8"))
    bootstrap = parse_lock((folder / f"bootstrap-python-{python}.txt").read_text(encoding="utf-8"))
    validate_bootstrap(full, bootstrap)
    return full


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", choices=("3.12", "3.14"), required=True)
    parser.add_argument("--installed", action="store_true")
    args = parser.parse_args()
    full = load_locks(args.python)
    if args.installed:
        if ".".join(map(str, sys.version_info[:2])) != args.python:
            raise ValueError("Installed Python does not match the reviewed lock cell")
        if sys.prefix == sys.base_prefix:
            raise ValueError("Installed lock verification requires an isolated venv")
        compare_versions(full, installed_versions())
    print(f"CI lock validated for Python {args.python}: {len(full)} exact distributions; installed={args.installed}")


if __name__ == "__main__":
    main()
