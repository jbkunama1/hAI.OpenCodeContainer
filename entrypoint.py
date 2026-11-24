#!/usr/bin/env python3
"""Build OpenCode v1 configuration and supervise both required processes."""
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time
import urllib.request

def build_config(env):
    config = json.loads(env.get("OPENCODE_CONFIG_CONTENT") or "{}")
    config.setdefault("snapshot", False)
    config.setdefault("autoupdate", False)
    providers = config.setdefault("provider", {})
    local = env.get("LOCAL_ENDPOINT", "").strip()
    if local:
        providers.setdefault("openai", {}).setdefault("options", {}).update({"baseURL": local, "apiKey": env.get("OPENAI_API_KEY", "")})
    endpoint = env.get("CUSTOM_OPENAI_ENDPOINT", "").strip()
    if endpoint:
        models = [m.strip() for m in env.get("CUSTOM_OPENAI_MODELS", "").split(",") if m.strip()]
        key = env.get("CUSTOM_OPENAI_API_KEY") or env.get("OPENAI_API_KEY", "")
        if not models:
            headers = {"Authorization": "Bearer " + key} if key else {}
            try:
                req = urllib.request.Request(endpoint.rstrip("/") + "/models", headers=headers)
                with urllib.request.urlopen(req, timeout=5) as response:
                    data = json.load(response)
                models = [item["id"] for item in data.get("data", []) if isinstance(item.get("id"), str)]
            except Exception:
                print("Custom model discovery failed; set CUSTOM_OPENAI_MODELS explicitly", file=sys.stderr)
        custom = providers.setdefault("custom_openai", {})
        custom.update({"npm": "@ai-sdk/openai-compatible", "name": "Custom OpenAI", "options": {"baseURL": endpoint, "apiKey": key}})
        custom.setdefault("models", {}).update({m: {"name": m} for m in models})
        if not custom["models"]:
            print("Custom provider has no models; set CUSTOM_OPENAI_MODELS", file=sys.stderr)
    mcp = config.setdefault("mcp", {})
    mcp["integrated"] = {"type": "remote", "url": "http://127.0.0.1:9000/mcp", "oauth": False, "headers": {"Authorization": "Bearer " + env["OPENCODE_MCP_TOKEN"]}}
    endpoint = env.get("CUSTOM_MCP_ENDPOINT", "").strip()
    if endpoint:
        remote = {"type": "remote", "url": endpoint, "oauth": False}
        if env.get("CUSTOM_MCP_TOKEN"):
            remote["headers"] = {"Authorization": "Bearer " + env["CUSTOM_MCP_TOKEN"]}
        mcp["custom"] = remote
    if env.get("OPENCODE_MODEL"):
        config["model"] = env["OPENCODE_MODEL"]
    return config

def main():
    if not os.environ.get("OPENCODE_SERVER_PASSWORD"):
        raise RuntimeError("OPENCODE_SERVER_PASSWORD must be set")
    root = Path("/root/.local/share/opencode")
    root.mkdir(parents=True, exist_ok=True)
    token_file = root / "mcp-token"
    if not os.environ.get("OPENCODE_MCP_TOKEN"):
        try:
            token = token_file.read_text().strip()
        except FileNotFoundError:
            token = secrets.token_urlsafe(48)
            fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as handle:
                handle.write(token + "\n")
        if not token:
            raise RuntimeError("Empty persisted MCP token")
        os.environ["OPENCODE_MCP_TOKEN"] = token
    os.environ["OPENCODE_CONFIG_CONTENT"] = json.dumps(build_config(os.environ))
    os.environ["OPENCODE_MCP_PORT"] = "9000"
    os.environ["OPENCODE_MCP_HEALTH_PORT"] = "9001"
    children = []
    def stop(*_):
        for child in children:
            if child.poll() is None:
                child.terminate()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    try:
        children.append(subprocess.Popen([sys.executable, "/app/mcp_server.py"]))
        for _ in range(50):
            if children[0].poll() is not None:
                raise RuntimeError("MCP server exited during startup")
            try:
                with urllib.request.urlopen("http://127.0.0.1:9001/health", timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("MCP health check timed out")
        children.append(subprocess.Popen(sys.argv[1:] or ["opencode", "web", "--port", "8076", "--hostname", "0.0.0.0"]))
        while all(child.poll() is None for child in children):
            time.sleep(0.5)
        raise RuntimeError("A required service exited")
    finally:
        stop()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()

if __name__ == "__main__":
    main()
