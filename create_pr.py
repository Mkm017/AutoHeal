import os
import urllib.request
import urllib.error
import json

# Parse .env
token = None
with open(r"D:\Sysquare\autohealer\.env", "r") as f:
    for line in f:
        if line.startswith("GITHUB_TOKEN="):
            token = line.split("=", 1)[1].strip()

if not token:
    print("Could not find GITHUB_TOKEN")
    exit(1)

url = "https://api.github.com/repos/Mkm017/TaskFlow/pulls"
headers = {
    "Authorization": f"Bearer {token}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "Content-Type": "application/json",
    "User-Agent": "AutoHeal-AI"
}

payload = {
    "title": "Fix OperationalError in GET /api/v1/tasks/",
    "body": "Fixed `due_datetime` reference which didn't exist in the SQLite DB schema. Changed it to `due_date`.",
    "head": "fix/INC-0001",
    "base": "main"
}

req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers=headers,
    method="POST"
)

try:
    with urllib.request.urlopen(req) as response:
        res_data = json.loads(response.read().decode("utf-8"))
        print("PR Created Successfully!")
        print("PR URL:", res_data.get("html_url"))
except urllib.error.HTTPError as exc:
    err_body = exc.read().decode("utf-8")
    print(f"Failed to create PR: HTTP {exc.code}")
    print(err_body)
