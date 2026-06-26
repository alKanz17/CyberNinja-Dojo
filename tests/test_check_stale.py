#!/usr/bin/env python3
"""Tests for build.py --check-stale and --max-stale-bytes flags."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

# Add parent dir to import build.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402


class TestCheckStale(unittest.TestCase):
    """Test suite for the diagnostic stale-check feature."""

    def setUp(self):
        """Create a temporary diagnostic directory with sample artifacts."""
        self.tmpdir = Path(tempfile.mkdtemp())
        self.orig_diagnostic_dir = build.DIAGNOSTIC_DIR
        build.DIAGNOSTIC_DIR = self.tmpdir

        # Create some stale artifacts
        self._touch("build-aabbccdd.logd", 1024)  # 1 KiB
        self._touch("build-aabbccdd.json", 512)    # 0.5 KiB
        self._touch("build-11223344-part001.logd", 2048)
        self._touch("build-11223344-part002.logd", 2048)
        self._touch("build-11223344.json", 256)

    def tearDown(self):
        build.DIAGNOSTIC_DIR = self.orig_diagnostic_dir
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _touch(self, name: str, size: int):
        p = self.tmpdir / name
        p.write_bytes(b"x" * size)

    # --- Tests ---

    def test_stale_detected_when_no_threshold(self):
        """Default threshold (0) should fail when any stale artifacts exist."""
        rc = build.check_stale(max_bytes=0)
        self.assertEqual(rc, 1, "check_stale should return 1 when stale artifacts exceed 0 bytes")

    def test_stale_within_threshold(self):
        """Should pass when total stale bytes are under the threshold."""
        rc = build.check_stale(max_bytes=6 * 1024)  # 6 KiB > our ~5.8 KiB total
        self.assertEqual(rc, 0, "check_stale should return 0 when stale bytes are within threshold")

    def test_stale_exceeds_threshold(self):
        """Should fail when total stale bytes exceed the threshold."""
        rc = build.check_stale(max_bytes=512)  # 512 bytes < our total
        self.assertEqual(rc, 1, "check_stale should return 1 when stale bytes exceed threshold")

    def test_no_stale_when_dir_empty(self):
        """Should pass when no stale artifacts exist."""
        for f in self.tmpdir.iterdir():
            f.unlink()
        rc = build.check_stale(max_bytes=0)
        self.assertEqual(rc, 0, "check_stale should return 0 when directory is empty")

    def test_current_commit_artifacts_not_counted(self):
        """Artifacts matching the current commit ID should be ignored."""
        # Simulate current commit artifacts
        commit = build.current_commit_id()
        self._touch(f"build-{commit}.logd", 99999)
        self._touch(f"build-{commit}.json", 99999)
        # These large current-commit files should NOT be counted
        rc = build.check_stale(max_bytes=512)
        self.assertEqual(rc, 1, "current commit artifacts should not affect stale count")

    def test_non_diagnostic_files_ignored(self):
        """Non-diagnostic files in the directory should be ignored."""
        self._touch("README.md", 99999)
        self._touch("NOTES.txt", 99999)
        rc = build.check_stale(max_bytes=512)
        self.assertEqual(rc, 1, "non-diagnostic files should not affect stale count; "
                                "stale artifacts still exist")


if __name__ == "__main__":
    unittest.main()
