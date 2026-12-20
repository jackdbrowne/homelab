#!/usr/bin/env python3
"""Render and compare Kustomizations from two Git revisions."""

import difflib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

import yaml


class KubernetesLoader(yaml.SafeLoader):
    # PyYAML's YAML 1.1 resolver treats the scalar "=" as a special value tag,
    # which is not used by Kubernetes and has no safe constructor.
    yaml_implicit_resolvers = {
        key: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:value"]
        for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }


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
        documents = list(yaml.load_all(output, Loader=KubernetesLoader))
    except (subprocess.CalledProcessError, yaml.YAMLError) as error:
        # Rendered manifests and command output may contain secrets; do not log them.
        raise RuntimeError(f"Failed to render {path}; check its manifests and chart availability.") from error
    for document in documents:
        redact(document)
    return yaml.safe_dump_all(documents, sort_keys=True, allow_unicode=True).splitlines(keepends=True)


def changed_files(base_rev, merge_rev):
    output = run(
        "git", "diff", "--name-only", "--no-renames", "-z", base_rev, merge_rev,
        "--", "kubernetes/",
    ).stdout
    return {Path(os.fsdecode(name)) for name in output.split(b"\0") if name}


def affected_components(base, merged, files):
    components = kustomizations(base) | kustomizations(merged)
    affected = set()
    for path in files:
        owners = {component for component in components if path.is_relative_to(component)}
        if not owners:
            # Shared files outside component directories may affect multiple builds.
            print(f"Shared Kubernetes input changed: {path}; rendering all components", flush=True)
            return components
        affected.update(owners)
    return affected


def compare_components(base, merged, files):
    paths = sorted(affected_components(base, merged, files))
    changes = []
    for path in paths:
        print(f"Rendering {path}", flush=True)
        before, after = render(base, path), render(merged, path)
        diff = "".join(difflib.unified_diff(before, after, fromfile=f"base/{path}", tofile=f"merge/{path}"))
        if diff:
            changes.append({"path": str(path), "diff": diff})
    return changes


def compare_revisions(base_rev, merge_rev):
    # The event's base SHA can lag behind the synthetic merge when main moves.
    # Use the merge's first parent so upstream changes are never attributed to the PR.
    base_commit = run("git", "rev-parse", "--verify", f"{base_rev}^{{commit}}").stdout.strip()
    merge_base = run("git", "rev-parse", "--verify", f"{merge_rev}^1").stdout.strip()
    if base_commit != merge_base:
        print("Event base differs from the merge base; using the merge's first parent", flush=True)
    base_rev = merge_base.decode("ascii")
    files = changed_files(base_rev, merge_rev)
    if not files:
        return []
    with tempfile.TemporaryDirectory(prefix="kustomize-diff-") as temp:
        base, merged = Path(temp) / "base", Path(temp) / "merged"
        base.mkdir()
        merged.mkdir()
        extract_revision(base_rev, base)
        extract_revision(merge_rev, merged)
        return compare_components(base, merged, files)


def main():
    if len(sys.argv) != 4:
        sys.exit("Usage: kustomize_diff.py BASE_REV MERGE_REV OUTPUT_FILE")
    base_rev, merge_rev, output_file = sys.argv[1:]
    changes = compare_revisions(base_rev, merge_rev)
    Path(output_file).write_text(json.dumps(changes, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Kustomize diff failed: {error}", file=sys.stderr)
        sys.exit(1)
