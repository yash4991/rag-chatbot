---
doc_id: HB-017
title: Testing Strategy
department: Engineering
acl_groups: [engineering]
updated_at: 2025-12-15
owner: Engineering Enablement
---
# Testing Strategy

## Test pyramid

| Level | What it tests | Where it runs | Target time |
| --- | --- | --- | --- |
| Unit | One function or class, no network | Every commit | Under 2 minutes |
| Integration | One service with real Postgres/Redis/Kafka (Testcontainers) | Every pull request | Under 10 minutes |
| Contract | API and event contracts between services (Pact) | Every pull request | Under 5 minutes |
| End-to-end | Key user journeys on staging (checkout, refund, sign-in) | After each staging deploy | Under 15 minutes |

## Coverage

New and changed code must have at least **80% line coverage**. Coverage of the whole repository is reported but does not block merges.

## Contract tests

Consumers publish Pact contracts to the Pact Broker. A provider cannot deploy if it breaks a contract that a consumer has in production. Use `qf pact can-i-deploy <service>` to check before a release.

## Flaky tests

A test that fails and then passes on retry is flaky. Flaky tests are quarantined automatically after 3 flaky failures in 7 days and a ticket is created for the owning team, who must fix or delete the test within **10 business days**.

## Test data

Never use production data in tests. Use the factories in each repository or the seed data loaded by `qf dev up`.
