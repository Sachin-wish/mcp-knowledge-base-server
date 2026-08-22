---
title: Deploying to Production
tags: [deploy, production, ci, runbook]
department: engineering
updated: 2025-11-02
---

# Deploying to Production

Production deploys happen **Tuesday and Thursday, 10:00–12:00 UTC**, via the
`main` branch only. Hotfixes outside the window require on-call approval.

## Standard deploy

1. Merge your PR into `main`. CI runs the full test suite (~12 min).
2. CI builds and pushes a container image tagged `main-<short-sha>`.
3. Open the `deploy-prod` workflow in GitHub Actions and select the image tag.
4. The workflow performs a rolling deploy across the three app pods. Watch
   the `#deploys` Slack channel for progress.
5. Verify on https://status.example.com that error rate and p95 latency stay
   flat for 10 minutes.

## Rollback

If anything looks wrong, run the `rollback-prod` workflow with the previous
image tag. Rollback takes ~3 minutes and does not touch the database.
Never roll back across a schema migration — page the DBA on call instead.

## Database migrations

Migrations must be **backwards-compatible** (expand-migrate-contract).
Additive changes ship with the deploy; destructive changes ship in a
follow-up release at least one week later.
