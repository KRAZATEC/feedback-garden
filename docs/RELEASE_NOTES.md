# Feedback Garden 0.2.0

## Changes

- Optional creator accounts with integer credits, effort, convex costs, limited liability, grace periods, exits and scheduled replacements. Separate original-cohort retention and active supply.
- New creator ledger in Evolution Timeline. Configure economic rules in Policy Workshop, branch payout and cost assumptions in Intervention Lab and compare fixed or credit-based sweeps in Trade-off Studio.
- Per-creator slate caps with fallback counts. Empty catalogs preserve inactive, empty and offered session counts.
- SQLite schema 2 adds metric digests. Restore and verify commands check saved state. Old runs remain available for replay and export.
- The Python wheel now includes the compiled studio. Updated release fixtures, ten-seed experimental evidence, a generated request contract, worker crash tests and installation checks accompany the build.

## Use the package

From the project root on Windows, create a new environment in an unused directory. The compiled studio runs without Node. The first installation may download Python and dependencies.

```powershell
uv venv --python 3.12 .garden-release
uv pip install --python .garden-release\Scripts\python.exe -r docs/runtime-requirements.txt dist/feedback_garden-0.2.0-py3-none-any.whl
.garden-release\Scripts\garden.exe serve
```

Use one server on port 51483. For the existing checkout, Start Garden.cmd launches the source installation. See [audit evidence](RELEASE_AUDIT.md) and [model rules](ADR-002.md).

## Licensing rebuild

The rebuilt 0.2.0 wheel includes the [Apache 2.0 license](../LICENSE), [project notice](../NOTICE) and [third-party terms](../THIRD_PARTY_NOTICES.txt) under its distribution metadata. The running studio serves the third-party terms at /THIRD_PARTY_NOTICES.txt. After frontend dependency updates, review frontend/dist/THIRD_PARTY_NOTICES.txt against the upstream licenses and update the root copy before packaging. The release check uses the installed npm dependencies to verify the included texts.

