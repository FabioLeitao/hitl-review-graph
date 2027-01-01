"""Build the sdist and refuse any file that git does not track (issue #18)."""

from __future__ import annotations

import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

GENERATED = {"PKG-INFO"}


def main() -> int:
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"], text=True).split("\0"))
    with tempfile.TemporaryDirectory() as out:
        subprocess.run(["uv", "build", "--sdist", "--quiet", "-o", out], check=True)
        with tarfile.open(next(Path(out).glob("*.tar.gz"))) as tar:
            packed = {m.name.split("/", 1)[1] for m in tar.getmembers() if m.isfile()}
    bad = sorted(f for f in packed - tracked - GENERATED) + sorted(
        f for f in packed if f.startswith(".claude/")
    )
    for name in bad:
        sys.stderr.write(f"sdist: unexpected file {name}\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
