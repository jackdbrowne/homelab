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
        play = play.replace("/var/lib/homelab-bootstrap", "{{ playbook_dir }}/{{ inventory_hostname }}.stage")
        self.write("provisioning.yaml", play)
        for name in ("bootstrap_state", "bootstrap_checkpoint"):
            content = (ROOT / f"tasks/{name}.yaml").read_text()
            content = content.replace("/var/lib/homelab-bootstrap", "{{ playbook_dir }}/{{ inventory_hostname }}.stage")
            content = content.replace("    owner: root\n    group: root\n", "")
            content = content.replace("checkpoint.stat.uid == 0", "checkpoint.stat.uid == " + str(os.getuid()))
            content = content.replace("k3s kubectl", "/usr/bin/true")
            content = content.replace("{{ lookup('pipe', 'git -C ' ~ (playbook_dir | quote) ~ ' rev-parse HEAD') }}", "fixture")
            self.write(f"tasks/{name}.yaml", content)
        self.write("roles/k3s_server/tasks/bootstrap_token.yaml", """
- set_fact:
    random_token: bootstrap-fixture
  when: inventory_hostname == groups['server'][0]
""")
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
        skew = (ROOT / "roles/k3s_prereq/tasks/skew.yaml").read_text()
        self.write("roles/k3s_prereq/tasks/skew.yaml", """
- set_fact:
    k3s_control_planes:
      stdout_lines:
        - "first {{ peer_version | default(k3s_version) }}"
        - "second {{ running | default(k3s_version) }}"
""" + skew[skew.index("- name: Require every"):])
        server = (ROOT / "roles/k3s_server/tasks/main.yaml").read_text()
        join = server[server.index("- name: Use the bootstrap token"):server.index("- name: Check for an interrupted")]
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
    k3s_pending:
      stat:
        exists: "{{ interrupted | default(false) }}"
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

    def test_reject_unavailable_tags(self):
        for tag in ("kube_vip", "charts", "helm,typo"):
            with self.subTest(tag=tag):
                self.assertIn("Select helm", self.play("--tags", tag, fails=True))

    def test_limited_run_rejects_empty_selection(self):
        result = self.play("--limit", "second", "--skip-tags", "helm,k3s,cilium_cli", fails=True)
        self.assertIn("explicitly select --tags gateway_api", result)
        self.assertNotIn("HEALTH_first_second", result)

    def test_bootstrap_retries_failed_kubeconfig_merge(self):
        # Redirect every path and kubectl invocation into the disposable fixture.
        self.write("provisioning.yaml", """
- hosts: first
  gather_facts: false
  roles: [k3s_server]
""")
        self.write("server/k3s.yaml", "default\n")
        self.write("client/config", "original\n")
        self.write("kubectl", """#!/bin/sh
if [ "$2" = view ]; then
    if [ -f "$(dirname "$0")/fail" ]; then exit 1; fi
    echo merged
fi
""")
        (self.path / "kubectl").chmod(0o700)
        task = (ROOT / "roles/k3s_server/tasks/kubeconfig.yaml").read_text()
        task = task.replace("/etc/rancher/k3s", str(self.path / "server"))
        task = task.replace("~/.kube", str(self.path / "client")).replace("$HOME/.kube", str(self.path / "client"))
        task = task.replace("'kubectl'", f"'{self.path}/kubectl'").replace(" kubectl config ", f" {self.path}/kubectl config ")
        task = task.replace(" | ansible.utils.ipwrap", "").replace("delegate_to: 127.0.0.1", "")
        self.write("roles/k3s_server/tasks/main.yaml", task)
        args = dict(kubeconfig=str(self.path / "client/config.new"), cluster_context="fixture",
                    k3s_server_api_endpoint="127.0.0.1", k3s_server_api_port=6443)
        self.write("fail", "")
        result = self.play(fails=True, **args)
        self.assertIn("Merge with any existing kubeconfig", result)
        self.assertEqual((self.path / "client/config").read_text(), "original\n")
        (self.path / "fail").unlink()
        (self.path / "client/config.new").unlink()
        self.play(provision_resume=True, **args)
        self.assertEqual((self.path / "client/config.new").read_text(), "fixture\n")
        self.assertEqual((self.path / "client/config").read_text(), "merged\n")

    def test_reject_skew_with_excluded_peer(self):
        result = self.play("--limit", "second", "--tags", "k3s", peer_version="v1.28.0+k3s1",
                           running="v1.29.0+k3s1", fails=True)
        self.assertIn("Finish the previous minor rollout", result)

    def setup_vip_rollout(self):
        self.write("provisioning.yaml", """
- hosts: first
  gather_facts: false
  roles: [k3s_server]
""")
        self.write("roles/k3s_server/tasks/main.yaml", """
- import_tasks: vip_rollout.yaml
- template:
    src: kube-vip.pod.yaml.j2
    dest: "{{ playbook_dir }}/vip.yaml"
- import_tasks: vip_ready.yaml
  when: vip_pending.stat.exists
""")
        pod = "spec: {containers: [{image: vip, args: [old]}]}\n"
        self.write("vip.yaml", pod)
        self.write("roles/k3s_server/templates/kube-vip.pod.yaml.j2", pod.replace("old", "new"))
        for task, response in (("vip_rollout", "old"), ("vip_ready", "{{ observation }}")):
            path = f"roles/k3s_server/tasks/{task}.yaml"
            content = (ROOT / path).read_text()
            content = content.replace("/var/lib/rancher/k3s/agent/pod-manifests", "{{ playbook_dir }}")
            content = content.replace("src: {{ playbook_dir }}/kube-vip.yaml", 'src: "{{ playbook_dir }}/vip.yaml"')
            content = content.replace("/etc/rancher/k3s/.kube-vip-pending", str(self.path / "pending"))
            start = content.index("  ansible.builtin.command:")
            end = content.index("  register:", start)
            content = content[:start] + f'  ansible.builtin.command: "/bin/echo {response}"\n' + content[end:]
            self.write(path, content.replace("retries: 36", "retries: 1", 1).replace("delay: 5", "delay: 0"))

    def test_interrupted_vip_rollout(self):
        self.setup_vip_rollout()
        self.play(observation="old vip true", fails=True)
        self.assertEqual((self.path / "pending").read_text(), "old")
        self.assertIn("new", (self.path / "vip.yaml").read_text())
        self.play(observation="old vip true", fails=True)
        self.assertTrue((self.path / "pending").exists())
        self.assertIn("HEALTH_first_second", self.play(observation="new vip true"))
        self.assertFalse((self.path / "pending").exists())
        self.assertNotIn("HEALTH_first_second", self.play(observation="new vip true"))

    def test_vip_config_replacement_requires_new_ready_pod(self):
        self.setup_vip_rollout()
        for observation in ("old vip true", "new vip false", "new wrong true"):
            with self.subTest(observation=observation):
                output = self.play(observation=observation, fails=True)
                self.assertIn("Require a new Ready mirror pod", output)
                self.assertNotIn("HEALTH_first_second", output)
        self.assertIn("HEALTH_first_second", self.play(observation="new vip true"))

    def test_pending_restart(self):
        result = self.play("--limit", "second", "--tags", "k3s", interrupted=True)
        self.assertIn("service state → restarted", result)

    def checkpoint(self, host, stage, stale=False):
        import hashlib
        identity = json.dumps(["fixture", ["first", "second"], host, host])
        digest = hashlib.sha256(identity.encode()).hexdigest()
        path = self.path / f"{host}.stage"
        path.write_text(json.dumps({"id": "stale" if stale else digest, "stage": stage}))
        path.chmod(0o600)

    def test_resume_requires_checkpoint(self):
        result = self.play(provision_resume=True, provision_bootstrap=True,
                           mock_state=str(self.path / "missing"), fails=True)
        self.assertIn("No bootstrap checkpoint", result)

    def test_resume_rejects_stale_checkpoint(self):
        self.checkpoint("first", "prepared", stale=True)
        self.checkpoint("second", "prepared")
        result = self.play(provision_bootstrap=True, provision_resume=True, fails=True)
        self.assertIn("Resume only the same checkout", result)

    def test_resume_after_download_interruption(self):
        self.checkpoint("first", "started")
        self.checkpoint("second", "prepared")
        result = self.play(provision_bootstrap=True, provision_resume=True)
        self.assertNotIn("RUN_cluster", result)
        self.assertNotIn("RUN_helm_first", result)
        self.assertIn("JOIN_SOURCE_OK", result)
        self.assertIn("RUN_helm_second", result)
        self.assertIn("BOOTSTRAP_CRDS", result)
        self.assertFalse(list(self.path.glob("*.stage")))

    def test_resume_rejects_argocd_handoff(self):
        for host in ("first", "second"):
            self.checkpoint(host, "started")
        path = self.path / "tasks/bootstrap_state.yaml"
        path.write_text(path.read_text().replace("/usr/bin/true", "/bin/echo"))
        result = self.play(provision_bootstrap=True, provision_resume=True, fails=True)
        self.assertIn("Refuse to replay bootstrap", result)
        self.assertNotIn("BOOTSTRAP_CRDS", result)

    def test_resume_charts_only(self):
        for host in ("first", "second"):
            self.checkpoint(host, "started")
        result = self.play(provision_bootstrap=True, provision_resume=True)
        self.assertNotIn("RUN_cluster", result)
        self.assertNotIn("RUN_helm", result)
        self.assertIn("BOOTSTRAP_CRDS", result)
        self.assertIn("RUN_GATEWAY_first", result)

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
