---
doc_id: HB-027
title: Dependency Updates and Vulnerabilities
department: Engineering
acl_groups: [engineering]
updated_at: 2026-01-15
owner: Platform Security
---
# Dependency Updates and Vulnerabilities

## Automated updates

**Renovate** opens pull requests for dependency updates every Monday. Minor and patch updates with passing CI are merged automatically for libraries on the safe list; major updates always need a human review.

## Vulnerability fix deadlines

Dependency and container image scans run on every pull request and nightly. Fix vulnerabilities within these deadlines, counted from when the scanner reports them:

| Severity (CVSS) | Fix deadline |
| --- | --- |
| Critical (9.0 to 10.0) | 7 days |
| High (7.0 to 8.9) | 30 days |
| Medium (4.0 to 6.9) | 90 days |
| Low (below 4.0) | Next planned update |

If a fix is not available, document a mitigation and request an exception from Platform Security. Exceptions last at most 90 days.

## Adding a new dependency

- Check the licence: MIT, Apache 2.0, BSD and ISC are approved. GPL and AGPL need Legal approval.
- Prefer well-maintained packages (a release in the last 12 months, more than one maintainer).
- Pin exact versions in lock files and commit the lock file.

## Base images

Use the company base images from the internal registry (`registry.quillfield.example/base/...`). They are rebuilt weekly with the latest security patches.
