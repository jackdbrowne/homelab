#!/usr/bin/env python3
"""Reject immutable Wiki.js Job updates and mismatched network policy."""

import subprocess
import sys

import yaml


def read_yaml(ref, path):
    content = subprocess.check_output(["git", "show", f"{ref}:{path}"], text=True)
    return yaml.safe_load(content)


def validate(base_job, new_job, policy):
    old_name = base_job["metadata"]["name"]
    new_name = new_job["metadata"]["name"]
    if old_name == new_name and base_job["spec"]["template"] != new_job["spec"]["template"]:
        raise ValueError("Wiki.js setup Job template changed: use a new Job name and update the NetworkPolicy selector.")

    allowed_names = {
        peer.get("podSelector", {}).get("matchLabels", {}).get("batch.kubernetes.io/job-name")
        for rule in policy["spec"].get("ingress", [])
        for peer in rule.get("from", [])
        if "namespaceSelector" not in peer
        and any(port.get("protocol", "TCP") == "TCP" and port.get("port") == 3000 for port in rule.get("ports", []))
    }
    if new_name not in allowed_names:
        raise ValueError(f"Wiki.js NetworkPolicy must allow setup Job {new_name} on TCP port 3000.")


def main():
    base, merge = sys.argv[1:]
    job_path = "kubernetes/services/wiki/setup-job.yaml"
    policy_path = "kubernetes/services/wiki/network-policy.yaml"
    try:
        validate(read_yaml(base, job_path), read_yaml(merge, job_path), read_yaml(merge, policy_path))
    except ValueError as error:
        sys.exit(str(error))
    print("Wiki.js setup Job and NetworkPolicy are consistent.")


if __name__ == "__main__":
    main()
