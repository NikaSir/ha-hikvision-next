"""Validate the actual HA fixture environment; no compatibility stubs."""
from importlib import metadata
import sys

LEGACY = "pytest-homeassistant-custom-component"
REPLACEMENT = "pytest-homeassistant"
ENVIRONMENTS = {
    "3.12": {"homeassistant": "2024.11.0", LEGACY: "0.13.181",
             "josepy": "1.15.0", "xmltodict": "1.0.4"},
    "3.14": {"homeassistant": "2026.10.4", LEGACY: "0.13.375",
             "habluetooth": "9.0.0", "xmltodict": "1.1.1",
             "PyTurboJPEG": "2.6.1"},
}


def validate_installed(python, get_version=metadata.version):
    if python not in ENVIRONMENTS:
        raise ValueError(f"Unreviewed Python cell: {python}")
    for package, expected in ENVIRONMENTS[python].items():
        actual = get_version(package)
        if actual != expected:
            raise ValueError(f"{package}: installed {actual}, expected {expected}")
    try:
        get_version(REPLACEMENT)
    except metadata.PackageNotFoundError:
        pass
    else:
        raise ValueError("Overlapping HA fixture frameworks installed")


def actual_smoke(python):
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    if python == "3.12":
        from josepy import ComparableX509
        from acme import challenges
        api = ComparableX509
        if challenges is None:
            raise ValueError("ACME import failed")
    elif python == "3.14":
        from habluetooth.util import recover_adapter
        api = recover_adapter
    else:
        raise ValueError(f"Unreviewed Python cell: {python}")
    if not all(callable(symbol) for symbol in (HomeAssistant, MockConfigEntry, api)):
        raise ValueError("Required real fixture/compatibility API is not callable")


if __name__ == "__main__":
    python = ".".join(map(str, sys.version_info[:2]))
    validate_installed(python)
    actual_smoke(python)
    print(f"Installed versions and real fixture API checks passed for Python {python}.")
