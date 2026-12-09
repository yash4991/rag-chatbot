---
doc_id: HB-002
title: Development Environment Setup
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-10
owner: Developer Experience
---
# Development Environment Setup

Most engineers are productive within half a day. If any step takes more than 30 minutes, ask in #dev-experience.

## Prerequisites

Install these through Self Service (do not download them from the internet):

- Homebrew, Git and Docker Desktop
- The `qf` command-line tool (see [qf CLI](../tools/qf-cli.md))

## Bootstrap

```bash
qf bootstrap
```

`qf bootstrap` installs the language toolchains at the versions the platform uses:

| Toolchain | Version | Used by |
| --- | --- | --- |
| Go | 1.25 | orders-service, auth-gateway |
| JDK (Temurin) | 21 | payments-service |
| Python | 3.12 | inventory-service, data jobs |
| Node.js | 22 LTS | storefront, notification-service |

It also configures Git commit signing, installs the gitleaks pre-commit hook and logs you in to the internal package registry.

## Running services locally

```bash
qf dev up orders-service
```

This starts the service with its dependencies (Postgres, Redis, Kafka) in Docker, loads seed data and prints the local URL. `qf dev up --all` starts the whole platform but needs at least 24 GB of memory for Docker.

## Common problems

- **`qf bootstrap` fails with "registry 401"**: your registry token expired. Run `qf login`.
- **Port 5432 already in use**: stop any local Postgres with `brew services stop postgresql`.
- **Kafka container keeps restarting**: increase Docker Desktop memory to at least 8 GB.
