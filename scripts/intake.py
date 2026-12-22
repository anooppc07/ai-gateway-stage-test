"""Model onboarding request (issue form .github/ISSUE_TEMPLATE/model-onboarding-chat.yml) -> a platform model folder.

  intake.py check            prints JSON: complete, errors, model, account, fields (reads ISSUE_BODY)
  intake.py render <dir>     writes model.yaml, docs.md and tests.yaml of the requested model in <dir>
  intake.py summary          prints the pull request description for the reviewers

GitHub writes each form field as "### <label>" followed by its value ("_No response_" when empty). The model is a
Foundry catalog chat model (OpenAI format), deployed in the environment's hosting account: the account in
gateway/foundry-accounts/ with environment dev (INTAKE_ENVIRONMENT) that hosts the OpenAI format. The pull request this
request opens is reviewed as any change; merged, model-platform-deployment deploys it.
"""
import glob
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACCOUNTS = os.path.join(ROOT, "gateway", "foundry-accounts")
ENVIRONMENT = os.environ.get("INTAKE_ENVIRONMENT", "dev")

# The form's labels (identical in every onboarding form) -> field names.
LABELS = {
    "Model name": "model_name",
    "Model version": "model_version",
    "Requesting project(s)": "projects",
    "Capacity requested (thousand tokens per minute)": "capacity",
    "Model owner": "owner",
    "Business use case": "use_case",
    "Intended use and limitations": "intended_use",
}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,62}$")
PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
OWNER_RE = re.compile(r"^@?[A-Za-z0-9][A-Za-z0-9-]{0,38}$")
MOVING_VERSIONS = {"latest", "default", "current", "newest"}


def parse(body):
    fields, current = {}, None
    for line in (body or "").splitlines():
        m = re.match(r"^###\s+(.*?)\s*$", line)
        if m:
            current = LABELS.get(m.group(1))
            if current:
                fields[current] = ""
            continue
        if current:
            fields[current] += line + "\n"
    out = {}
    for k, v in fields.items():
        v = "\n".join(l for l in v.splitlines() if l.strip() != "_No response_").strip()
        out[k] = v
    return out


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def hosting_account():
    """The environment's account that hosts the OpenAI format: (folder name, error)."""
    found = []
    for f in sorted(glob.glob(os.path.join(ACCOUNTS, "*", "account.yaml"))):
        a = load(f)
        if a.get("environment") == ENVIRONMENT and "OpenAI" in (a.get("formats") or []):
            found.append(os.path.basename(os.path.dirname(f)))
    if len(found) == 1:
        return found[0], None
    if not found:
        return None, f"No hosting account in gateway/foundry-accounts/ has environment {ENVIRONMENT} and the OpenAI format."
    return None, f"More than one {ENVIRONMENT} hosting account hosts OpenAI ({', '.join(found)}): the platform team chooses."


def projects_of(fields):
    return [p.strip().lower() for p in re.split(r"[,\s]+", fields.get("projects", "")) if p.strip()]


def check(fields):
    errors = []
    for label, key in LABELS.items():
        if not fields.get(key):
            errors.append(f"**{label}** is empty.")
    name = fields.get("model_name", "").strip().lower()
    version = fields.get("model_version", "").strip()
    if name and not NAME_RE.match(name):
        errors.append(f"**Model name** `{name}`: lowercase letters, digits, dots and hyphens (at most 63 characters).")
    if version and (version.lower() in MOVING_VERSIONS or " " in version):
        errors.append(f"**Model version** `{version}`: give the exact version to pin (for example 2025-08-07), not an alias.")
    if name and glob.glob(os.path.join(ACCOUNTS, "*", "models", name)):
        errors.append(f"Model `{name}` is already on the platform: ask for it in your project instead.")
    cap = fields.get("capacity", "").replace(",", "").strip()
    if cap and not (cap.isdigit() and int(cap) > 0):
        errors.append(f"**Capacity requested** `{cap}`: a whole number of thousand tokens per minute (100 = 100,000 TPM).")
    owner = fields.get("owner", "").strip()
    if owner and not OWNER_RE.match(owner):
        errors.append(f"**Model owner** `{owner}`: a GitHub user name (for example @jane-doe).")
    bad = [p for p in projects_of(fields) if not PROJECT_RE.match(p)]
    if bad:
        errors.append(f"**Requesting project(s)**: {', '.join(bad)}: lowercase letters, digits and hyphens, separated by commas.")
    account, err = hosting_account()
    if err:
        errors.append(err)
    return {"complete": not errors, "errors": errors, "model": name, "account": account, "fields": fields}


