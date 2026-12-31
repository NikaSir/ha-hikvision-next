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
The captured graph alone is not a hash-verified lock. The stage 2 candidate
uses the per-cell locks below; security, drift and gate review remain separate.
No HA change implied.


## Stage 2: hash-locked reproduction candidate

Baseline source: `43d8a75b6cb68761ce9d39e9fa8d6e9c5c1f9875`, successful main CI: 52968329072; HACS 52968328997.
The candidate deliberately preserves the previously observed HA, fixture, Python
minor, direct requirements, compatibility boundaries and all test scenarios.
The lock versions come from that run's exact `pip inspect` and `pip freeze --all`
and each distribution SHA-256 comes from official PyPI release metadata
(`https://pypi.org/pypi/{name}/{version}/json`). The lock restricts compatible
Linux x86_64 wheels, or an exact source archive when no compatible wheel exists.
No blanket upgrade or runtime dependency change is included.

A separate bootstrap lock installs the pinned pip and setuptools, with the same
hashes and versions as the full lock. The full installation uses
`--require-hashes --no-build-isolation` with disabled pip cache, so legacy
source-only packages are built with the pinned setuptools backend instead of
implicitly downloading new build tools. Setuptools 84.2.1 is included explicitly
where absent in the old graph; every other baseline version is preserved.
The source archive is verified, not a byte-identical build of the resulting wheel.
Target runner, Python patch, native package versions and action references
remain separately reviewed observations, not locked system images.

The workflow validates lock syntax before installation, hash-verifies the
bootstrap, installs the full lock, runs `pip check`, rejects any extra/missing
or different installed distribution, and runs unchanged real-API smoke,
functional tests and existing gates. Both pip install reports, the final
pip inspect/freeze and JUnit results are retained. The test job checks out
without persisting its Git credential; no production HA config or secrets
are needed.

Update process: review security alerts independently of automated version
proposals; capture a candidate resolution on the intended Python/runner;
review direct/transitive/native/installer and action diffs, compatibility
constraints and upstream release metadata; derive exact per-cell SHA-256
locks and matching bootstrap pins from trusted source release metadata;
run the full candidate matrix and retain all evidence before approval.
A lock must not be automatically regenerated in ordinary CI, and a
Dependabot update that changes a requirement must not bypass lock review.
If a baseline contains a reported vulnerable dependency, assess CI-only
exposure and plan an isolated compatible migration. A green hash-lock
reproduction is not a security clearance. Keep CI-DEP-03 and related
acceptance checks unverified or failed until separately reviewed.
For rollback, revert the CI-only candidate to the prior validated main
revision; do not install or change an HA integration.
