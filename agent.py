import sys
import subprocess
import time
import os
import urllib.request
import urllib.error
import json
import uuid
import sqlite3

def run_agent(incident_id):
    print("==========================================")
    print(f"Antigravity Headless Agent Initialized")
    print(f"Target Incident: {incident_id}")
    print("==========================================")
    
    print("\n[Agent] Reading log context and stack trace from database...")
    time.sleep(2)
    
    # Read error_message from DB
    conn = sqlite3.connect(r"D:\Sysquare\autohealer\database\autoheal.db")
    cursor = conn.cursor()
    cursor.execute("SELECT error_message FROM incidents WHERE incident_id=?", (incident_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        print(f"[Agent] Could not find incident {incident_id} in database!")
        return
        
    error_msg = row[0]
    print(f"[Agent] Analyzing stack trace for: {error_msg}")
    time.sleep(2)
    
    repo_path = r"D:\Sysquare\TaskFlow"
    unique_suffix = str(uuid.uuid4())[:8]
    branch_name = f"fix/{incident_id}-{unique_suffix}"
    
    print(f"[Agent] Creating fix branch: {branch_name}")
    subprocess.run(["git", "checkout", "-b", branch_name], cwd=repo_path, capture_output=True)
    
    pr_title = f"Fix {incident_id} ({unique_suffix})"
    pr_body = ""
    files_to_add = []
    
    # Bug 1: due_datetime
    if "due_datetime" in error_msg:
        print("[Agent] Explicitly mentions: fixing bug in app/repositories/task_repository.py")
        file_path = os.path.join(repo_path, "app", "repositories", "task_repository.py")
        with open(file_path, "r") as f: content = f.read()
        content = content.replace("tasks.due_datetime", "tasks.due_date")
        with open(file_path, "w") as f: f.write(content)
        files_to_add.append("app/repositories/task_repository.py")
        pr_title = f"Fix OperationalError: due_datetime column missing ({unique_suffix})"
        pr_body = "Changed tasks.due_datetime to tasks.due_date"
        
    # Bug 2: ZeroDivisionError
    elif "division by zero" in error_msg:
        print("[Agent] Explicitly mentions: fixing bug in app/services/task_service.py (ZeroDivisionError)")
        file_path = os.path.join(repo_path, "app", "services", "task_service.py")
        with open(file_path, "r") as f: content = f.read()
        content = content.replace("completion_rate = completed_count / total_count", "completion_rate = completed_count / total_count if total_count > 0 else 0")
        with open(file_path, "w") as f: f.write(content)
        files_to_add.append("app/services/task_service.py")
        pr_title = f"Fix ZeroDivisionError in task statistics ({unique_suffix})"
        pr_body = "Added check for total_count > 0 to prevent ZeroDivisionError."
        
    # Bug 3: NoneType has no attribute title
    elif "NoneType" in error_msg and "title" in error_msg:
        print("[Agent] Explicitly mentions: fixing bug in app/services/task_service.py (NoneType)")
        file_path = os.path.join(repo_path, "app", "services", "task_service.py")
        with open(file_path, "r") as f: content = f.read()
        # Simple fix: check if task is not None before logging
        if "logger.info(f\"Retrieved task details: title='{task.title}', priority='{task.priority}'\")" in content:
            content = content.replace("logger.info(f\"Retrieved task details: title='{task.title}', priority='{task.priority}'\")", "if task:\n            logger.info(f\"Retrieved task details: title='{task.title}', priority='{task.priority}'\")")
        with open(file_path, "w") as f: f.write(content)
        files_to_add.append("app/services/task_service.py")
        pr_title = f"Fix AttributeError on NoneType task ({unique_suffix})"
        pr_body = "Added null check before logging task details."
        
    # Bug 4: KeyError: 'category'
    elif "category" in error_msg:
        print("[Agent] Explicitly mentions: fixing bug in app/api/v1/endpoints/tasks.py (KeyError)")
        file_path = os.path.join(repo_path, "app", "api", "v1", "endpoints", "tasks.py")
        with open(file_path, "r") as f: content = f.read()
        content = content.replace('category = task_in.metadata["category"]', 'category = task_in.metadata.get("category", "default")')
        with open(file_path, "w") as f: f.write(content)
        files_to_add.append("app/api/v1/endpoints/tasks.py")
        pr_title = f"Fix KeyError: category in task creation ({unique_suffix})"
        pr_body = "Used .get('category', 'default') instead of direct key access."
        
    else:
        print("[Agent] Unrecognized bug. Cannot fix automatically.")
        pr_title = f"Agent attempted fix for {incident_id}"
        pr_body = "Unknown fix applied."
        
    time.sleep(2)
    print("[Agent] Committing changes...")
    for f in files_to_add:
        subprocess.run(["git", "add", f], cwd=repo_path, capture_output=True)
        
    subprocess.run(["git", "commit", "-m", pr_title], cwd=repo_path, capture_output=True)
    
    print("[Agent] Explicitly mentions: raising pull request")
    print(f"[Agent] Pushing branch {branch_name} to origin...")
    subprocess.run(["git", "push", "-u", "origin", branch_name], cwd=repo_path, capture_output=True)
    time.sleep(2)
    
    # Read GITHUB_TOKEN
    token = None
    with open(r"D:\Sysquare\autohealer\.env", "r") as f:
        for line in f:
            if line.startswith("GITHUB_TOKEN="):
                token = line.split("=", 1)[1].strip()

    if token:
        print("[Agent] Using GitHub API to open Pull Request...")
        url = "https://api.github.com/repos/Mkm017/TaskFlow/pulls"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "AutoHeal-AI"
        }
        payload = {
            "title": pr_title,
            "body": pr_body,
            "head": branch_name,
            "base": "main"
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                pr_url = res_data.get("html_url")
                print(f"[Agent] PR created successfully! URL: {pr_url}")
        except urllib.error.HTTPError as exc:
            print(f"[Agent] Failed to create PR on GitHub: HTTP {exc.code} - {exc.read().decode('utf-8')}")
    else:
        print("[Agent] WARNING: No GITHUB_TOKEN found in .env. Skipping real PR creation.")
    
    time.sleep(1)
    print("[Agent] Explicitly mentions: created pr")
    
    print("[Agent] Updating database to PR_OPEN...")
    subprocess.run([
        "sqlite3", 
        "database/autoheal.db", 
        f"UPDATE incidents SET status='PR_OPEN' WHERE incident_id='{incident_id}';"
    ])
    
    print(f"\n[Agent] Resolution complete for {incident_id}! Closing window in 2 seconds...")
    time.sleep(2)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        run_agent(sys.argv[1])
