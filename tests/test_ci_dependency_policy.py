"""Protect the validated HA test environments from independent dependency bumps.

Also runnable with unittest before pytest initializes Home Assistant fixtures.
"""
from pathlib import Path
import unittest

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version
import yaml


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


if __name__ == "__main__":
    unittest.main()
