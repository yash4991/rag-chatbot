---
doc_id: HB-014
title: API Versioning and Deprecation
department: Engineering
acl_groups: [engineering]
updated_at: 2025-09-22
owner: Architecture Group
---
# API Versioning and Deprecation

## Versions

The public API is versioned in the URL: `/v1/...`, `/v2/...`. The current version is **v2**. v1 is deprecated and will be removed on **30 June 2027**.

## What counts as a breaking change

Breaking changes need a new major version:

- Removing or renaming a field or endpoint
- Changing a field's type or format
- Adding a new required request field
- Changing the meaning of an error code

Non-breaking changes can ship in the current version at any time: new endpoints, new optional fields, new response fields and new error codes.

## Deprecation process

1. Announce the deprecation in the API changelog and email affected merchants.
2. Add the `Deprecation` and `Sunset` headers to responses from the deprecated endpoint.
3. Keep the deprecated version working for at least **12 months** after the announcement.
4. Two weeks before removal, run a "brown-out": return errors for 1 hour per day so remaining clients notice.

## Tracking usage

The API usage dashboard in Grafana shows requests per version and per merchant. Contact merchants still on a deprecated version 90 days and 30 days before the sunset date.
