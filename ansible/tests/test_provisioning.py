"""Exercise provisioning orchestration with local stand-ins for host operations."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ProvisioningTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.write("ansible.cfg", "[defaults]\ninventory=inventory.yaml\n")
        self.write("inventory.yaml", """
cluster:
  children:
    server:
      hosts:
        first:
        second:
  vars:
    ansible_connection: local
    ansible_remote_tmp: "{{ playbook_dir }}/tmp"
    mock_facts:
      hostname: "{{ inventory_hostname }}"
      architecture: x86_64
    k3s_version: v1.30.1+k3s1
    helm_version: v4.0.0
    helm_install_dir: /fake
    cilium_cli_version: v0.20.3
    gateway_api_version: v1.7.0
""")
        # Keep the real play ordering, conditions, tags and failure handling.
        play = (ROOT / "provisioning.yaml").read_text()
        play = play.replace("become: true", "become: false").replace("ansible_facts.", "mock_facts.")
        play = play.replace("  hosts: server", "  hosts: server\n  gather_facts: false", 1)
        play = play.replace('path: "{{ item }}"', 'path: "{{ mock_state | default(playbook_dir) }}"')
        self.write("provisioning.yaml", play)
        self.write("tasks/monitoring_crds.yaml", "- debug: msg=BOOTSTRAP_CRDS\n")
        for role in ("cluster", "helm", "k3s_prereq", "cilium", "coredns", "sealed_secrets", "argocd"):
            self.write(f"roles/{role}/tasks/main.yaml", f"- debug: msg=RUN_{role}_{{{{inventory_hostname}}}}\n")
        cilium = ROOT / "roles/cilium/tasks"
        cli = (cilium / "cli_preflight.yaml").read_text()
        self.write("roles/cilium/tasks/cli_preflight.yaml", """
- set_fact:
    cilium_cli_probe:
      stdout: "cilium-cli: {{ cli_version | default(cilium_cli_version) }} compiled with go"
""" + cli[cli.index("- name: Extract"):])
        self.write("roles/cilium/tasks/install.yaml", "- debug: msg=RUN_CLI_{{inventory_hostname}}\n")
        self.write("roles/cilium/tasks/gateway_bundle.yaml", "- set_fact: {gateway_resource_count: 2}\n")
        self.write("roles/cilium/tasks/gateway_status.yaml", """
- set_fact:
    gateway_status:
      stdout: "{{ resources | join(' ') }}"
      stdout_lines: "{{ resources }}"
  vars:
    resources:
      - "CustomResourceDefinition gateways.gateway.networking.k8s.io v1.7.0 experimental"
      - "CustomResourceDefinition httproutes.gateway.networking.k8s.io {{ route_version | default('v1.7.0') }} experimental"
""")
        gateway = (cilium / "gateway_preflight.yaml").read_text()
        self.write("roles/cilium/tasks/gateway_preflight.yaml", gateway)
        self.write("roles/cilium/tasks/gateway_patch.yaml", "- debug: msg=PREVIEW_GATEWAY\n")
        self.write("roles/cilium/tasks/gateway_apply.yaml", "- debug: msg=RUN_GATEWAY_{{inventory_hostname}}\n")
        self.write("roles/k3s_server/tasks/preflight.yaml", "- debug: msg=K3S_PREFLIGHT\n")
        self.write("roles/k3s_server/tasks/health.yaml", """
- debug:
    msg: "HEALTH_{{ groups['server'] | join('_') }}"
  when: provision_validated is not defined
- assert:
    that: not fail_health | default(false)
    success_msg: "RECOVERED_{{ inventory_hostname }}"
    fail_msg: UNHEALTHY
  when: provision_validated is defined
""")
        for role in ("helm", "k3s_prereq"):
            # Feed fixture versions into the actual comparison tasks.
            checks = (ROOT / f"roles/{role}/tasks/preflight.yaml").read_text()
            validation = checks.rindex("- name:", 0, checks.index("ansible.builtin.assert:"))
            self.write(f"roles/{role}/tasks/preflight.yaml", """
- set_fact:
    provision_helm:
      stdout: "{{ installed_helm | default(helm_version) }}"
    provision_k3s_installed:
      stdout_lines: ["k3s version {{ installed | default(k3s_version) }}"]
    provision_k3s_running:
      stdout: "{{ running | default(k3s_version) }}"
