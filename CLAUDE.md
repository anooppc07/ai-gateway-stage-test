# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Test copy of the `ai-gateway` platform repository (upstream: `DeepuMM/ai-gateway`). It mirrors upstream `main` plus the
model-onboarding stages under test. A stage proven here is offered upstream, so keep changes small and close to
upstream's files.

Read `docs/ARCHITECTURE.md` before exploring files. `README.md` is long: find the heading, then read only that section.
Rules for a folder are in `.claude/rules/` and load when you open a matching file.

## Commands

CI runs these with Python 3.12 and Terraform 1.14.9. None needs Azure. There are no Python unit tests.

```bash
pip install -r scripts/requirements.txt
python -m compileall -q gateway/scripts scripts

S=gateway/terraform/platform-deployment      # and gateway/terraform/gateway-policies
terraform -chdir=$S fmt -check -recursive
terraform -chdir=$S init -backend=false -input=false
terraform -chdir=$S validate
terraform -chdir=$S test                     # one file: -filter=tests/plan.tftest.hcl
```

## Invariants

- A merge to `main` deploys to dev, which is the sandbox. `python scripts/release_plan.py dev --base HEAD~1` shows what a
  commit would deploy.
- What `docs/stage-test-wiring.md` lists is for testing only and must not go upstream. Update that page when you add
  another difference.
- The sandbox gateway is shared with the `ai-gateway` fork. A model onboarded here must not have the name of a model
  there: registry entries and kill switches are named after the model.
- Business approval happens in ServiceNow before a request reaches this repository.
- There is no `governance.yaml`, evaluation, validation or retirement here: those exist only in the fork.
