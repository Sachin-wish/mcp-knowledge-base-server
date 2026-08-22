---
title: On-Call Runbook
tags: [on-call, incident, runbook, alerting]
department: engineering
updated: 2025-12-14
---

# On-Call Runbook

## Rotation

Weekly rotation, handoff Mondays 09:00 UTC. The schedule lives in PagerDuty
("Engineering Primary"). Swaps must be recorded in PagerDuty **before** the
shift starts.

## Severity levels

| Level | Meaning | Response |
|-------|---------|----------|
| SEV1 | Production down or data loss | Ack in 5 min, page secondary, all-hands |
| SEV2 | Major feature degraded | Ack in 15 min, work during shift |
| SEV3 | Minor issue, workaround exists | Ack within 4 hours, ticket it |

## First steps for any alert

1. Acknowledge the page in PagerDuty.
2. Check the Grafana "Service Overview" dashboard.
3. If the alert is `HighErrorRate`, correlate with the latest deploy in
   `#deploys` — 70% of SEV1s are bad deploys; see the Deploying to
   Production doc for rollback steps.
4. Open an incident channel: `#incident-YYYYMMDD-short-name`.
5. Post updates every 15 minutes, even if it's "still investigating".

## Escalation

- Database issues → DBA on call
- Auth/login issues → Identity team lead
- Payments → Payments on call (separate rotation)
