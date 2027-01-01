# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Test copy of the `ai-gateway` platform repository (upstream: `DeepuMM/ai-gateway`). It mirrors upstream `main` plus the
model-onboarding stages under test. A stage proven here is offered upstream, so keep changes small and close to
upstream's files.

Read first: `docs/model-onboarding.md` (the onboarding design) and `docs/stage-test-wiring.md` (what differs from
upstream for testing only). `README.md` and `gateway/README.md` are upstream's reference for the gateway.

## Commands

CI (`.github/workflows/ci.yml`) runs these, with Python 3.12 and Terraform 1.14.9. None needs Azure.

```bash
pip install -r scripts/requirements.txt
python -m compileall -q gateway/scripts scripts

# each stack: gateway/terraform/gateway-policies, gateway/terraform/platform-deployment
S=gateway/terraform/platform-deployment
terraform -chdir=$S fmt -check -recursive
terraform -chdir=$S init -backend=false -input=false
terraform -chdir=$S validate
terraform -chdir=$S test                                  # mocked plan tests
terraform -chdir=$S test -filter=tests/plan.tftest.hcl    # one test file
```

There are no Python unit tests. Try the intake offline by passing the issue text:
`ISSUE_BODY="$(cat request.md)" python scripts/intake.py check` (also `render <dir>` and `summary`).

The workflow `stage2-policy-test` (run by hand) calls changed policy fragments on the sandbox gateway under temporary
names, then removes them.

## Architecture

**Deployment.** A merge to `main` deploys to dev: `gateway/foundry-accounts/` and its Terraform stack through
`model-platform-deployment`, the policy fragments and their stack through `gateway-policy-deployment`. The second can't
run here on purpose: `CONTENT_SAFETY_ACCOUNT` is not set, so this repository can't replace the shared sandbox policies.

**Onboarding.** `model-pipeline.yml` is the parent and decides which stages run; each stage is a reusable workflow:

1. Business approval happens in ServiceNow, which then creates an issue with the label `intake`.
2. `model-intake.yml` and `scripts/intake.py` check it, write
   `gateway/foundry-accounts/<account>/models/<model>/` on `intake/<n>-<model>` and open the pull request.
3. A person reviews and merges it. `model-platform-deployment` deploys it, as for any change.
4. `model-stage-deployment.yml` follows that run and sets the result on the issue. It deploys nothing.

New stages are added to the parent as jobs, without changing the existing ones.

**Contract with ServiceNow.** The issue headings (`LABELS` and `OPTIONAL` in `intake.py`) and the `onboarding:*` labels
are read and written by ServiceNow. Change them on both sides together. Only the GitHub account in the variable
`SERVICENOW_LOGIN` can create or edit a request, also for manual runs.

**Region** decides the hosting account (`account.yaml`). A region without an account waits; never fall back to another.

## Rules that are easy to break

- The sandbox gateway is shared with the `ai-gateway` fork. Registry entries and kill switches are named after the
  model, so a model onboarded here must not have the name of a model there.
- Everything in `docs/stage-test-wiring.md` is for testing only and must not go upstream. Update that page when you add
  another difference.
- This repository has no `governance.yaml`, evaluation, validation or retirement: those exist only in the fork.
- Every section of an API, operation or product policy starts with `<base />`, before any comment: Azure Policy denies
  it otherwise. A fragment file's root element is `<fragment>`.
