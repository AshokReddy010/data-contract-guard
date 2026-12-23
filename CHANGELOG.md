# Changelog

## 1.1.0 (23 December 2026)

- Python 3.11 or later (3.10 reached end of life in October 2026); code modernised for 3.11.
- Licence metadata as an SPDX expression, which setuptools requires from February 2027.
- Dependency audits with pip-audit, CodeQL static analysis and weekly Dependabot updates; a security policy.
- CI on current versions of the GitHub Actions it uses.

## 1.0.0 (18 October 2026)

First release.

- `contract-guard validate`: columns, types, keys, ranges, allowed values, patterns, business rules and freshness,
  with failing rows as examples and CI-friendly exit codes.
- `contract-guard infer`: drafts a contract from a sample of the data.
- `contract-guard diff`: classifies contract changes as breaking or not and checks the version bump.
- A composite GitHub Action, and a browser playground that runs the real package in Pyodide.
