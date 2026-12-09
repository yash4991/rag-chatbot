---
doc_id: HB-029
title: qf Command-Line Tool
department: Engineering
acl_groups: [engineering]
updated_at: 2026-03-12
owner: Developer Experience
---
# qf Command-Line Tool

`qf` is the internal command-line tool for development, deploys and operations. Install it from Self Service. Update it with `qf update`; it warns you when you are more than two versions behind.

## Common commands

| Command | What it does |
| --- | --- |
| `qf login` | Sign in with SSO; refreshes registry and cluster credentials |
| `qf bootstrap` | Install toolchains, Git hooks and registry access on a new laptop |
| `qf dev up <service>` | Run a service locally with its dependencies |
| `qf dev down` | Stop all local services |
| `qf deploy <service> --env <env>` | Deploy a commit (see the Deploy runbook) |
| `qf deploy status <service>` | Show the current deploy or canary step |
| `qf rollback <service> --env <env>` | Roll back to the previous stable version |
| `qf access request prod --role <role>` | Request just-in-time production access (4 hours) |
| `qf incident declare --sev <1-4>` | Declare an incident and page the on-call engineer |
| `qf logs <service> --env <env>` | Stream logs; add `--grep <text>` to filter |
| `qf logs debug <service> --for 1h` | Turn on debug logging for a limited time |
| `qf flags create <name>` | Create a feature flag in Flagship |
| `qf orders reconcile` | Re-check orders stuck in `pending` |
| `qf pact can-i-deploy <service>` | Check contract tests before deploying |

## Configuration

Settings live in `~/.qf/config.yaml`. The default region is `us-east`; override it per command with `--region eu-west`.

## Getting help

Run `qf <command> --help`, or ask in #dev-experience. Bugs in `qf` itself are reported with `qf feedback`.
