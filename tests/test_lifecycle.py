import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


MAIN = Path(__file__).resolve().parent.parent / "main.py"

FAKE_TOR = """#!/usr/bin/env python3
import sys
import time
from pathlib import Path

lines = Path(sys.argv[sys.argv.index("-f") + 1]).read_text().splitlines()
options = dict(line.split(" ", 1) for line in lines)
hostname = Path(options["HiddenServiceDir"]) / "hostname"
hostname.write_text("example.onion")
print("Bootstrapped 100% (done)", flush=True)
time.sleep(60)
"""


class LifecycleTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        fake = base / "bin" / "tor"
        fake.parent.mkdir()
        fake.write_text(FAKE_TOR)
        fake.chmod(0o755)
        self.share = base / "share"
        self.share.mkdir()
        self.keys = base / "state" / "onionserve" / "share"
        self.env = os.environ | {
            "XDG_STATE_HOME": str(base / "state"),
            "PATH": f"{fake.parent}:{os.environ['PATH']}",
        }
        self.addCleanup(self.run_command, "stop")

    def run_command(self, *args:str) -> str:
        result = subprocess.run(
            [sys.executable, str(MAIN), *args],
            env=self.env, capture_output=True, text=True, timeout=60,
        )
        return result.stdout + result.stderr

    def test_start_status_stop(self) -> None:
        output = self.run_command("start", str(self.share))
        self.assertIn("http://example.onion", output)
        self.assertIn("example.onion", self.run_command("status"))
        again = self.run_command("start", str(self.share))
        self.assertIn("Already running", again)
        self.assertIn("Stopped", self.run_command("stop"))
        self.assertFalse(self.keys.exists())
        self.assertIn("Not running", self.run_command("status"))


if __name__ == "__main__":
    unittest.main()
