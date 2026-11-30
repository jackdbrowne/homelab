#!/usr/bin/env python3
"""Display the complete redacted diff in per-component Actions log groups."""

import json
from pathlib import Path
import sys
import uuid


def command_text(value):
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def main(report_path):
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    if not report:
        print("No rendered Kustomize differences found.")
        return

    for item in report:
        marker = uuid.uuid4().hex
        print(f"::group::{command_text(item['path'])}")
        # Diff content can contain text that resembles a GitHub workflow command.
        print(f"::stop-commands::{marker}")
        print(item["diff"], end="" if item["diff"].endswith("\n") else "\n")
        print(f"::{marker}::")
        print("::endgroup::")


if __name__ == "__main__":
    main(sys.argv[1])
