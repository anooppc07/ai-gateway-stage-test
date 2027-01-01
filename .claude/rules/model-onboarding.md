---
paths:
  - ".github/workflows/model-*.yml"
  - "scripts/intake.py"
  - "docs/model-onboarding.md"
  - "gateway/foundry-accounts/**"
---

# Model onboarding

- The issue headings (`LABELS` and `OPTIONAL` in `scripts/intake.py`) and the `onboarding:*` labels are the contract with
  ServiceNow. Change both sides together, and `docs/model-onboarding.md` with them.
- Only the GitHub account in the variable `SERVICENOW_LOGIN` can create or edit a request, also for manual runs.
- The requested region decides the hosting account (`account.yaml`). A region without an account waits; never fall back
  to another one.
- `model-stage-deployment.yml` deploys nothing. It reports on the `model-platform-deployment` run of the merged commit.
