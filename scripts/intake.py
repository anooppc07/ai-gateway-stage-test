"""Model onboarding request (the issue ServiceNow creates once its approvals are done) -> a platform model folder.

  intake.py check            prints JSON: complete, errors, setup_error, model, account, fields (reads ISSUE_BODY)
  intake.py render <dir>     writes model.yaml, docs.md and tests.yaml of the requested model in <dir>
  intake.py summary          prints the pull request description for the reviewers

ServiceNow writes each answer as "### <label>" followed by its value ("_No response_" when empty); a heading this stage
doesn't use is ignored. errors are for the requester (corrected in ServiceNow); setup_error is for the platform team. The model is a
Foundry catalog chat or embedding model (OpenAI format), deployed in the hosting account of the requested region: an account in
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

# The labels ServiceNow writes (the contract with it: change both together) -> field names. All are required.
LABELS = {
    "Model name": "model_name",
    "Model version": "model_version",
    "Requesting project(s)": "projects",
    "Capacity requested (thousand tokens per minute)": "capacity",
    "Model owner": "owner",
    "Business use case": "use_case",
    "Intended use and limitations": "intended_use",
    "ServiceNow request": "servicenow",
}
OPTIONAL = {
    # The name projects and agents use, and the deployment's name in Azure. Empty: the model name.
    "Display name": "display_name",
    # Shown to the reviewers when ServiceNow sends them; the region decides the hosting account.
    "Onboarding path": "path",
    "Region": "region",
    "Data classification": "classification",
    # Chat or Embedding. Empty: chat.
    "Model type": "model_type",
}
# Model type -> the model's gateway API (api in model.yaml).
APIS = {"": "openai", "chat": "openai", "general-purpose": "openai", "embedding": "embeddings"}
SERVICENOW_RE = re.compile(r"^RITM[0-9]{7,}$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{0,62}$")
DISPLAY_RE = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,38}[a-z0-9])?$")
PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
OWNER_RE = re.compile(r"^@?[A-Za-z0-9][A-Za-z0-9-]{0,38}$")
MOVING_VERSIONS = {"latest", "default", "current", "newest"}


def parse(body):
    """The answers by field name. A label given twice is listed in "repeated": an answer that contains a heading must not
    replace what was approved."""
    known, repeated = {**LABELS, **OPTIONAL}, []
    fields, current = {}, None
    for line in (body or "").splitlines():
        m = re.match(r"^###\s+(.*?)\s*$", line)
        if m:
            current = known.get(m.group(1))
            if current in fields:
                repeated.append(m.group(1))
                current = None
            if current:
                fields[current] = ""
            continue
        if current:
            fields[current] += line + "\n"
    out = {}
    for k, v in fields.items():
        v = "\n".join(l for l in v.splitlines() if l.strip() != "_No response_").strip()
        out[k] = v
    out["repeated"] = repeated
    return out


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def region_key(region):
    """"East US 2" and "eastus2" are the same region."""
    return re.sub(r"[^a-z0-9]", "", str(region or "").lower())


def hosting_accounts():
    """The environment's accounts that host the OpenAI format: folder name -> region."""
    found = {}
    for f in sorted(glob.glob(os.path.join(ACCOUNTS, "*", "account.yaml"))):
        a = load(f)
        if a.get("environment") == ENVIRONMENT and "OpenAI" in (a.get("formats") or []):
            found[os.path.basename(os.path.dirname(f))] = str(a.get("region") or "")
    return found


def hosting_account(region):
    """The account the model is deployed in: (folder name, error for the requester, error for the platform team). An
    account is in one region, so a request approved for a region goes to the account there and to no other."""
    found = hosting_accounts()
    if not found:
        return None, None, f"No hosting account in gateway/foundry-accounts/ has environment {ENVIRONMENT} and the OpenAI format."
    if region:
        there = [n for n, r in found.items() if region_key(r) == region_key(region)]
        if not there:
            return None, None, (f"There is no {ENVIRONMENT} hosting account in `{' '.join(region.split())}` yet (there is in: "
                                f"{', '.join(sorted(set(found.values())))}). The platform team adds one first, see gateway/README.md.")
    else:
        there = list(found)
        if len(set(map(region_key, found.values()))) > 1:
            return None, f"**Region** is empty: models are hosted in {', '.join(sorted(set(found.values())))}.", None
    if len(there) > 1:
        return None, None, f"More than one {ENVIRONMENT} hosting account fits ({', '.join(there)}): the platform team chooses."
    return there[0], None, None


