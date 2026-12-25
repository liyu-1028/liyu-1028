"""Refresh the profile from GitHub's merged PRs using the authenticated gh CLI."""

import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote_plus

USER = "liyu-1028"
START = "<!-- contributions:start -->"
END = "<!-- contributions:end -->"
QUERY = """
query($login: String!, $endCursor: String) {
  user(login: $login) {
    pullRequests(first: 100, after: $endCursor, states: MERGED) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title mergedAt url
        repository { nameWithOwner visibility }
      }
    }
  }
}
"""


def fetch_prs():
    pages = json.loads(subprocess.check_output([
        "gh", "api", "graphql", "--paginate", "--slurp",
        "-f", f"login={USER}", "-f", f"query={QUERY}",
    ]))
    for page in pages:
        for pr in page["data"]["user"]["pullRequests"]["nodes"]:
            repo = pr["repository"]
            if repo["visibility"] != "PUBLIC":
                continue
            if repo["nameWithOwner"].split("/")[0].lower() != USER.lower():
                yield pr


def render(prs):
    if not prs:
        raise ValueError("No public contributions returned. Keeping the existing README.")
    repos = {pr["repository"]["nameWithOwner"] for pr in prs}
    recent = sorted(prs, key=lambda pr: pr["mergedAt"], reverse=True)[:5]
    query = quote_plus(f"is:pr is:merged is:public author:{USER} -user:{USER}")
    lines = [
        f"已有 **{len(repos)}** 个公开项目合并了我提交的 "
        f"[**{len(prs)} 个 PR**](https://github.com/search?q={query}&type=pullrequests)。",
        "",
        "<details>",
        f"<summary>最近合并的 {len(recent)} 个 PR</summary>",
        "",
        "| 合并日期 | 项目 | PR |",
        "| --- | --- | --- |",
    ]
    for pr in recent:
        repo = pr["repository"]["nameWithOwner"]
        # Treat titles as plain text, including Markdown links and table delimiters.
        title = re.sub(r"([\\`*_{}\[\]()<>|&~])", r"\\\1", " ".join(pr["title"].split()))
        lines.append(
            f"| {pr['mergedAt'][:10]} | [{repo}](https://github.com/{repo}) "
            f"| [#{pr['number']} {title}]({pr['url']}) |"
        )
    return "\n".join([*lines, "", "</details>"])


def update(readme, content):
    if readme.count(START) != 1 or readme.count(END) != 1 or readme.index(START) > readme.index(END):
        raise ValueError("Expected one pair of contribution markers in README.md")
    return readme.split(START)[0] + f"{START}\n{content}\n{END}" + readme.split(END)[1]


if __name__ == "__main__":
    path = Path("README.md")
    original = path.read_text(encoding="utf-8")
    updated = update(original, render(list(fetch_prs())))
    if updated != original:
        path.write_text(updated, encoding="utf-8")
