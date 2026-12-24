# Model onboarding

A team asks for a Foundry catalog chat model in ServiceNow, instead of writing the model's files by hand. Once the
business approvals are done there, ServiceNow creates the request in this repository (an issue): it is the hand-off to
the pipeline and the status record, not a form to fill in. The model pipeline checks the request, writes the model's folder and opens a pull request; it is reviewed and merged
like any change, and `model-platform-deployment` deploys it as it deploys every change to `gateway/foundry-accounts/`.

Adding a model by hand (a pull request with its `model.yaml`, `docs.md` and `tests.yaml`) works as before: the
pipeline only acts on requests and on the pull requests it opened.

## How it runs

```
ServiceNow (request, approvals) ──► issue, label intake ──► intake stage ──► pull request ──► technical review, merge ──► deployment stage
                                                            model-intake.yml   intake/<n>-<model>  (as any change)          model-stage-deployment.yml
                                                                                                                         follows model-platform-deployment
```

| Stage | Workflow | What it does |
|---|---|---|
| intake | `model-intake.yml` | checks the request (`scripts/intake.py`); complete: writes `gateway/foundry-accounts/<account>/models/<model>/` (model.yaml, docs.md, tests.yaml) on branch `intake/<n>-<model>` and opens the pull request (label `onboarding:in-review`). Not complete: refused, one comment says why (label `intake:refused`, issue closed) |
| deployment | `model-stage-deployment.yml` | after the merge: follows the `model-platform-deployment` run of the merged commit and posts the result on the request (`onboarding:deployed` or `onboarding:deployment-failed`). It deploys nothing itself |

`model-pipeline.yml` is the parent: it decides which stages an event runs and calls them. Later stages (evaluation,
approvals) are added there as jobs, without changing these.

ServiceNow reads the issue's labels to follow the request; nothing here calls ServiceNow.

## The request ServiceNow creates

- Title `Onboard model: <model name>`, label `intake`. Only an account with write access to this repository can set the
  label, and an issue without it is ignored.
- Body: for each answer a line `### <heading>`, then the value. The headings are the contract with ServiceNow.

| Heading | In the model's files |
|---|---|
| Model name | folder name, `name`, `model.name`, `deployment.name` |
| Model version | `model.version`, pinned (`deployment.version_upgrade: NoAutoUpgrade`): a new version is a new request |
| Capacity (thousand tokens per minute) | `deployment.capacity` (GlobalStandard) |
| Model owner | `owner` |
| Business use case, intended use and limitations | `docs.md` (the catalog summary is its first paragraph) |
| ServiceNow request (`RITM...`) | `model.yaml` (comment), `docs.md`, the commit and the pull request |
| Onboarding path, Region, Data classification (optional) | the pull request only |

The hosting account is the account in `gateway/foundry-accounts/` with `environment: dev` that hosts the OpenAI format.
Content safety is `Microsoft.DefaultV2`; the smoke test is the standard one ("Reply with the single word OK.").

Headings: `Model name`, `Model version`, `Requesting project(s)`, `Capacity requested (thousand tokens per minute)`,
`Model owner`, `Business use case`, `Intended use and limitations`, `ServiceNow request`. All are required.

The intake refuses: a request without a ServiceNow request number, an issue edited in GitHub after ServiceNow created
it, a heading given twice, a model type other than chat (such as embedding), an empty field, a model name the gateway
can't use, a version alias such as `latest`, a model already on the platform, a capacity that isn't a whole number, and
an owner that isn't a GitHub user name. A correction is a new ServiceNow request, so that what is deployed is what was
approved.

The number shows where the request comes from; the pipeline doesn't look it up in ServiceNow. The reviewer can.

## Repository settings

- Settings > Actions > General > Workflow permissions: **Allow GitHub Actions to create and approve pull requests**
  (the intake opens the pull request).
- The pull request is opened by the pipeline (GitHub Actions), so its checks start when a maintainer approves them
  (**Approve and run** on the pull request). Then review and merge it as any change.
