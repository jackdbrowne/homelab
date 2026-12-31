"""Exercise the dispatcher and version guards with local mock roles and binaries."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ANSIBLE_DIR = Path(__file__).resolve().parents[1]


class UpgradeDispatcherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'bin').mkdir()
        mock = self.root / 'bin' / 'k3s'
        mock.write_text(
            '#!/bin/sh\n'
            'echo called >> "$MOCK_K3S_LOG"\n'
            'if [ "$1" = --version ]; then printf "k3s version %s\\n" "$FAKE_INSTALLED"; '
            'else case "$*" in *kube-vip-*) printf "%s" "$FAKE_VIP" ;; '
            '*gateways.gateway.networking.k8s.io*) printf "%s" "$FAKE_GATEWAY" ;; '
            '*) printf "%s" "$FAKE_RUNNING" ;; esac; fi\n'
        )
        mock.chmod(0o755)
        (self.root / 'ansible.cfg').write_text('[defaults]\n')
        (self.root / 'inventory.yaml').write_text(
            'server:\n  hosts:\n'
            '    first: {ansible_connection: local, ansible_become: false, k3s_server_vip_enabled: true}\n'
            '    second: {ansible_connection: local, ansible_become: false, k3s_server_vip_enabled: true, k3s_version: v1.37.9+k3s1}\n'
            '    third: {ansible_connection: local, ansible_become: false, k3s_server_vip_enabled: false, sysctl_params: {example: 7}}\n'
        )
        tasks = self.root / 'roles' / 'test_server' / 'tasks'
        tasks.mkdir(parents=True)
        (tasks / 'upgrade_preflight.yaml').write_text(
            '---\n- debug: {msg: preflight}\n'
            '- fail: {msg: "simulated preflight failure"}\n'
            '  when: fail_preflight | default(false) | bool and inventory_hostname == "second"\n'
        )
        (tasks / 'upgrade.yaml').write_text(
            '---\n- include_role: {name: test_defaults, public: true}\n'
            '- assert: {that: "k3s_version == upgrade_k3s_version"}\n'
            '- debug: {msg: "UPGRADED {{ inventory_hostname }} vip={{ k3s_server_vip_enabled }} version={{ upgrade_k3s_version }} sysctl={{ sysctl_params | default({}) }}"}\n'
            '- fail: {msg: "simulated failure"}\n'
            '  when: fail_second | default(false) | bool and inventory_hostname == "second"\n'
        )
        cluster = self.root / 'roles' / 'test_cluster' / 'tasks'
        cluster.mkdir(parents=True)
        (cluster / 'upgrade_preflight.yaml').write_text(
            '---\n- debug: {msg: cluster-preflight}\n'
            '- fail: {msg: "simulated cluster preflight failure"}\n'
            '  when: fail_cluster_preflight | default(false) | bool\n'
        )
        default_role = self.root / 'roles' / 'test_defaults'
        (default_role / 'tasks').mkdir(parents=True)
        (default_role / 'defaults').mkdir()
        (default_role / 'tasks' / 'main.yaml').write_text('---\n[]\n')
        (default_role / 'defaults' / 'main.yaml').write_text('---\nk3s_version: v1.37.1+k3s1\n')
        (cluster / 'upgrade.yaml').write_text('---\n- debug: {msg: "CLUSTER UPGRADE {{ inventory_hostname }}"}\n')
        helm = self.root / 'bin' / 'helm'
        helm.write_text('#!/bin/sh\nprintf "version.BuildInfo{Version:%s}\\n" "$FAKE_HELM"\n')
        helm.chmod(0o755)
        self.env = os.environ.copy()
        self.env.update(
            ANSIBLE_CONFIG=str(self.root / 'ansible.cfg'),
            ANSIBLE_LOCAL_TEMP=str(self.root / 'local'),
            ANSIBLE_REMOTE_TEMP=str(self.root / 'remote'),
            ANSIBLE_ROLES_PATH=str(self.root / 'roles') + os.pathsep + str(ANSIBLE_DIR / 'roles'),
            ANSIBLE_NOCOLOR='1',
            PATH=str(self.root / 'bin') + os.pathsep + os.environ.get('PATH', ''),
            MOCK_K3S_LOG=str(self.root / 'calls'),
            FAKE_INSTALLED='v1.37.1+k3s1',
            FAKE_RUNNING='v1.37.1+k3s1',
            FAKE_HELM='v4.3.2',
            FAKE_VIP='ghcr.io/kube-vip/kube-vip:v1.3.1',
            FAKE_GATEWAY='v1.7.0',
        )

    def tearDown(self):
        self.tmp.cleanup()

    def play(self, path, extra=None, env=None):
        args = ['ansible-playbook', '-i', str(self.root / 'inventory.yaml'), str(path)]
        if extra is not None:
            args += ['-e', json.dumps(extra)]
        environ = self.env.copy()
        environ.update(env or {})
        return subprocess.run(args, env=environ, text=True, capture_output=True, check=False)

    def test_empty_and_invalid_selections_do_no_upgrade_work(self):
        for roles, success in [([], True), (['not-a-role'], False), (['helm', 'helm'], False), ('helm', False)]:
            with self.subTest(roles=roles):
                result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {'upgrade_roles': roles})
                self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
                self.assertFalse((self.root / 'calls').exists(), result.stdout)
                self.assertNotIn('TASK [Reconcile the pinned Helm binary]', result.stdout)

    def test_invalid_role_scope_fails_before_upgrade_work(self):
        result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {
            'upgrade_roles': ['test_server'],
            'upgrade_role_registry': [{'name': 'test_server', 'scope': 'unknown'}],
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / 'calls').exists())
        self.assertNotIn('UPGRADED ', result.stdout)

    def test_k3s_preflight_refuses_an_agent_inventory(self):
        with (self.root / 'inventory.yaml').open('a') as inventory:
            inventory.write('agent:\n  hosts:\n    agent1: {ansible_connection: local}\n')
        play = self.root / 'agents.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: true\n'
            '  vars:\n    k3s_version: v1.37.1+k3s1\n'
            '  tasks:\n    - ansible.builtin.import_role: {name: k3s_server, tasks_from: upgrade_preflight}\n'
        )
        result = self.play(play)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Agent upgrades are not implemented', result.stdout)
        self.assertFalse((self.root / 'calls').exists())

    def test_selected_role_runs_serially_and_stops_on_failure(self):
        result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {
            'upgrade_roles': ['test_server'],
            'upgrade_role_registry': [{'name': 'test_server', 'scope': 'server'}],
            'upgrade_restore_plan_confirmed': True,
            'fail_second': True,
        })
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('UPGRADED first', result.stdout)
        self.assertIn('simulated failure', result.stdout)
        self.assertNotIn('UPGRADED third', result.stdout)

    def test_inventory_overrides_survive_dispatch(self):
        result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {
            'upgrade_roles': ['test_server'],
            'upgrade_role_registry': [{'name': 'test_server', 'scope': 'server'}],
            'upgrade_restore_plan_confirmed': True,
        })
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('UPGRADED first vip=True', result.stdout)
        self.assertIn('UPGRADED second vip=True version=v1.37.9+k3s1', result.stdout)
        self.assertIn("UPGRADED third vip=False version=v1.37.1+k3s1 sysctl={'example': 7}", result.stdout)

    def test_preflight_failure_stops_before_any_upgrade(self):
        result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {
            'upgrade_roles': ['test_server'],
            'upgrade_role_registry': [{'name': 'test_server', 'scope': 'server'}],
            'upgrade_restore_plan_confirmed': True,
            'fail_preflight': True,
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('simulated preflight failure', result.stdout)
        self.assertNotIn('UPGRADED ', result.stdout)

    def test_cluster_preflight_failure_precedes_server_changes(self):
        result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {
            'upgrade_roles': ['test_server', 'test_cluster'],
            'upgrade_role_registry': [
                {'name': 'test_server', 'scope': 'server'},
                {'name': 'test_cluster', 'scope': 'cluster'},
            ],
            'upgrade_restore_plan_confirmed': True,
            'fail_cluster_preflight': True,
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('simulated cluster preflight failure', result.stdout)
        self.assertNotIn('UPGRADED ', result.stdout)

    def test_cluster_role_runs_once_without_server_role(self):
        result = self.play(ANSIBLE_DIR / 'upgrade.yaml', {
            'upgrade_roles': ['test_cluster'],
            'upgrade_role_registry': [{'name': 'test_cluster', 'scope': 'cluster'}],
            'upgrade_restore_plan_confirmed': True,
        })
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count('CLUSTER UPGRADE '), 1)
        self.assertNotIn('UPGRADED ', result.stdout)

    def test_helm_guard_rejects_downgrades_and_unknown_versions(self):
        play = self.root / 'helm-preflight.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: false\n'
            '  vars:\n    helm_install_dir: "' + str(self.root / 'bin') + '"\n'
            '    helm_version: v4.3.3\n'
            '  tasks:\n    - ansible.builtin.import_tasks: "'
            + str(ANSIBLE_DIR / 'roles/helm/tasks/upgrade_preflight.yaml') + '"\n'
        )
        for current, success in [('v4.3.2', True), ('v4.3.3', True), ('v4.4.0', False), ('unknown', False)]:
            with self.subTest(current=current):
                result = self.play(play, env={'FAKE_HELM': current})
                self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def test_helm_preflight_rejects_non_executable_binary(self):
        (self.root / 'bin' / 'helm').chmod(0o644)
        play = self.root / 'helm-permissions.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: false\n'
            '  vars:\n    helm_install_dir: "' + str(self.root / 'bin') + '"\n'
            '    helm_version: v4.3.3\n'
            '  tasks:\n    - ansible.builtin.import_tasks: "'
            + str(ANSIBLE_DIR / 'roles/helm/tasks/upgrade_preflight.yaml') + '"\n'
        )
        result = self.play(play)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Helm must be an executable regular file', result.stdout)
        self.assertNotIn('TASK [Read the installed Helm version]', result.stdout)

    def test_gateway_guard_rejects_downgrades_and_unknown_versions(self):
        play = self.root / 'gateway-preflight.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: false\n'
            '  vars:\n    upgrade_api_endpoint: 127.0.0.1\n'
            '    upgrade_api_port: 6443\n    upgrade_gateway_api_version: v1.7.0\n'
            '  tasks:\n    - ansible.builtin.import_role: {name: gateway_api, tasks_from: upgrade_preflight}\n'
        )
        for current, success in [('v1.6.0', True), ('v1.7.0', True), ('v1.8.0', False), ('unknown', False)]:
            with self.subTest(current=current):
                result = self.play(play, env={'FAKE_GATEWAY': current})
                self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def test_vip_guard_rejects_downgrades_and_unknown_images(self):
        play = self.root / 'vip-preflight.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: false\n'
            '  vars:\n    upgrade_api_endpoint: 127.0.0.1\n'
            '    upgrade_api_port: 6443\n    k3s_server_vip_enabled: true\n'
            '    k3s_server_vip_interface: ens18.30\n'
            '  tasks:\n    - ansible.builtin.import_role: {name: kube_vip, tasks_from: upgrade_preflight}\n'
        )
        for current, success in [
            ('ghcr.io/kube-vip/kube-vip:v1.3.0', True),
            ('ghcr.io/kube-vip/kube-vip:v1.3.1', True),
            ('ghcr.io/kube-vip/kube-vip:v1.3.2', False),
            ('unknown', False),
        ]:
            with self.subTest(current=current):
                result = self.play(play, env={'FAKE_VIP': current})
                self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def test_k3s_preflight_also_checks_the_vip_image(self):
        play = self.root / 'k3s-vip-preflight.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: true\n'
            '  vars:\n    upgrade_api_endpoint: 127.0.0.1\n'
            '    upgrade_api_port: 6443\n    upgrade_k3s_version: v1.37.1+k3s1\n'
            '    k3s_server_vip_enabled: true\n    k3s_server_vip_interface: ens18.30\n'
            '  tasks:\n    - ansible.builtin.import_role: {name: k3s_server, tasks_from: upgrade_preflight}\n'
        )
        result = self.play(play, env={'FAKE_VIP': 'ghcr.io/kube-vip/kube-vip:v1.3.2'})
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('requested image is a downgrade', result.stdout)

    def test_k3s_guard_accepts_safe_versions_and_rejects_downgrades_and_skips(self):
        play = self.root / 'preflight.yaml'
        play.write_text(
            '---\n- hosts: server\n  gather_facts: true\n'
            '  vars:\n    upgrade_api_endpoint: 127.0.0.1\n'
            '    upgrade_api_port: 6443\n    upgrade_k3s_version: v1.37.1+k3s1\n    k3s_server_vip_enabled: false\n'
            '  tasks:\n    - ansible.builtin.import_tasks: "'
            + str(ANSIBLE_DIR / 'roles/k3s_server/tasks/upgrade_preflight.yaml') + '"\n'
        )
        cases = [
            ('v1.37.1+k3s1', 'v1.37.1+k3s1', True),
            ('v1.37.1+k3s2', 'v1.37.1+k3s1', False),
            ('v1.37.1+k3s1', 'v1.37.1+k3s2', False),
            ('v1.35.9+k3s1', 'v1.35.9+k3s1', False),
            ('v1.36.9+k3s2', 'v1.36.9+k3s2', True),
            ('not-a-version', 'v1.37.1+k3s1', False),
        ]
        for installed, running, success in cases:
            with self.subTest(installed=installed, running=running):
                result = self.play(play, env={'FAKE_INSTALLED': installed, 'FAKE_RUNNING': running})
                self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
