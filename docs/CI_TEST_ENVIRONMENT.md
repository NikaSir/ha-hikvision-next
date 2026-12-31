# Reviewed CI test environments (draft adoption)

The accepted PR #30 is the baseline. Its main run 52727985176 and HACS run
52727985247 succeeded at 5447fb17d596e5e9ce8e20257f6fec2feb31633c.
Runtime integration requirements and version are unchanged.

| Role | Python | Home Assistant | Legacy fixture | Compatibility | Native |
| --- | --- | --- | --- | --- | --- |
| Minimum | 3.12 | 2024.11.0 | 0.13.181 | josepy 1.15.0; xmltodict minimum 1.0.4 | No additional declared package |
| Current | 3.14 | 2026.10.4 | 0.13.375 | habluetooth 9.0.0; PyTurboJPEG 2.6.1 | libturbojpeg0 |

Review constraints with the repository maintainer (owner proposal, pending
acceptance). Review date: 2026-12-30. josepy >=2 breaks the ACME/ComparableX509
API expected by the minimum stack; habluetooth >=10 removes recover_adapter
expected by the current fixture. Evidence: accepted PR #30 and preceding PR #29.
Remove only following reviewed migration that passes real API checks and the
full applicable CI. Maintain existing scoped Dependabot rules and independently
review relevant security alerts and routine updates.

Each candidate uses an isolated venv, performs the existing marker-specific
installation and manifest-minimum override, captures the installed graph, runs
pip check and actual imports for both cells, then the full pytest suite. JUnit
and -ra retain identifiers and reasons for skips, which still require reviewed
cross-cell coverage. Native package version and checked-out SHA are retained.
The captured graph is not a hash-verified lock. Per-cell locks and security,
drift and gate reviews remain separate acceptance work. No HA change implied.
