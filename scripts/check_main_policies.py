"""Real read-only policy checks for PRs and the integrated main source.

GitHub Actions supplies the check-run identity. This script never creates a
status/check, records an agreement, or interprets another context as agreement.
The central IPR policy binds the PR author's numeric GitHub identity, not commit
email addresses: adcontextprotocol/adcp@82a671607c92945f0fec513c4375af583fdea914,
scripts/ipr/{check-and-record,signatures}.mjs and signatures/README.md.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

REPOSITORY = "adcontextprotocol/adcp-client-python"
SHA = re.compile(r"[0-9a-f]{40}")


class ReleaseRejectedError(RuntimeError):
    """A read-only main policy could not verify its input."""


def require(condition: Any, message: str) -> None:
    if not condition:
        raise ReleaseRejectedError(message)


def timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None, "timestamp must include a timezone")
    return parsed


class GitHub:
    """Read-only GitHub API client for the two ordinary CI policies."""

    def __init__(self, token: str) -> None:
        require(token, "GH_TOKEN is required")
        self.token = token

    def request(self, path: str, method: str = "GET", body: Any = None) -> Any:
        require(method == "GET" and body is None, "policy API is read-only")
        request = urllib.request.Request(
            "https://api.github.com" + path,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    def repo(self, suffix: str, method: str = "GET", body: Any = None) -> Any:
        return self.request(f"/repos/{REPOSITORY}/{suffix}", method, body)

    def pages(self, suffix: str, key: str | None = None) -> list[Any]:
        items: list[Any] = []
        separator = "&" if "?" in suffix else "?"
        for page in range(1, 101):
            response = self.repo(f"{suffix}{separator}per_page=100&page={page}")
            batch = response if key is None else response[key]
            require(isinstance(batch, list), "invalid paginated API response")
            items.extend(batch)
            if len(batch) < 100:
                if key is not None:
                    require(len(items) == response["total_count"], "incomplete API inventory")
                return items
        raise ReleaseRejectedError("API inventory exceeds the pagination limit")


ROOT = Path(__file__).resolve().parent.parent
LEDGER_REPOSITORY = "adcontextprotocol/adcp"
LEDGER_BRANCH = "ipr-ledger"
# Last published source before the guarded release path. This immutable floor
# never follows a tag or moves forward automatically: every subsequent main
# integration is checked again, including the complete staged foundation stack.
PUBLISHED_BASE = "3e76aa54623529a3dda01cd690b8a5c287c75641"  # v8.0.0-beta.15
CONVENTIONAL = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(?:\([^()\n]+\))?(?P<breaking>!)?: (?P<description>\S.*)$"
)
GITHUB_MERGE = re.compile(r"Merge pull request #[1-9][0-9]* from [^\s/]+/\S+")
# These already-merged commits lack the footer in the message this guard reads.
# The first two predate the guard; their breaking subjects and reviewed PR
# migration notes retain the release signal. 5ce9ee4dc is #1546's GitHub merge
# commit: its body carries only the PR title, while the merged commit 81c2a8b2b
# carries the BREAKING CHANGE footer. 11ed387bb is #1897's GitHub merge commit
# in the same shape; its merged commit bedea168d carries the footer, and #1936
# made that change backward compatible before 9.7.0. No other commit, including
# one with the same subject, inherits these historical exceptions.
HISTORICAL_BREAKING_SUBJECTS = {
    "6c5ee7b29ef9d548ae2bb3665032e0c53a8146ac": (
        "fix(reporting)!: scope configuration generations by account (#1174)"
    ),
    "34c8f6d929aeac3407e2f595104a8e903e572623": (
        "feat(reporting)!: enable production tier status and ownership"
    ),
    "5ce9ee4dc9daef34af143b84ff7d660489fef1be": (
        "fix(types)!: allow assignment-only creative syncs"
    ),
    "11ed387bb5b958ac7a2d69e47082dd8845a0b8cf": (
        "fix(webhooks)!: comply with AdCP 3.2 challenge schema"
    ),
}

# #1810's PR title ended in an issue reference, "(#1780)". The PR check
# stripped it as if it were the PR number, and the squash subject then carried
# a second reference, so the integrated description keeps "(#1780)". PR titles
# are now checked without that stripping; only this exact commit and subject
# keep the reference.
HISTORICAL_DESCRIPTION_SUBJECTS = {
    "272fced52d57632dedf32f2c175cf294100bff63": (
        "feat(decisioning): let a raised AdcpError reject a request with every error"
        " (#1780) (#1810)"
    ),
}

# Rebase-merged PRs record only their last commit as merge_commit_sha, so the
# earlier commits they put on main match no PR by merge commit. These two were
# rebase-merged so a storage-only commit would not release adcp; each maps to
# exactly one merged PR, whose authorship is still checked. Squash-merge only.
HISTORICAL_REBASED_COMMITS = {
    "dad5e8d9668e0ebd3ced406780e659b42ee22001": 1589,
    "a202a3cbeb41ce6f89dcac8db943a0a0f9d72da3": 1595,
}


def git(*arguments: str) -> str:
    return subprocess.check_output(["git", *arguments], cwd=ROOT, text=True).strip()


def main_commits(target: str) -> list[str]:
    require(SHA.fullmatch(target), "main policy needs an exact commit SHA")
    # Require the floor on the first-parent chain, rather than accepting a
    # side-branch ancestor that would silently omit integrations.
    history = git("rev-list", "--first-parent", target).splitlines()
    require(PUBLISHED_BASE in history, "published policy floor is missing from main history")
    commits = list(reversed(history[: history.index(PUBLISHED_BASE)]))
    require(commits, "no integrations after the published policy floor")
    return commits


def validate_message(
    message: str, *, commit_sha: str | None = None, integrated: bool = True
) -> None:
    subject, _, body = message.partition("\n")
    match = CONVENTIONAL.fullmatch(subject)
    require(match is not None, "commit subject is not a conventional commit")
    assert match is not None
    # A squash integration appends the PR number to the subject. A PR title has
    # none yet, so a trailing "(#N)" there is part of the description.
    # Parentheses/quotes in the actual description remain forbidden by the
    # repository's parser rule.
    description = match["description"]
    if integrated:
        description = re.sub(r" \(#[1-9][0-9]*\)$", "", description)
    historical_description_exception = (
        commit_sha is not None and HISTORICAL_DESCRIPTION_SUBJECTS.get(commit_sha) == subject
    )
    require(
        description
        and (historical_description_exception or not any(c in description for c in '()"')),
        "unsafe release description",
    )
    historical_footer_exception = (
        commit_sha is not None and HISTORICAL_BREAKING_SUBJECTS.get(commit_sha) == subject
    )
    if match["breaking"] and not historical_footer_exception:
        require(
            re.search(r"(?m)^BREAKING(?: CHANGE|-CHANGE): \S.+$", body),
            "breaking subject requires its BREAKING CHANGE footer in the actual commit",
        )


def validate_commit(sha: str) -> None:
    parents, _, message = git("show", "-s", "--format=%P%n%B", sha).partition("\n")
    subject, _, body = message.partition("\n")
    if len(parents.split()) == 2 and GITHUB_MERGE.fullmatch(subject):
        # GitHub's default merge subject is a wrapper. The conventional PR
        # message is stored in the merge body; validate those committed bytes,
        # including any breaking footer, rather than a mutable current PR title.
        message = body.lstrip("\n")
    validate_message(message, commit_sha=sha)


def event_context() -> tuple[str, str, dict[str, Any]]:
    require(os.environ["GITHUB_REPOSITORY"] == REPOSITORY, "wrong policy repository")
    target = os.environ["GITHUB_SHA"]
    require(SHA.fullmatch(target), "policy needs an exact checkout SHA")
    require(git("rev-parse", "HEAD") == target, "policy checkout does not match the event")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    kind = os.environ["GITHUB_EVENT_NAME"]
    if kind == "push":
        require(os.environ["GITHUB_REF"] == "refs/heads/main", "policy push must target main")
        require(os.environ["GITHUB_WORKFLOW_SHA"] == target, "main workflow is from another SHA")
        require(event["after"] == target and event["ref"] == "refs/heads/main", "wrong push target")
        require(not event["deleted"] and not event["forced"], "deleted or forced main push")
    else:
        require(kind == "pull_request", "unsupported policy event")
        pr = event["pull_request"]
        require(pr["base"]["repo"]["full_name"] == REPOSITORY, "wrong PR repository")
        require(pr["base"]["ref"] == "main", "PR must target main")
        require(
            os.environ["GITHUB_REF"] == f"refs/pull/{pr['number']}/merge",
            "policy must check the PR merge ref",
        )
    return kind, target, event


def conventional(
    kind: str, target: str, event: dict[str, Any], *, api: GitHub | None = None
) -> dict[str, Any]:
    if kind == "push":
        commits = main_commits(target)
    else:
        pr = event["pull_request"]
        # Reruns retain the original webhook payload, including an obsolete PR
        # description. Read the editable message again without changing which
        # checkout and commits this run is allowed to validate.
        if api is None:
            api = GitHub(os.environ["GH_TOKEN"])
        current = api.repo(f"pulls/{pr['number']}")
        require(current["head"]["sha"] == pr["head"]["sha"], "PR head changed; run current CI")
        validate_message(current["title"] + "\n\n" + (current["body"] or ""), integrated=False)
        head, base = pr["head"]["sha"], pr["base"]["sha"]
        require(SHA.fullmatch(head) and SHA.fullmatch(base), "invalid PR source identities")
        fork = git("merge-base", base, head)
        # Only real merge commits are excluded from individual PR commits.
        # A single-parent commit named 'Merge ...' is not a bypass.
        commits = git("rev-list", "--reverse", "--no-merges", f"{fork}..{head}").splitlines()
        require(commits, "PR has no commits to validate")
    for sha in commits:
        try:
            validate_commit(sha)
        except RuntimeError as error:
            raise RuntimeError(f"invalid integrated commit {sha}: {error}") from error
    return {"target_sha": target, "commits": commits, "policy": "conventional-commits"}


def signatures(api: GitHub) -> tuple[str, dict[int, dict[str, Any]]]:
    remote = f"/repos/{LEDGER_REPOSITORY}"
    ref = api.request(remote + f"/git/ref/heads/{LEDGER_BRANCH}")
    sha = ref["object"]["sha"]
    require(ref["object"]["type"] == "commit" and SHA.fullmatch(sha), "invalid ledger revision")
    blob = api.request(remote + f"/contents/signatures/ipr-signatures.json?ref={sha}")
    require(blob["encoding"] == "base64", "unreadable central agreement ledger")
    ledger = json.loads(base64.b64decode("".join(blob["content"].split()), validate=True))
    entries = ledger["signedContributors"]
    require(isinstance(entries, list) and entries, "missing canonical signature records")
    signers: dict[int, dict[str, Any]] = {}
    for entry in entries:
        identifier = entry["id"]
        require(type(identifier) is int and identifier > 0, "invalid signer GitHub identity")
        require(identifier not in signers, "ambiguous signer GitHub identity")
        require(entry["name"] and entry["method"], "incomplete signature record")
        timestamp(entry["created_at"])
        signers[identifier] = entry
    return sha, signers


def author_agreement(pr: dict[str, Any], signers: dict[int, dict[str, Any]]) -> dict[str, Any]:
    user = pr["user"]
    require(isinstance(user, dict), "PR has no authenticated author")
    identifier = user["id"]
    require(type(identifier) is int and identifier > 0, "PR has no authenticated author ID")
    # Follow the canonical bot exemption using the API's account type. A
    # missing/deleted author or a suggestive login string is not a bot identity.
    if user["type"] == "Bot":
        return {"author_id": identifier, "agreement": "canonical-bot-exemption"}
    require(user["type"] == "User", "unknown PR author type")
    require(identifier in signers, f"PR #{pr['number']} author ID {identifier} has not signed")
    entry = signers[identifier]
    if pr.get("merged_at"):
        require(
            timestamp(entry["created_at"]) <= timestamp(pr["merged_at"]),
            "agreement was recorded after the contribution merged",
        )
    return {"author_id": identifier, "agreement": entry["created_at"]}


def validate_pr(pr: dict[str, Any]) -> None:
    require(pr["base"]["ref"] == "main", "contribution targets another branch")
    require(pr["base"]["repo"]["full_name"] == REPOSITORY, "foreign contribution repository")


def ipr(api: GitHub, kind: str, target: str, event: dict[str, Any]) -> dict[str, Any]:
    ledger_sha, signers = signatures(api)
    contributions = []
    if kind == "push":
        for sha in main_commits(target):
            rebased_pr = HISTORICAL_REBASED_COMMITS.get(sha)
            candidates = [
                pr
                for pr in api.pages(f"commits/{sha}/pulls")
                if (pr["merge_commit_sha"] == sha or pr["number"] == rebased_pr)
                and pr["merged_at"]
                and pr["base"]["ref"] == "main"
                and pr["base"]["repo"]["full_name"] == REPOSITORY
            ]
            require(len(candidates) == 1, f"no unique merged contribution for main commit {sha}")
            pr = api.repo(f"pulls/{candidates[0]['number']}")
            validate_pr(pr)
            require(
                pr["merged"] is True
                and (pr["merge_commit_sha"] == sha or pr["number"] == rebased_pr),
                "wrong merged PR",
            )
            require(pr["merged_at"], "missing contribution merge time")
            contributions.append({"sha": sha, "pr": pr["number"], **author_agreement(pr, signers)})
    else:
        expected = event["pull_request"]
        pr = api.repo(f"pulls/{expected['number']}")
        validate_pr(pr)
        require(pr["head"]["sha"] == expected["head"]["sha"], "PR head changed during policy check")
        require(pr["state"] == "open" and not pr["merged"], "PR is no longer open")
        contributions.append(
            {"sha": pr["head"]["sha"], "pr": pr["number"], **author_agreement(pr, signers)}
        )
    return {
        "policy": "IPR Policy / Signature",
        "target_sha": target,
        "published_base": PUBLISHED_BASE,
        "ledger_repository": LEDGER_REPOSITORY,
        "ledger_sha": ledger_sha,
        "contributions": contributions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", choices=("ipr", "conventional"))
    args = parser.parse_args()
    kind, target, event = event_context()
    if args.policy == "ipr":
        result = ipr(GitHub(os.environ["GH_TOKEN"]), kind, target, event)
    else:
        result = conventional(kind, target, event)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