def projects_of(fields):
    return [p.strip().lower() for p in re.split(r"[,\s]+", fields.get("projects", "")) if p.strip()]


def check(fields):
    errors = []
    for label, key in LABELS.items():
        if not fields.get(key):
            errors.append(f"**{label}** is empty.")
    for label in fields.get("repeated", []):
        errors.append(f"**{label}** is given more than once: an answer may not contain a line starting with `### {label}`.")
    ritm = fields.get("servicenow", "")
    if ritm and not SERVICENOW_RE.match(ritm):
        errors.append(f"**ServiceNow request** `{ritm}`: a request number such as RITM0010006. Requests start in ServiceNow.")
    api = APIS.get(fields.get("model_type", "").strip().lower())
    name = fields.get("model_name", "").strip().lower()
    if not api:
        errors.append(f"**Model type** `{fields['model_type']}`: Chat or Embedding. Other model types can't be onboarded yet.")
    elif name and ("embedding" in name) != (api == "embeddings"):
        # Every embedding model in the OpenAI format has "embedding" in its name. A wrong type would only fail when called.
        errors.append(f"**Model type** doesn't fit `{name}`: choose {'Embedding' if 'embedding' in name else 'Chat'}.")
    version = fields.get("model_version", "").strip()
    if name and not NAME_RE.match(name):
        errors.append(f"**Model name** `{name}`: lowercase letters, digits, dots and hyphens (at most 63 characters).")
    if version and (version.lower() in MOVING_VERSIONS or " " in version):
        errors.append(f"**Model version** `{version}`: give the exact version to pin (for example 2025-08-07), not an alias.")
    display = fields.get("display_name", "").strip()
    if display and not DISPLAY_RE.match(display):
        errors.append(f"**Display name** `{display}`: lowercase letters, digits, dots and hyphens, starting and ending with a letter or digit "
                      "(at most 40 characters).")
    gateway_name = display or name
    # The gateway's object names have no dots (gpt-5.4 -> gpt-5-4), so gpt-5.4 and gpt-5-4 would be the same model there.
    taken = [os.path.basename(d) for d in glob.glob(os.path.join(ACCOUNTS, "*", "models", "*"))]
    if gateway_name and gateway_name.replace(".", "-") in [t.replace(".", "-") for t in taken]:
        errors.append(f"`{gateway_name}` is already on the platform: ask for it in your project instead, or give this one another **Display name**.")
    cap = fields.get("capacity", "").replace(",", "").strip()
    if cap and not (cap.isdigit() and int(cap) > 0):
        errors.append(f"**Capacity requested** `{cap}`: a whole number of thousand tokens per minute (100 = 100,000 TPM).")
    owner = fields.get("owner", "").strip()
    if owner and not OWNER_RE.match(owner):
        errors.append(f"**Model owner** `{owner}`: a GitHub user name (for example @jane-doe).")
    bad = [p for p in projects_of(fields) if not PROJECT_RE.match(p)]
    if bad:
        errors.append(f"**Requesting project(s)**: {', '.join(bad)}: lowercase letters, digits and hyphens, separated by commas.")
    account, region_error, err = hosting_account(fields.get("region", ""))
    if region_error:
        errors.append(region_error)
    return {"complete": not errors and not err, "errors": errors, "setup_error": err, "model": gateway_name, "catalog_model": name, "api": api,
            "account": account, "fields": fields}