def render(fields, out):
    r = check(fields)
    if not r["complete"]:
        sys.exit("The request isn't complete: " + " ".join(r["errors"]))
    name, issue = r["model"], os.environ.get("ISSUE_NUMBER", "")
    owner = fields["owner"].strip().lstrip("@")
    os.makedirs(out, exist_ok=True)
    model = {
        "name": name,
        "api": "openai",
        "status": "active",
        "owner": owner,
        "model": {"format": "OpenAI", "name": name, "version": fields["model_version"].strip()},
        "deployment": {
            "name": name,
            "sku": "GlobalStandard",
            "capacity": int(fields["capacity"].replace(",", "").strip()),
            # The version asked for, pinned: a new version is a new request (it is reviewed), not an automatic upgrade.
            "version_upgrade": "NoAutoUpgrade",
            "existing": False,
        },
        "guardrail": "Microsoft.DefaultV2",
        "docs_file": "docs.md",
        "tests_file": "tests.yaml",
    }
    with open(os.path.join(out, "model.yaml"), "w", encoding="utf-8") as fh:
        fh.write(f"# Platform model, from onboarding request #{issue}. The folder name is the gateway model name: projects\n"
                 f"# list it in project.yaml and agents use \"<connection>/{name}\". Merged to main, it is deployed in this\n"
                 "# folder's Foundry account and registered on the AI gateway (backend, kill switch, registry entry).\n")
        fh.write(yaml.safe_dump(model, sort_keys=False))
    projects = ", ".join(projects_of(fields))
    with open(os.path.join(out, "docs.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# {name}\n\n{' '.join(fields['use_case'].split())}\n\n"
                 f"## Intended use and limitations\n\n{fields['intended_use'].strip()}\n\n"
                 f"## About this model\n\n"
                 f"- Model: {name}, version {fields['model_version'].strip()} (Foundry catalog, OpenAI format)\n"
                 f"- Owner: @{owner}\n- Requested for: {projects}\n- Onboarding request: #{issue}\n")
    with open(os.path.join(out, "tests.yaml"), "w", encoding="utf-8") as fh:
        fh.write("# Smoke tests run through the gateway by an agent in a project that is allowed to use this model.\n"
                 "- input: \"Reply with the single word OK.\"\n  must_contain_any: [\"OK\"]\n")


def summary(fields):
    r = check(fields)
    issue, requester = os.environ.get("ISSUE_NUMBER", ""), os.environ.get("REQUESTER", "")
    cap = int(fields.get("capacity", "0").replace(",", "").strip() or 0)
    return f"""## Onboard model {r['model']}

Requested by @{requester} in #{issue}. Merging this deploys the model in `{r['account']}` and registers it on the AI
gateway (model-platform-deployment).

| | |
|---|---|
| Model | `{r['model']}`, version `{fields.get('model_version', '').strip()}` (Foundry catalog, OpenAI format) |
| Hosting account | `{r['account']}` |
| Deployment | GlobalStandard, {cap * 1000:,} tokens per minute, version pinned (no automatic upgrade) |
| Content safety | Microsoft.DefaultV2 |
| Owner | @{fields.get('owner', '').strip().lstrip('@')} |
| Requesting projects | {', '.join(projects_of(fields))} |

**Business use case:** {' '.join(fields.get('use_case', '').split())}

**Check before approving:** the subscription has this much quota for the model in the account's region, and the plan
on this pull request shows only this model being added. The files were written from the request; to change them,
edit the request and this pull request follows.

Closes #{issue}
"""


if __name__ == "__main__":
    f = parse(os.environ.get("ISSUE_BODY", ""))
    cmd = sys.argv[1:2]
    if cmd == ["check"]:
        print(json.dumps(check(f)))
    elif cmd == ["render"] and len(sys.argv) == 3:
        render(f, sys.argv[2])
    elif cmd == ["summary"]:
        print(summary(f))
    else:
        sys.exit(__doc__)
