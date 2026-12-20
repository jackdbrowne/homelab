#!/usr/bin/env python3
"""Regression tests for selecting components and comparing PR merge revisions."""

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("kustomize_diff.py")
spec = importlib.util.spec_from_file_location("kustomize_diff", SCRIPT)
diff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diff)


class MergeDiffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        fake = self.bin / "kustomize"
        fake.write_text('#!/bin/sh\ncat "$3/manifest.yaml"\n')
        fake.chmod(0o755)
        self.previous_dir = Path.cwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, self.previous_dir)
        self.env = patch.dict(os.environ, {"PATH": f"{self.bin}:{os.environ['PATH']}"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.git("checkout", "-qb", "main")
        self.component("a", "initial-a")
        self.component("b", "initial-b")
        self.commit("initial")

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True).stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def component(self, name, value):
        path = self.repo / "kubernetes" / name
        path.mkdir(parents=True, exist_ok=True)
        (path / "kustomization.yaml").write_text("resources: [manifest.yaml]\n")
        (path / "manifest.yaml").write_text(f"apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: {name}\ndata:\n  value: {value}\n")

    def test_behind_base_only_renders_pr_component(self):
        self.git("checkout", "-qb", "feature")
        self.component("a", "feature-a")
        self.commit("feature change")
        self.git("checkout", "-q", "main")
        self.component("b", "updated-on-main")
        base = self.commit("advance main")
        self.git("merge", "--no-ff", "-qm", "test merge", "feature")
        merge = self.git("rev-parse", "HEAD")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            result = diff.compare_revisions(base, merge)
        self.assertEqual([entry["path"] for entry in result], ["kubernetes/a"])
        self.assertIn("feature-a", result[0]["diff"])
        self.assertNotIn("updated-on-main", result[0]["diff"])
        self.assertNotIn("kubernetes/b", output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as stale_output:
            stale_result = diff.compare_revisions(f"{base}^", merge)
        self.assertEqual(stale_result, result)
        self.assertIn("using the merge's first parent", stale_output.getvalue())

    def test_added_removed_and_renamed_components(self):
        base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "feature")
        self.git("mv", "kubernetes/a", "kubernetes/c")
        self.component("d", "added")
        self.git("rm", "-qr", "kubernetes/b")
        self.commit("add remove and rename")
        self.git("checkout", "-q", "main")
        self.git("merge", "--no-ff", "-qm", "test merge", "feature")
        result = diff.compare_revisions(base, "HEAD")
        self.assertEqual({entry["path"] for entry in result}, {"kubernetes/a", "kubernetes/b", "kubernetes/c", "kubernetes/d"})

    def test_unowned_shared_file_renders_all_components(self):
        components = {Path("kubernetes/a"), Path("kubernetes/b")}
        with patch.object(diff, "kustomizations", side_effect=[components, components]):
            result = diff.affected_components(Path("base"), Path("merge"), {Path("kubernetes/shared.yaml")})
        self.assertEqual(result, components)

    def test_no_kubernetes_changes_does_not_render(self):
        base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "feature")
        (self.repo / "other.txt").write_text("changed\n")
        self.commit("non-kubernetes change")
        self.git("checkout", "-q", "main")
        self.git("merge", "--no-ff", "-qm", "test merge", "feature")
        with patch.object(diff, "render", side_effect=AssertionError("unexpected render")):
            self.assertEqual(diff.compare_revisions(base, "HEAD"), [])


if __name__ == "__main__":
    unittest.main()
