# Stage-test repo: what differs from DeepuMM/ai-gateway main

This repository mirrors DeepuMM/ai-gateway `main` plus the model-onboarding stage under test. To deploy to a sandbox that
another repo (anooppc07/ai-gateway) already uses, it differs in **three places, for testing only. None of this goes upstream.**

| Change | Why |
|---|---|
| `aif-tst-models-3471ad/account.yaml`: environment `dev` -> `unused-in-stage-test` | That is the platform team's test account. Nothing is deployed to it from here. |
| `aif-sbx-models-8xz29/account.yaml` added (environment `dev`) | The sandbox hosting account this repo deploys to. |
| `locals.tf`: `catalog_api = "model-catalog-stagetest"` | The sandbox APIM already has an API `model-catalog`; the name is fixed in the Terraform. |

Set in GitHub (environment `model-dev`), different from the other repo: `TF_STATE_CONTAINER=tfstate-stagetest` (the state key
`ai-gateway-models-dev.tfstate` is fixed in the workflow) and `MODELS_PRODUCT=platform-models-stagetest`.
