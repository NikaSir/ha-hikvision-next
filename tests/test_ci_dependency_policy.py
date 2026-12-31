"""Protect the validated HA test environments from independent dependency bumps.

Also runnable with unittest before pytest initializes Home Assistant fixtures.
"""
from pathlib import Path
import json
import unittest

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version
import yaml
from importlib import metadata
from scripts import check_ci_runtime as runtime
from scripts import check_ci_lock as lock


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "pytest-homeassistant-custom-component"


def requirements_for(name, python):
    result = []
    for line in (ROOT / "requirements.test.txt").read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        requirement = Requirement(line)
        if requirement.name == name and (
            requirement.marker is None
            or requirement.marker.evaluate(
                {"python_version": python, "python_full_version": f"{python}.0"}
            )
        ):
            result.append(requirement)
    return result


class CIDependencyPolicyTests(unittest.TestCase):
    def pinned_version(self, name, python):
        requirements = requirements_for(name, python)
        self.assertEqual(len(requirements), 1, (name, python))
        specifiers = list(requirements[0].specifier)
        self.assertEqual(len(specifiers), 1, (name, python))
        self.assertEqual(specifiers[0].operator, "==", (name, python))
        return Version(specifiers[0].version)

    def test_test_plugin_stays_on_validated_ha_pair(self):
        # Updating either fixture stack requires a deliberate matrix migration.
        for python, expected in (("3.12", "0.13.181"), ("3.14", "0.13.375")):
            with self.subTest(python=python):
                self.assertEqual(self.pinned_version(PLUGIN, python), Version(expected))

    def test_compatibility_pins_respect_python_matrix(self):
        self.assertFalse(requirements_for("habluetooth", "3.12"))
        self.assertFalse(requirements_for("josepy", "3.14"))
        self.assertIn(self.pinned_version("habluetooth", "3.14"), SpecifierSet(">=9,<10"))
        self.assertIn(self.pinned_version("josepy", "3.12"), SpecifierSet(">=1.15,<2"))

    def test_both_cells_require_final_resolver_and_real_smoke(self):
        jobs = yaml.safe_load((ROOT / ".github/workflows/testing.yml").read_text())["jobs"]
        job = jobs["repository-checks"]
        self.assertEqual(job["strategy"]["matrix"]["python-version"], ["3.12", "3.14"])
        steps = job["steps"]
        names = (
            "Create isolated test environment",
            "Install dependencies",
            "Install the manifest minimum for xmltodict",
            "Check test dependency policy",
            "Capture resolved test environment",
            "Verify installed dependencies",
            "Verify real HA fixture API",
            "Run pytest",
            "Retain test dependency evidence",
        )
        named = {step.get("name"): step for step in steps}
        offsets = [steps.index(named[name]) for name in names]
        self.assertEqual(offsets, sorted(offsets))
        for name in names[3:8]:
            self.assertNotIn("if", named[name])
            self.assertNotIn("continue-on-error", named[name])
        self.assertEqual(named[names[5]]["run"], "python -m pip check")
        self.assertEqual(named[names[6]]["run"], "python scripts/check_ci_runtime.py")
        self.assertIn("--junitxml=", named[names[7]]["run"])
        self.assertEqual(named[names[8]]["if"], "${{ always() }}")

    def test_hash_locks_cover_every_active_direct_requirement(self):
        manifest = json.loads((ROOT / "custom_components/hikvision_next/manifest.json").read_text())
        xml_requirement, = [Requirement(r) for r in manifest["requirements"]
                            if Requirement(r).name == "xmltodict"]
        floor, = xml_requirement.specifier
        self.assertEqual(floor.operator, ">=")
        for python in ("3.12", "3.14"):
            locked = lock.load_locks(python)
            marker_env = {"python_version": python, "python_full_version": python + ".0"}
            for line in (ROOT / "requirements.test.txt").read_text().splitlines():
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                requirement = Requirement(line)
                if requirement.marker and not requirement.marker.evaluate(marker_env):
                    continue
                name = lock.normalize(requirement.name)
                with self.subTest(python=python, requirement=line):
                    self.assertIn(name, locked)
                    if python == "3.12" and name == "xmltodict":
                        self.assertEqual(locked[name][0], floor.version)
                    else:
                        self.assertIn(Version(locked[name][0]), requirement.specifier)
            for declaration in manifest["requirements"]:
                requirement = Requirement(declaration)
                self.assertIn(Version(locked[lock.normalize(requirement.name)][0]), requirement.specifier)

    def test_each_matrix_cell_installs_the_reviewed_lock(self):
        job = yaml.safe_load((ROOT / ".github/workflows/testing.yml").read_text())["jobs"]["repository-checks"]
        steps = {step.get("name"): step for step in job["steps"]}
        for python, name in (("3.12", "Install the manifest minimum for xmltodict"), ("3.14", "Install dependencies")):
            with self.subTest(python=python):
                step = steps[name]
                self.assertEqual(step["if"], f"matrix.python-version == '{python}'")
                self.assertIn("--require-hashes --no-build-isolation", step["run"])
                self.assertIn(f"-r requirements/ci/python-{python}.txt", step["run"])
                self.assertNotIn("continue-on-error", step)
        self.assertIn("--require-hashes", steps["Install hash-pinned CI build tools"]["run"])
        self.assertIn("--installed", steps["Check installed hash lock graph"]["run"])

    def test_dependabot_blocks_known_incompatible_ranges(self):
        config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
        pip = [item for item in config["updates"] if item["package-ecosystem"] == "pip"]
        self.assertEqual(len(pip), 1)
        self.assertEqual(pip[0]["directory"], "/")
        self.assertGreater(pip[0]["open-pull-requests-limit"], 0)
        rules = {rule["dependency-name"]: rule for rule in pip[0].get("ignore", [])}
        for name, boundary in (("habluetooth", ">=10"), ("josepy", ">=2")):
            with self.subTest(dependency=name):
                self.assertIn(name, rules)
                self.assertIn(boundary, rules[name]["versions"])
        self.assertIn(PLUGIN, rules)
        self.assertEqual(
            set(rules[PLUGIN]["update-types"]),
            {
                "version-update:semver-major",
                "version-update:semver-minor",
                "version-update:semver-patch",
            },
        )


