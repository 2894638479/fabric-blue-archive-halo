"""Per-file upload receipts for the manual, version-serialized Actions workflow.

Record an intent before calling the store. An interrupted attempt is ambiguous:
never turn a timeout into permission to upload a second copy.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def api(path, data=None):
    args = ["gh", "api", "repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + path]
    args += ["--paginate", "--slurp"] if data is None else ["--method", "POST", "--input", "-"]
    result = subprocess.run(args, check=True, text=True, encoding="utf-8", stdout=subprocess.PIPE,
                            input=None if data is None else json.dumps(data),
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    value = json.loads(result.stdout)
    if data is not None:
        return value
    if not isinstance(value, list) or not value or not all(isinstance(page, list) for page in value):
        raise ValueError("Unexpected response from GitHub list API")
    return [item for page in value for item in page]


def task_for(receipt, platform, target):
    if platform not in receipt["platforms"]:
        raise ValueError("Platform outside reviewed manifest")
    if platform == "github" and not target:
        return "halo:github"
    if platform in ("modrinth", "curseforge") and target in receipt["targets"]:
        return f"halo:{platform}:{target}"
    raise ValueError("Invalid publication target")


def claim(receipt, run, artifact, platform, target, *, supplement=False, preview=False):
    """Check the verified candidate against the ledger before any reservation."""
    task = task_for(receipt, platform, target)
    version, sha = receipt["version"], receipt["sha"]
    environment = f"halo-v{version}"
    identity = f"Halo candidate {run} artifact {artifact}"
    prior = api(f"deployments?environment={environment}&per_page=100")
    completed = set()
    for item in prior:
        if (item["environment"] != environment or item["sha"] != sha or item["description"] != identity):
            raise ValueError("Version already associated with a different candidate; do not replace it")
        # A different store or game version may still be in flight. Only this
        # task and the shared release tag can affect the current upload.
        if item["task"] not in (task, "halo:github"):
            continue
        key = item["id"]
        statuses = api(f"deployments/{key}/statuses?per_page=100")
        if any(s["state"] == "success" for s in statuses):
            completed.add(item["task"])
        elif item["task"] == task and not any(
                s["state"] == "error" and s["description"] == f"verified-absent:{key}" for s in statuses):
            raise ValueError(f"Deployment {key} has no confirmed outcome. Inspect destination before retrying.")

    tag = f"tags/v{version}"
    refs = [r for r in api(f"git/matching-refs/{tag}") if r["ref"] == "refs/" + tag]
    if refs:
        obj = refs[0]["object"]
        # GitHub may be between tag creation and success while stores are starting.
        recorded = any(d["task"] == "halo:github" for d in prior)
        if (len(refs) != 1 or obj["type"] != "commit" or obj["sha"] != sha or not recorded
                or (task == "halo:github" and task not in completed)):
            raise ValueError("Tag conflicts with the reviewed candidate or GitHub release is incomplete")
    elif "halo:github" in completed:
        raise ValueError("Recorded GitHub release is missing its tag")
    if supplement and (platform == "github" or "halo:github" not in completed):
        raise ValueError("Supplement requires a successful GitHub deployment for the original candidate")
    if task in completed:
        print(f"Already published: {task}, {identity}")
        return None

    if preview:
        print(f"Pending: {task}, {identity} (preview only)")
        return None

    # The workflow has checked the candidate workflow, approval, SHA and all
    # files. Unrelated check runs (e.g. another failed store) are not prerequisites.
    body = dict(ref=sha, task=task, environment=environment, description=identity,
                auto_merge=False, required_contexts=[], production_environment=False)
    record = api("deployments", body)
    if (record["sha"] != sha or record["task"] != task or record["environment"] != environment
            or record["description"] != identity or type(record["id"]) is not int):
        raise ValueError("Could not confirm the deployment reservation")
    return record["id"]


def success(key):
    status = api(f"deployments/{key}/statuses", dict(state="success", auto_inactive=False))
    if status["state"] != "success":
        raise ValueError("Upload finished but could not confirm deployment status")


def output_deployment(key):
    if key is not None:
        print(f"Reserved deployment {key}")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"deployment={key}", file=output)


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("claim")
    actions.add_parser("success").add_argument("id", type=int)
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        raise ValueError("Requires a manual Actions run")
    if args.action == "success":
        success(args.id)
        return
    receipt = json.loads(Path("candidate/release.json").read_text(encoding="utf-8"))
    run, artifact = os.environ["CANDIDATE_RUN"], os.environ["ARTIFACT"]
    if not all(re.fullmatch("[1-9][0-9]*", n) for n in (run, artifact)) or receipt["sha"] != os.environ["GITHUB_SHA"]:
        raise ValueError("Invalid candidate identity")
    key = claim(receipt, run, artifact, os.environ["PLATFORM"], os.environ.get("TARGET", ""))
    output_deployment(key)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"distribution: {exc}")