""" + checks[validation:])
        server = (ROOT / "roles/k3s_server/tasks/main.yaml").read_text()
        join = server[server.index("- name: Use the bootstrap token"):server.index("- name: Write K3s")]
        self.write("roles/k3s_server/tasks/main.yaml", """
- set_fact:
    random_token: bootstrap-fixture
  when: provision_initial_install and inventory_hostname == groups['server'][0]
- set_fact:
    k3s_local_token:
      content: "{{ 'local-fixture' | b64encode }}"
    k3s_server_config: {}
""" + join + """
- assert:
    that: k3s_server_config.token == ('bootstrap-fixture' if provision_initial_install else 'local-fixture')
    success_msg: JOIN_SOURCE_OK
  when: inventory_hostname != groups['server'][0] and k3s_token is not defined
- set_fact:
    k3s_service: {changed: false}
    k3s_server_config_result: {changed: false}
    k3s_registries: {changed: false}
    k3s_kubelet: {changed: "{{ kubelet_changed | default(false) }}"}
- import_tasks: service_state.yaml
""")
        self.write("roles/k3s_server/tasks/service_state.yaml",
                   (ROOT / "roles/k3s_server/tasks/service_state.yaml").read_text())

    def write(self, filename, content):
        dest = self.path / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content)

    def play(self, *args, fails=False, **variables):
        result = subprocess.run(
            ["ansible-playbook", "provisioning.yaml", *args, "-e", json.dumps(variables)],
            cwd=self.path, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env=dict(os.environ, ANSIBLE_CONFIG=str(self.path / "ansible.cfg"), ANSIBLE_NOCOLOR="1"),
            timeout=60,
        )
        self.assertEqual(result.returncode != 0, fails, result.stdout)
        if fails and not variables.get("fail_health"):
            self.assertNotIn("RUN_", result.stdout)
        return result.stdout

    def test_noop_rerun(self):
        result = self.play()
        self.assertEqual(result.count("service state → started"), 2)
        self.assertNotIn("RUN_cluster", result)
        self.assertNotIn("BOOTSTRAP_CRDS", result)
        self.assertLess(result.index("RECOVERED_first"), result.index("RUN_helm_second"))

        self.assertNotIn("RUN_CLI", result)
        self.assertNotIn("RUN_GATEWAY", result)

    def test_cli_per_server(self):
        result = self.play("--tags", "cilium_cli", cli_version="v0.20.2")
        self.assertEqual(result.count("RUN_CLI_"), 2)
        self.assertNotIn("RUN_GATEWAY", result)
        self.assertNotIn("RUN_cilium_", result)

    def test_gateway_mixed_versions_once(self):
        result = self.play("--tags", "gateway_api", route_version="v1.6.0")
        self.assertIn("PREVIEW_GATEWAY", result)
        self.assertEqual(result.count("RUN_GATEWAY_"), 1)
        self.assertNotIn("RUN_CLI", result)
        self.assertNotIn("RUN_cilium_", result)

    def test_missing_gateway_resource(self):
        result = self.play("--tags", "gateway_api", gateway_resource_count=3)
        self.assertEqual(result.count("RUN_GATEWAY_"), 1)

    def test_cli_downgrade(self):
        self.assertIn("cilium_cli_version[1:]", self.play(cli_version="v0.21.0", fails=True))

    def test_gateway_downgrade(self):
        self.assertIn("gateway_api_version[1:]", self.play(route_version="v1.8.0", fails=True))

    def test_check_mode(self):
        result = self.play("--check", "--tags", "cilium_cli,gateway_api",
                           cli_version="v0.20.2", route_version="v1.6.0")
        self.assertIn("update needed = True", result)
        self.assertNotIn("RUN_", result)

    def test_bootstrap(self):
        result = self.play(provision_bootstrap=True, mock_state=str(self.path / "missing"))
        self.assertIn("RUN_cluster_first", result)
        self.assertIn("JOIN_SOURCE_OK", result)
        self.assertIn("BOOTSTRAP_CRDS", result)

    def test_refuse_bootstrap_on_existing_hosts(self):
        self.assertIn("Inspect missing or existing", self.play(provision_bootstrap=True, fails=True))

    def test_missing_install(self):
        self.assertIn("Inspect missing or existing", self.play(mock_state=str(self.path / "missing"), fails=True))

    def test_limit_excludes_first_and_implicit_gateway(self):
        result = self.play("--limit", "second", route_version="v1.6.0")
        self.assertIn("HEALTH_first_second", result)
        self.assertIn("RUN_k3s_prereq_second", result)
        self.assertIn("JOIN_SOURCE_OK", result)
        self.assertIn("RECOVERED_second", result)
        self.assertNotIn("RUN_helm_first", result)
        self.assertNotIn("PREVIEW_GATEWAY", result)
        self.assertNotIn("RUN_GATEWAY", result)

    def test_limited_helm_only(self):
        result = self.play("--limit", "second", "--tags", "helm", running="v1.27.0+k3s1")
        self.assertIn("RUN_helm_second", result)
        self.assertIn("HEALTH_first_second", result)
        self.assertNotIn("RUN_helm_first", result)
        self.assertNotIn("K3S_PREFLIGHT", result)
        self.assertNotIn("RUN_k3s", result)

    def test_limited_explicit_gateway(self):
        result = self.play("--limit", "second", "--tags", "gateway_api", route_version="v1.6.0")
        self.assertIn("RUN_GATEWAY_second", result)
        self.assertNotIn("RUN_helm", result)
        self.assertNotIn("K3S_PREFLIGHT", result)

    def test_limited_bootstrap_rejected(self):
        result = self.play("--limit", "first", provision_bootstrap=True, fails=True)
        self.assertIn("Bootstrap requires every server", result)

    def add_agent(self):
        with (self.path / "inventory.yaml").open("a") as inventory:
            inventory.write("agent:\n  hosts:\n    worker:\n")

    def test_agents_do_not_block_server_tools(self):
        self.add_agent()
        result = self.play("--tags", "helm,cilium_cli", running="v1.27.0+k3s1",
                           cli_version="v0.20.1", mock_state="/does-not-exist")
        self.assertIn("RUN_helm_first", result)
        self.assertIn("RUN_CLI_second", result)
        self.assertNotIn("RUN_helm_worker", result)
        self.assertNotIn("K3S_PREFLIGHT", result)

    def test_bootstrap_rejects_agents(self):
        self.add_agent()
        self.assertIn("no agents", self.play(provision_bootstrap=True, fails=True))

    def test_helm_major_preview(self):
        result = self.play("--check", "--tags", "helm", installed_helm="v3.9.9")
        self.assertIn("apply requires", result)

    def test_limit_does_not_bypass_version_guards(self):
        result = self.play("--limit", "second", "--tags", "k3s", running="v1.28.0+k3s1", fails=True)
        self.assertIn("desired[1]", result)

    def test_stop_on_failed_health_check(self):
        result = self.play(fail_health=True, fails=True)
        self.assertIn("UNHEALTHY", result)
        self.assertNotIn("RUN_helm_second", result)

    def test_skip_helm_keeps_health_checks(self):
        result = self.play("--skip-tags", "helm", fail_health=True, fails=True)
        self.assertIn("UNHEALTHY", result)
        self.assertEqual(result.count("service state → started"), 1)

    def test_helm_major(self):
        self.assertIn("Refusing Helm", self.play(installed_helm="v3.9.9+gabc", fails=True))

    def test_k3s_downgrade(self):
        self.assertIn("current <= desired", self.play(installed="v1.30.1+k3s2", fails=True))

    def test_k3s_minor_skip(self):
        self.assertIn("desired[1]", self.play(running="v1.28.1+k3s1", fails=True))

    def test_runtime_drift(self):
        result = self.play("--tags", "k3s", running="v1.29.1+k3s1", installed_helm="v3.0.0")
        self.assertEqual(result.count("service state → restarted"), 2)
        self.assertNotIn("RUN_helm", result)

    def test_config_drift(self):
        result = self.play(kubelet_changed=True, installed_helm="v3.9.9", provision_allow_helm_major=True)
        self.assertEqual(result.count("service state → restarted"), 2)


if __name__ == "__main__":
    unittest.main()