class InstalledEnvironmentTests(unittest.TestCase):
    def versions(self, python, updates=None):
        values = dict(runtime.ENVIRONMENTS[python])
        values.update(updates or {})

        def get(name):
            if name not in values:
                raise metadata.PackageNotFoundError(name)
            return values[name]
        return get

    def test_both_exact_runtime_cells(self):
        for python in runtime.ENVIRONMENTS:
            with self.subTest(python=python):
                runtime.validate_installed(python, self.versions(python))

    def test_wrong_compatibility_and_fixture_versions_rejected(self):
        for python, changes in (
            ("3.12", {"josepy": "2.0.0"}),
            ("3.14", {"habluetooth": "10.0.0"}),
            ("3.12", {"xmltodict": "1.1.1"}),
            ("3.14", {"homeassistant": "2026.12.0"}),
            ("3.14", {runtime.LEGACY: "0.13.181"}),
            ("3.12", {runtime.REPLACEMENT: "2026.12.0"}),
        ):
            with self.subTest(python=python, changes=changes), self.assertRaises(ValueError):
                runtime.validate_installed(python, self.versions(python, changes))

    def test_missing_package_and_unreviewed_python_rejected(self):
        def missing(name):
            raise metadata.PackageNotFoundError(name)
        with self.assertRaises(metadata.PackageNotFoundError):
            runtime.validate_installed("3.12", missing)
        with self.assertRaises(ValueError):
            runtime.validate_installed("3.13", missing)


if __name__ == "__main__":
    unittest.main()
