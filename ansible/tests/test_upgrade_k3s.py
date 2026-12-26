"""Exercise the K3s no-op and restore-plan gate without a cluster."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

TASKS = Path(__file__).resolve().parents[1] / "tasks/upgrades/k3s.yaml"
VERSION = "v1.37.1+k3s1"


class K3sUpgradeTest(unittest.TestCase):
    def run_play(self, installed=VERSION, running=VERSION):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            binary = root / "bin"
            binary.mkdir()
            mock = binary / "k3s"
            mock.write_text(
                "#!/bin/sh\n"
                "case \"$1\" in\n"
                "  --version) printf 'k3s version %s\\n' \"$MOCK_INSTALLED\" ;;\n"
                "  kubectl) printf '%s' \"$MOCK_RUNNING\" ;;\n"
                "  *) echo 'unexpected mutating command' >&2; exit 99 ;;\n"
                "esac\n"
            )
            mock.chmod(0o755)
            (root / "ansible.cfg").write_text("[defaults]\n")
            (root / "inventory.yaml").write_text(
                "server:\n  hosts:\n    localhost:\n      ansible_connection: local\n"
            )
            (root / "test.yaml").write_text(
                "---\n- hosts: server\n  gather_facts: true\n"
                "  vars:\n    k3s_version: " + VERSION + "\n"
                "    k3s_server_api_endpoint: 127.0.0.1\n"
                "    k3s_server_api_port: 6443\n"
                "  environment:\n"
                "    PATH: '" + str(binary) + ":/usr/bin:/bin'\n"
                "    MOCK_INSTALLED: '" + installed + "'\n"
                "    MOCK_RUNNING: '" + running + "'\n"
                "  tasks:\n    - ansible.builtin.import_tasks: '" + str(TASKS) + "'\n"
            )
            env = os.environ.copy()
            env.update(
                ANSIBLE_CONFIG=str(root / "ansible.cfg"),
                ANSIBLE_LOCAL_TEMP=str(root / "local"),
                ANSIBLE_REMOTE_TEMP=str(root / "remote"),
                ANSIBLE_NOCOLOR="1",
            )
            return subprocess.run(
                ["ansible-playbook", "-i", str(root / "inventory.yaml"), str(root / "test.yaml")],
                env=env, capture_output=True, text=True, check=False,
            )

    def test_matching_versions_do_not_restart(self):
        result = self.run_play()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("changed=0", result.stdout)
        self.assertIn("skipping: [localhost]", result.stdout)

    def test_version_mismatch_requires_restore_plan_before_mutation(self):
        for installed, running in [("v1.36.0+k3s1", VERSION), (VERSION, "v1.36.0+k3s1")]:
            with self.subTest(installed=installed, running=running):
                result = self.run_play(installed=installed, running=running)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Verify independent backups and the restore plan", result.stdout)
                self.assertNotIn("TASK [Save a local etcd snapshot", result.stdout)


if __name__ == "__main__":
    unittest.main()
