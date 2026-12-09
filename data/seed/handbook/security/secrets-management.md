---
doc_id: HB-026
title: Secrets Management
department: Engineering
acl_groups: [engineering]
updated_at: 2026-02-04
owner: Platform Security
---
# Secrets Management

Secrets are passwords, API keys, tokens, certificates and encryption keys. They are classified **Restricted** (see POL-SEC-001).

## Where secrets live

- All service secrets are stored in **Vault**.
- Kubernetes workloads receive secrets at start-up through the Vault agent; secrets are never baked into images.
- Engineers' personal work credentials go in 1Password.

## Rules

- Never commit secrets to Git, even to private repositories or in tests.
- Never paste secrets in Slack, Jira, Confluence or AI tools.
- Use separate secrets for dev, staging and production.
- Service credentials (database passwords, API keys to third parties) rotate automatically every **90 days**. Vault dynamic database credentials expire after 24 hours.

## Secret scanning

The gitleaks pre-commit hook (installed by `qf bootstrap`) blocks commits that contain secrets. CI scans every pull request again, and GitHub secret scanning checks the whole organisation.

## If a secret leaks

1. Treat it as a security incident: post in #sec-incidents.
2. **Rotate the secret immediately**; deleting the commit is not enough, because the secret is already in Git history and clones.
3. Check audit logs for any use of the leaked secret.
4. Security decides whether to rewrite Git history.
