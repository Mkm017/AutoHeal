# ruff: noqa: E402, E501
# mypy: ignore-errors
from __future__ import annotations

import os
import sys
from pathlib import Path

# Set dummy environment variables for Pydantic settings before any modules are imported
os.environ["DATABASE_PATH"] = "database/autoheal.db"
os.environ["LOG_LEVEL"] = "INFO"
os.environ["CHECK_INTERVAL_SECONDS"] = "60"
os.environ["MAX_RETRIES"] = "2"
os.environ["ANTIGRAVITY_EXECUTABLE"] = "bin/antigravity"
os.environ["GITHUB_TOKEN"] = "test-token"

# Ensure project root is in sys.path
project_root = Path(__file__).parent.parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# Resolve mcp package namespace collision by force-registering in sys.modules
import importlib.util
import types

import mcp  # noqa: F401

mcp_dir = project_root / "mcp"

# Register local namespaces in sys.modules
mcp_tools = types.ModuleType("mcp.tools")
sys.modules["mcp.tools"] = mcp_tools

# 1. Create specs and modules (stubs) and put them in sys.modules first
server_spec = importlib.util.spec_from_file_location("mcp.server", mcp_dir / "server.py")
server_mod = importlib.util.module_from_spec(server_spec)
sys.modules["mcp.server"] = server_mod

incident_spec = importlib.util.spec_from_file_location("mcp.tools.incident", mcp_dir / "tools" / "incident.py")
incident_mod = importlib.util.module_from_spec(incident_spec)
sys.modules["mcp.tools.incident"] = incident_mod
mcp_tools.incident = incident_mod

logs_spec = importlib.util.spec_from_file_location("mcp.tools.logs", mcp_dir / "tools" / "logs.py")
logs_mod = importlib.util.module_from_spec(logs_spec)
sys.modules["mcp.tools.logs"] = logs_mod
mcp_tools.logs = logs_mod

workflow_spec = importlib.util.spec_from_file_location("mcp.tools.workflow", mcp_dir / "tools" / "workflow.py")
workflow_mod = importlib.util.module_from_spec(workflow_spec)
sys.modules["mcp.tools.workflow"] = workflow_mod
mcp_tools.workflow = workflow_mod

# 2. Execute the modules in order
server_spec.loader.exec_module(server_mod)
incident_spec.loader.exec_module(incident_mod)
logs_spec.loader.exec_module(logs_mod)
workflow_spec.loader.exec_module(workflow_mod)
