#!/usr/bin/env python3
"""Render and compare Kustomizations from two Git revisions."""

import difflib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

import yaml


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def extract_revision(revision, destination):
    archive = run("git", "archive", "--format=tar", revision, "kubernetes").stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(destination, filter="data")


def kustomizations(root):
    return {p.parent.relative_to(root) for name in ("kustomization.yaml", "kustomization.yml", "Kustomization")
            for p in (root / "kubernetes").rglob(name)}


def redact(value):
    if isinstance(value, dict):
        if value.get("kind") == "Secret" and value.get("apiVersion") == "v1":
            for key in ("data", "stringData"):
                if key in value:
                    value[key] = "<redacted>"
        for child in value.values():
            redact(child)
    elif isinstance(value, list):
        for child in value:
            redact(child)


def render(root, path):
    if path not in kustomizations(root):
        return []
    try:
        output = run("kustomize", "build", "--enable-helm", str(root / path)).stdout
        documents = list(yaml.safe_load_all(output))
    except (subprocess.CalledProcessError, yaml.YAMLError) as error:
        # Rendered manifests and command output may contain secrets; do not log them.
        raise RuntimeError(f"Failed to render {path}; check its manifests and chart availability.") from error
    for document in documents:
        redact(document)
    return yaml.safe_dump_all(documents, sort_keys=True, allow_unicode=True).splitlines(keepends=True)


def main():
    if len(sys.argv) != 4:
        sys.exit("Usage: kustomize_diff.py BASE_REV MERGE_REV OUTPUT_FILE")
    base_rev, merge_rev, output_file = sys.argv[1:]
    with tempfile.TemporaryDirectory(prefix="kustomize-diff-") as temp:
        base, merged = Path(temp) / "base", Path(temp) / "merged"
        base.mkdir()
        merged.mkdir()
        extract_revision(base_rev, base)
        extract_revision(merge_rev, merged)
        paths = sorted(kustomizations(base) | kustomizations(merged))
        changes = []
        for path in paths:
            print(f"Rendering {path}", flush=True)
            before, after = render(base, path), render(merged, path)
            diff = "".join(difflib.unified_diff(before, after, fromfile=f"base/{path}", tofile=f"merge/{path}"))
            if diff:
                changes.append(diff)
        report = "\n".join(changes) if changes else "No rendered Kustomize differences found.\n"
        Path(output_file).write_text(report, encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Kustomize diff failed: {error}", file=sys.stderr)
        sys.exit(1)
