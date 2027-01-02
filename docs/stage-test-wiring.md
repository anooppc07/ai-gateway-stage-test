# Stage-test repo: what differs from DeepuMM/ai-gateway main

This repository mirrors DeepuMM/ai-gateway `main` plus the model-onboarding stage under test. To deploy to a sandbox that
another repo (anooppc07/ai-gateway) already uses, it differs in **eight places, for testing only. None of this goes upstream.**

| Change | Why |
|---|---|
| `aif-tst-models-3471ad/account.yaml`: environment `dev` -> `unused-in-stage-test` | That is the platform team's test account. Nothing is deployed to it from here. |
| `aif-sbx-models-anyse` added (environment `dev`, one chat model) | The temporary sandbox this repo deploys to while the first one is disabled. |
| `aif-sbx-models-8xz29/account.yaml`: environment `unused-old-sandbox` | The first sandbox account. Its subscription is disabled. |
| `platform-deployment`: catalog API `model-catalog-stagetest`, its path `catalog/models-stagetest`, its title `Model catalog (stage test)`, product title `Platform models (stage test)` | The sandbox APIM already has the fork's catalog and product; an API name and path are unique in an APIM, the sandbox APIM answers 502 to a second API with the same title, and these are fixed in the Terraform. |
| `plan.tftest.hcl`: environment `unused-in-stage-test` | The test checks the models in the platform team's account folder, which isn't `dev` here. |
| `model_smoke.py` tests only this repository's models | The sandbox gateway also has the fork's connected and retired models, which this version of the test reports as failed. |
| `stage2-policy-test.yml`, `scripts/stage2_policy_test.py` | Calls the changed gateway policies in the sandbox under temporary names, so the fork's live policies stay as they are. |
| `CLAUDE.md`, `.claude/`, `docs/ARCHITECTURE.md` | Claude Code set-up for this repository. |

A model onboarded here must not have the name of a model of the fork: the gateway's registry entry and kill switch are
named after the model, so the two repositories would manage the same objects.

Set in GitHub (environment `model-dev`), different from the other repo: `TF_STATE_CONTAINER=tfstate-stagetest` (the state key
`ai-gateway-models-dev.tfstate` is fixed in the workflow) and `MODELS_PRODUCT=platform-models-stagetest`.

Don't set `CONTENT_SAFETY_ACCOUNT` here: without it `gateway-policy-deployment` can't run, so this repository can't replace the
shared gateway policies the fork manages.
