# Architecture

A map of this repository, so you don't have to explore it. `docs/model-onboarding.md` describes the onboarding design,
`docs/stage-test-wiring.md` what differs from upstream. `README.md` and `gateway/README.md` are upstream's reference.

## Folders

| Path | What it is |
|---|---|
| `gateway/foundry-accounts/<account>/` | a hosting account (`account.yaml`) and its models, one folder per model |
| `gateway/policy-fragments/`, `gateway/policy-global/` | shared APIM policy: one fragment per file, and the all-APIs policy |
| `gateway/terraform/platform-deployment/` | stack for models: deployment, APIM backend, registry entry, kill switch, catalog |
| `gateway/terraform/gateway-policies/` | stack for the shared policy: fragments, global kill switch, named values |
| `gateway/scripts/` | smoke test, Developer Portal publishing, environment settings |
| `gateway/sandbox/`, `gateway/test-setup/` | platform set-up run by a person, not by the pipelines |
| `scripts/` | request intake, release plan, stage 2 policy test, one-time set-up |
| `.github/workflows/` | pipelines; files starting with `_` are reusable units |

A model folder holds `model.yaml` (version, capacity, guardrail), `docs.md` (model card) and `tests.yaml` (smoke test).

Hosting accounts: only accounts with `environment: dev` receive models from here. That is the sandbox account
`aif-sbx-models-8xz29`.

## Entry points

| Workflow | Starts on | Does | Main script |
|---|---|---|---|
| `ci` | pull request, merge | offline checks | |
| `model-pipeline` | request issue, merge of its pull request, by hand | parent: decides which stages run | |
| `model-intake` | called by the parent, by hand | check the request, write the model folder, open the pull request | `intake.py` |
| `model-stage-deployment` | called by the parent, by hand | follow the deployment and report on the issue | |
| `model-platform-deployment` | merge, tag `v*`, by hand | deploy models (`_models.yml`) | `release_plan.py`, `model_smoke.py` |
| `gateway-policy-deployment` | merge, tag `v*`, by hand | deploy the shared policy (`_policies.yml`); can't run here, see below | `release_plan.py` |
| `stage2-policy-test` | by hand, test repository only | call changed fragments on the sandbox under temporary names | `stage2_policy_test.py` |

## Data flow

```
ServiceNow (request, business approval)
  -> issue, label intake, created by ServiceNow's GitHub account
  -> intake checks it, writes the model folder on intake/<n>-<model>, opens a pull request
  -> technical review, merge
  -> model-platform-deployment applies to dev and runs the smoke test
  -> model-stage-deployment sets onboarding:deployed or onboarding:deployment-failed on the issue
  -> ServiceNow reads the labels
```

Nothing here calls ServiceNow. New stages are added to the parent as jobs, without changing the existing ones.

**At run time**

```
agent -> project model API in APIM -> caller check -> kill switches and token limit -> content safety -> model deployment
```

The project APIs come from the separate `agent-deployment` repository; the fragments they include belong here.

## What a merge deploys

| Changed | Pipeline |
|---|---|
| `gateway/foundry-accounts/`, `gateway/terraform/platform-deployment/` | `model-platform-deployment` |
| `gateway/policy-fragments/`, `gateway/policy-global/`, `gateway/terraform/gateway-policies/` | `gateway-policy-deployment` |
| anything else | nothing |

`gateway-policy-deployment` can't run here on purpose: `CONTENT_SAFETY_ACCOUNT` is not set, so this repository can't
replace the shared policies the fork manages. Use `stage2-policy-test` to try a fragment change.

## Build and test

The offline checks are in `CLAUDE.md`. To try a request without GitHub:

```bash
ISSUE_BODY="$(cat request.md)" python scripts/intake.py check      # also: render <dir>, summary
```

Plans and smoke tests against Azure need the environment's GitHub variables: `README.md`, "Run locally".
