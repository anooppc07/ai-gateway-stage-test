# Model onboarding

A team asks for a Foundry catalog chat model with a request (an issue), instead of writing the model's files by hand.
The model pipeline checks the request, writes the model's folder and opens a pull request; it is reviewed and merged
like any change, and `model-platform-deployment` deploys it as it deploys every change to `gateway/foundry-accounts/`.

Adding a model by hand (a pull request with its `model.yaml`, `docs.md` and `tests.yaml`) works as before: the
pipeline only acts on requests and on the pull requests it opened.

## How it runs

```
request (issue, label intake) ──► intake stage ──► pull request intake/<n>-<model> ──► review, merge ──► deployment stage
   model-onboarding-chat.yml       model-intake.yml   the model's folder                  (as any change)   model-stage-deployment.yml
                                                                                                           follows model-platform-deployment
```

| Stage | Workflow | What it does |
|---|---|---|
| intake | `model-intake.yml` | checks the request (`scripts/intake.py`); complete: writes `gateway/foundry-accounts/<account>/models/<model>/` (model.yaml, docs.md, tests.yaml) on branch `intake/<n>-<model>` and opens the pull request; editing the request updates it. Not complete: one comment says what to fix (label `onboarding:needs-info`) |
| deployment | `model-stage-deployment.yml` | after the merge: follows the `model-platform-deployment` run of the merged commit and posts the result on the request (`onboarding:deployed` or `onboarding:deployment-failed`). It deploys nothing itself |

`model-pipeline.yml` is the parent: it decides which stages an event runs and calls them. Later stages (evaluation,
approvals) are added there as jobs, without changing these.

## What the request asks, and what it becomes

| Request | In the model's files |
|---|---|
| Model name | folder name, `name`, `model.name`, `deployment.name` |
| Model version | `model.version`, pinned (`deployment.version_upgrade: NoAutoUpgrade`): a new version is a new request |
| Capacity (thousand tokens per minute) | `deployment.capacity` (GlobalStandard) |
| Model owner | `owner` |
| Business use case, intended use and limitations | `docs.md` (the catalog summary is its first paragraph) |
| Requesting projects | `docs.md` and the pull request |

The hosting account is the account in `gateway/foundry-accounts/` with `environment: dev` that hosts the OpenAI format.
Content safety is `Microsoft.DefaultV2`; the smoke test is the standard one ("Reply with the single word OK.").

The intake refuses: an empty field, a model name the gateway can't use, a version alias such as `latest`, a model
already on the platform, a capacity that isn't a whole number, and an owner that isn't a GitHub user name.

## Repository settings

- Settings > Actions > General > Workflow permissions: **Allow GitHub Actions to create and approve pull requests**
  (the intake opens the pull request).
- The pull request is opened by the pipeline (GitHub Actions), so its checks start when a maintainer approves them
  (**Approve and run** on the pull request). Then review and merge it as any change.
