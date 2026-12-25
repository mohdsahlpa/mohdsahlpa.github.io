"""Exercise the state transitions without a Docker daemon."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

import release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = Path(folder.name) / "state.json"
        self.enterContext(patch.object(release, "STATE", self.state))
        self.enterContext(patch("release.subprocess.run"))
        self.start = self.enterContext(patch("release.activate"))

    def test_manual(self):
        release.release("notes:a")
        release.release("notes:b")
        release.release("rollback")
        self.assertEqual(json.loads(self.state.read_text()),
                         {"current": "notes:a", "previous": "notes:b"})

    def test_first_failure(self):
        self.start.side_effect = subprocess.CalledProcessError(1, "verify")
        with self.assertRaises(subprocess.CalledProcessError):
            release.release("notes:a")
        self.assertFalse(self.state.exists())
        with self.assertRaisesRegex(SystemExit, "No previous"):
            release.release("rollback")

    def test_recovery(self):
        release.release("notes:a")
        before = self.state.read_text()
        self.start.side_effect = [subprocess.CalledProcessError(1, "verify"), None]
        with self.assertRaises(SystemExit) as result:
            release.release("notes:b")
        self.assertEqual(result.exception.code, 2)
        self.assertEqual(self.start.call_args_list[-2:], [call("notes:b"), call("notes:a")])
        self.assertEqual(self.state.read_text(), before)
