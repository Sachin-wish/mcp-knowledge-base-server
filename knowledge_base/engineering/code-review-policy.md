---
title: Code Review Policy
tags: [code-review, git, quality]
department: engineering
updated: 2025-09-20
---

# Code Review Policy

## Requirements

- Every PR needs **at least one approval** from a teammate outside the
  author's immediate pair.
- PRs touching `infra/` or `payments/` need an approval from the owning team.
- CI must be green: lint, type-check, unit tests, and the license scanner.

## Review SLA

- First review within **one business day**.
- If a reviewer is assigned and unresponsive for a day, reassign or ping in
  the team channel — don't let PRs rot.

## Style

- Review the code, not the person. Ask questions instead of making demands.
- Blocking comments start with **"blocking:"**; everything else is advisory
  and the author may merge after replying.
- Large PRs (>400 lines changed) should be split unless they are mechanical
  refactors.
