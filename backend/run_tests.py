#!/usr/bin/env python3
"""Run all tests directly."""

import subprocess
import sys

result = subprocess.run(
    ["python3", "-m", "pytest", "tests/", "-v", "--tb=short"],
    capture_output=True,
    text=True,
)

print(result.stdout)
if result.returncode != 0:
    print("STDERR:", result.stderr, file=sys.stderr)
    sys.exit(result.returncode)
