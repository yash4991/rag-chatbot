---
doc_id: HB-003
title: Accounts and Access
department: Engineering
acl_groups: [engineering]
updated_at: 2026-01-28
owner: Platform Security
---
# Accounts and Access

All access is requested through the **Access Portal**. Requests are approved by the system owner and logged for audit.

## Standard access for engineers

Granted automatically on day 1 based on your team:

- GitHub organisation (team repositories, read access to all internal repositories)
- Jira and Confluence
- Grafana (read-only) and the log search tool
- AWS SSO with read-only access to the **dev** and **staging** accounts

## Production access

Nobody has standing write access to production. Use **just-in-time (JIT) elevation**:

```bash
qf access request prod --role operator --reason "INC-2041 investigate stuck orders"
```

- Elevation lasts **4 hours** and then expires automatically.
- The current on-call lead for the service approves the request.
- Every command run with elevated access is recorded in the audit log.
- During a SEV1 incident, the incident commander can approve elevation for anyone on the incident call.

## Database access

Production databases are only reachable through the bastion with JIT elevation. Read replicas are used for queries; writes to production databases outside migrations need a second engineer watching (pair approval).

## Leaving a team

Your manager files an access review when you change teams. Access you no longer need is removed within 5 business days.
