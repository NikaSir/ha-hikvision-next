"""Dependency-free regression tests for exact CI locks."""
import unittest
from scripts import check_ci_lock as lock

HASH = " --hash=sha256:" + "a" * 64
OTHER = " --hash=sha256:" + "b" * 64


class CILockTests(unittest.TestCase):
    def test_hash_and_exact_version_are_required(self):
        for line in ("pip==26.3.1", "pip>=26" + HASH, "pip==26.*" + HASH,
                     "pip==26.3.1 --hash=md5:" + "a"*32,
                     "https://example.invalid/a.whl" + HASH,
                     "--extra-index-url https://example.invalid", "-r other.txt",
                     "pip==26.3.1" + HASH + HASH):
            with self.subTest(line=line), self.assertRaises(ValueError):
                lock.parse_lock(line)

    def test_duplicate_normalized_distribution_is_rejected(self):
        with self.assertRaises(ValueError):
            lock.parse_lock("foo_bar==1" + HASH + "\nfoo-bar==1" + OTHER)

    def test_bootstrap_must_match_exact_hashes_and_versions(self):
        base = lock.parse_lock("pip==26.3.1" + HASH + "\nsetuptools==84.2.1" + OTHER)
        lock.validate_bootstrap(base, base)
        for candidate in ({"pip": base["pip"]},
                          {**base, "wheel": ("1", frozenset({HASH}))},
                          {**base, "pip": ("26.3.2", base["pip"][1])},
                          {**base, "pip": ("26.3.1", frozenset({OTHER}))}):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                lock.validate_bootstrap(base, candidate)

    def test_exact_installed_graph_required(self):
        full = lock.parse_lock("pip==26.3.1" + HASH + "\nsetuptools==84.2.1" + OTHER)
        baseline = {"pip": "26.3.1", "setuptools": "84.2.1"}
        lock.compare_versions(full, baseline)
        for candidate in ({"pip": "26.3.1"}, {**baseline, "wheel": "1"}, {**baseline, "pip": "26.2.2"}):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                lock.compare_versions(full, candidate)

    def test_all_tracked_cells_have_valid_bootstrap_and_actual_ha_fixture(self):
        files = sorted((lock.ROOT / "requirements" / "ci").glob("python-*.txt"))
        self.assertTrue(files)
        for path in files:
            full = lock.load_locks(path.stem.removeprefix("python-"))
            self.assertIn("homeassistant", full)
            self.assertIn("pytest-homeassistant-custom-component", full)
            self.assertNotIn("pytest-homeassistant", full)
            self.assertGreater(len(full), 100)


if __name__ == "__main__":
    unittest.main()
