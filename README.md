# AutoHealer AI

AutoHealer AI is an **autonomous self-healing framework** that monitors application logs, detects exceptions, analyzes the root cause of the crash, and automatically launches a repair agent to fix the code, run local tests, and open a Pull Request on GitHub.

---

## 1. System Architecture

The orchestrator continuously tails the target application's log file, manages incident states in SQLite, and launches a background agent to autonomously implement fixes using standard and custom Model Context Protocol (MCP) tools.

![AutoHealer Architecture](./images/autohealer_architecture.png)

---

## 2. Complete Workflow Diagram

The operational sequence below details how log lines flow from detection, through fingerprinting and deduplication, into the AI-agent repair cycle, and finally to pull request submission:

```text
              Scheduler
                      │
                      ▼
               Read Application Logs
                      │
                      ▼
               Parse Runtime Errors
                      │
                      ▼
           Generate Error Fingerprint
                      │
                      ▼
           Duplicate Incident Check
              │                 │
             Yes               No
              │                 │
          Ignore Error          ▼
                       Create Incident (NEW)
                               │
                               ▼
                    Launch Antigravity Agent
                               │
                               ▼
                  The orchestrator launches the agent with only an Incident ID.
                  The agent retrieves all incident information, log snapshots, 
                  and performs workflow operations through MCP.
                               │
       ┌───────────────────────┼────────────────────────┐
       │                       │                        │
       ▼                       ▼                        ▼
 AutoHeal MCP          Filesystem MCP      Git / GitHub / Terminal MCP
                               │
                               ▼
                     Repository Investigation
                               │
                               ▼
                           Code Fix
                               │
                               ▼
                        Validate Changes
                               │
                     ┌─────────┴─────────┐
                     │                   │
                  Success             Failure
                     │                   │
                     ▼                   ▼
           Create Branch           Increment Attempt
           Commit & Push                 │
           Create Pull Request           │
                     │              Attempts < 2 ?
                     ▼               │           │
          Update Incident       Yes          No
             → PR_OPEN           │            │
                                 ▼            ▼
                          Retry Once     Update Status
                                            → FAILED
```

---

## 3. Installation & Setup

1. **Clone the Repository**:
   Ensure you have cloned this repository onto your machine.

2. **Create a Virtual Environment**:
   Create and activate a local virtual environment:
   ```bash
   python -m venv .venv
   
   # On Windows (PowerShell)
   .venv\Scripts\activate

   # On Linux/macOS
   source .venv/bin/activate
   ```

3. **Install Dependencies**:
   Install all package requirements using `pip`:
   ```bash
   pip install -r requirements.txt
   # OR if using uv
   uv pip install -r pyproject.toml
   ```

---

## 4. Configuration

To run AutoHealer, you need to configure two main files in the root folder: **`.env`** and **`project.yaml`**.

### A. The `.env` Configuration File
Create a `.env` file in the root directory using the template provided in [.env.example](/.env.example). It holds the global environment configurations described below:

* **`DATABASE_PATH`**: Path to the SQLite database tracking incident status.
* **`LOG_LEVEL`**: Logging verbosity level (`DEBUG`, `INFO`, `WARNING`, `ERROR`).
* **`CHECK_INTERVAL_SECONDS`**: Tailing interval (how often the scheduler polls the logs, e.g., 20 seconds).
* **`MAX_RETRIES`**: Number of repair attempts before marking an incident as `FAILED`.
* **`ANTIGRAVITY_EXECUTABLE`**: Path to the client agent binary.
* **`GITHUB_TOKEN`**: A GitHub Personal Access Token (classic or fine-grained) with `repo` permissions, used to push fix branches and open Pull Requests.

### B. The `project.yaml` Configuration File
Create a `project.yaml` file in the root directory using the template provided in [project.yaml.example](/project.yaml.example). This file maps AutoHealer to your target project folder structure:

* **`project.name`**: Name of the target application.
* **`repository.path`**: Absolute folder path of the target project's Git repository.
* **`repository.default_branch`**: The target branch to branch off from and target PRs toward (e.g., `main` or `master`).
* **`logs.file`**: The absolute path to the log file written by the target application that AutoHealer should monitor.

---

## 5. How to Run

1. **Start the Orchestrator Daemon**:
   Run the main script from your activated virtual environment:
   ```bash
   python run.py
   ```
   The scheduler will boot, initialize the SQLite database, and begin polling the target logs every 20 seconds.

2. **Autonomous Resolution**:
   * When a crash/exception is logged, the orchestrator parses the traceback and checks if the fingerprint is unique.
   * If new, it registers the incident and launches the agent.
   * The agent patches the target codebase, runs tests, pushes the changes, and submits a Pull Request on GitHub.
   * The incident state transitions to `PR_OPEN` in the SQLite DB.