def render(fields, out):
    r = check(fields)
    if not r["complete"]:
        sys.exit("The request isn't complete: " + " ".join(r["errors"] + [r["setup_error"] or ""]))
    name, catalog, issue = r["model"], r["catalog_model"], os.environ.get("ISSUE_NUMBER", "")
    owner = fields["owner"].strip().lstrip("@")
    os.makedirs(out, exist_ok=True)
    model = {
        "name": name,
        "api": r["api"],
        "status": "active",
        "owner": owner,
        "model": {"format": "OpenAI", "name": catalog, "version": fields["model_version"].strip()},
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
    embedding = r["api"] == "embeddings"
    use = f"call it on their model API (/deployments/{name}/embeddings)" if embedding else f'agents use "<connection>/{name}"'
    with open(os.path.join(out, "model.yaml"), "w", encoding="utf-8") as fh:
        fh.write(f"# Platform model, from onboarding request {fields['servicenow']} (#{issue}). The folder name is the gateway model name: projects\n"
                 f"# list it in project.yaml and {use}. Merged to main, it is deployed in this\n"
                 "# folder's Foundry account and registered on the AI gateway (backend, kill switch, registry entry).\n")
        fh.write(yaml.safe_dump(model, sort_keys=False))
    projects = ", ".join(projects_of(fields))
    with open(os.path.join(out, "docs.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# {name}\n\n{' '.join(fields['use_case'].split())}\n\n"
                 f"## Intended use and limitations\n\n{fields['intended_use'].strip()}\n\n"
                 f"## About this model\n\n"
                 f"- Model: {catalog}, version {fields['model_version'].strip()} (Foundry catalog, OpenAI format)\n"
                 + (f"- Use: from a project's own code, `POST /deployments/{name}/embeddings` on its model API, with text as input\n" if embedding else "")
                 + f"- Owner: @{owner}\n- Requested for: {projects}\n- Onboarding request: {fields['servicenow']} (#{issue})\n")
    with open(os.path.join(out, "tests.yaml"), "w", encoding="utf-8") as fh:
        fh.write("# An embedding model can't be an agent's model: no agent smoke test.\n[]\n" if embedding else
                 "# Smoke tests run through the gateway by an agent in a project that is allowed to use this model.\n"
                 "- input: \"Reply with the single word OK.\"\n  must_contain_any: [\"OK\"]\n")


def summary(fields):
    r = check(fields)
    issue = os.environ.get("ISSUE_NUMBER", "")
    # What ServiceNow didn't send is said, so the reviewers don't take it as approved.
    optional = "".join(f"| {label} | {' '.join(fields.get(key, '').split()) or '**not stated in the request**'} |\n"
                       for label, key in OPTIONAL.items() if key in ("path", "region", "classification"))
    cap = int(fields.get("capacity", "0").replace(",", "").strip() or 0)
    return f"""## Onboard model {r['model']}

ServiceNow request **{fields.get('servicenow', '')}**, handed over in #{issue}. Merging this deploys the model in `{r['account']}` and registers it on the AI
gateway (model-platform-deployment).

| | |
|---|---|
| Display name | `{r['model']}` (the name projects and agents use, and the deployment's name) |
| Model | `{r['catalog_model']}`, version `{fields.get('model_version', '').strip()}` (Foundry catalog, OpenAI format) |
| Model type | {'Embedding' if r['api'] == 'embeddings' else 'Chat'} |
| Hosting account | `{r['account']}`, region `{hosting_accounts()[r['account']]}` |
| Deployment | GlobalStandard, {cap * 1000:,} tokens per minute, version pinned (no automatic upgrade) |
| Data processing | Global Standard: prompts and responses may be processed in any Azure region that hosts the model; data at rest stays in the account's geography |
| Content safety | Microsoft.DefaultV2 |
| Owner | @{fields.get('owner', '').strip().lstrip('@')} |
| Requesting projects | {', '.join(projects_of(fields))} |
{optional}
**Business use case:** {' '.join(fields.get('use_case', '').split())}

**Check before approving:** the subscription has this much quota for the model in the account's region, and the plan
on this pull request shows only this model being added. The business approval is in ServiceNow; this is the technical
review. The files were written from the approved request: what was asked for (names, version, capacity, projects) is
changed in ServiceNow, and this pull request follows once that is approved again.

Onboarding request: #{issue} (it closes once the model is deployed)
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
