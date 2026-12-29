# Model onboarding

A team asks for a Foundry catalog chat or embedding model in ServiceNow, instead of writing the model's files by hand. Once the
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
| intake | `model-intake.yml` | checks the request (`scripts/intake.py`); complete: writes `gateway/foundry-accounts/<account>/models/<model>/` (model.yaml, docs.md, tests.yaml) on branch `intake/<n>-<model>` and opens the pull request (label `onboarding:in-review`). Not complete: one comment says what to fix (label `onboarding:needs-info`) |
| deployment | `model-stage-deployment.yml` | after the merge: follows the `model-platform-deployment` run of the merged commit and posts the result on the request (`onboarding:deployed`, and the request closes, or `onboarding:deployment-failed`, and it stays open). It deploys nothing itself |

`model-pipeline.yml` is the parent: it decides which stages an event runs and calls them. Later stages (such as
evaluation) are added there as jobs, without changing these.

ServiceNow reads the issue's labels to follow the request; nothing here calls ServiceNow.

## The request ServiceNow creates

- Title `Onboard model: <model name>`, label `intake`. Created by ServiceNow's own GitHub
  account: an issue anyone else creates is refused, also when the pipeline is run by hand.
- Body: for each answer a line `### <heading>`, then the value. The headings are the contract with ServiceNow.

| Heading | In the model's files |
|---|---|
| Model name | `model.name`: the model in the Foundry catalog |
| Model type (`Chat` or `Embedding`; empty: chat) | `api`: `openai` for chat, `embeddings` for embedding |
| Display name (optional) | folder name, `name`, `deployment.name`: the name projects and agents use. Empty: the model name |
| Model version | `model.version`, pinned (`deployment.version_upgrade: NoAutoUpgrade`): a new version is a new request |
| Capacity (thousand tokens per minute) | `deployment.capacity` (GlobalStandard) |
| Model owner | `owner` |
| Business use case, intended use and limitations | `docs.md` (the catalog summary is its first paragraph) |
| ServiceNow request (`RITM...`) | `model.yaml` (comment), `docs.md`, the commit and the pull request |
| Region (optional with one hosting region) | the hosting account: the model's folder is written there |
| Onboarding path, Data classification (optional) | the pull request only |

The hosting account is the account in `gateway/foundry-accounts/` with `environment: dev` that hosts the OpenAI format, in
the requested region. A region without an account waits: a comment on the request says so, the platform team adds the account
(`gateway/README.md`) and runs `model-intake` again. The pipeline never uses another region instead.
The deployment is Global Standard: prompts may be processed in any Azure region that hosts the model, and the pull request
says so. Content safety is `Microsoft.DefaultV2`; the smoke test is the standard one ("Reply with the single word OK.").

Headings: `Model name`, `Model version`, `Requesting project(s)`, `Capacity requested (thousand tokens per minute)`,
`Model owner`, `Business use case`, `Intended use and limitations`, `ServiceNow request`. All are required. `Model type`
and `Display name` are optional. Display name: lowercase letters, digits, dots and hyphens, at most 40 characters. With another display name, a model that is
already on the platform can be onboarded a second time; both share the subscription's quota for that model.

The intake asks for a correction when it finds: no ServiceNow request number, a heading given twice, a model type other
than chat or embedding or one that doesn't fit the model name, an empty field, a model name the gateway can't use, a version alias such as `latest`, a
name already on the platform, a capacity that isn't a whole number, an owner that isn't a GitHub user name, and no region
when the hosting accounts are in more than one.

The number shows where the request comes from; the pipeline doesn't look it up in ServiceNow. The reviewer can.

## Embedding models

An embedding model turns text into vectors for search. A project that lists it in `models.allowed` calls it from its own
code (an index build, a search service): `POST /models/<project>/deployments/<model>/embeddings`, with the project's
Foundry identity as for chat. It can't be an agent's model or an evaluation judge.

- Token limits, daily quota, usage metrics and kill switches are the same as for chat.
- Content safety: all the text in `input` is checked for the harm categories. Prompt Shields doesn't apply.
- `input` is text (a string or a list of strings). Token IDs can't be checked and get `400 TEXT_INPUT_REQUIRED`; some
  libraries send them by default, so turn that off there.
- One call takes at most 10,000 characters, all texts together, because that is what one Content Safety call checks. More
  gets `400 TEXT_TOO_LONG`: set a smaller batch size.
- A chat call to an embedding model, or an embedding call to a chat model, gets `400 OPERATION_NOT_SUPPORTED`.

Vectors of different models can't be mixed: moving to another embedding model means building the index again.

## Changing a request

What was approved (model, version, projects, capacity and the texts) is changed in ServiceNow and approved again there.
ServiceNow then updates the same issue, and the same pull request follows; a new display name (or model name, without one) gets a new pull request.
Edits count only when ServiceNow's own GitHub account makes them, so that account must not be a person's. A text someone
else edited starts nothing and is not used. Until the variable is set, no request is accepted. Once the pull request is
merged, a change is a new request.

Technical corrections that don't change what was approved are made on the pull request's branch. A later update from
ServiceNow writes the model's folder again, so repeat them then.

## Repository settings

- Settings > Secrets and variables > Actions > Variables: `SERVICENOW_LOGIN`, the GitHub user name of ServiceNow's
  account (with write access to this repository).
- Settings > Actions > General > Workflow permissions: **Allow GitHub Actions to create and approve pull requests**
  (the intake opens the pull request).
- The pull request is opened by the pipeline (GitHub Actions), so its checks start when a maintainer approves them
  (**Approve and run** on the pull request). Then review and merge it as any change.
