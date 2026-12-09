---
doc_id: HB-006
title: Auth Gateway
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-02
owner: Identity Team
---
# Auth Gateway

auth-gateway is the single entry point for all public API traffic. It signs users in, validates tokens, applies rate limits and routes requests to backend services.

- **Repository:** `quillfield/auth-gateway` (Go)
- **Owner:** Identity Team (#team-identity)
- **Code review:** changes need **two approvals**, one from the Identity Team.

## Tokens

- Access tokens are JWTs signed with RS256, valid for **15 minutes**.
- Refresh tokens are valid for **30 days** and rotate on every use. Reusing an old refresh token revokes the whole token family.
- Signing keys rotate every 90 days; the public keys are published at `/.well-known/jwks.json`.

## API keys

Merchants integrating with the API use API keys instead of user tokens. Keys start with `qf_live_` (production) or `qf_test_` (sandbox). Keys are stored hashed; they can be shown only once, at creation.

## Rate limiting

The gateway enforces the limits described in [Rate limiting](../api/rate-limiting.md) using a token bucket in Redis.

## Errors

Authentication errors use the `QF-AUTH` codes listed in [Error codes](../api/error-codes.md). The most common is `QF-AUTH-4011` (expired access token), which clients fix by refreshing the token.
