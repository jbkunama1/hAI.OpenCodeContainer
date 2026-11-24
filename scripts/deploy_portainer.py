"""Update one existing stack, preserving its environment and volume names."""
import json
import os
from pathlib import Path
import urllib.request

def main():
    base = os.environ["PORTAINER_URL"].rstrip("/")
    key = os.environ["PORTAINER_TOKEN"]
    def api(path, method="GET", body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(base + "/api" + path, data=data, method=method, headers={"X-API-Key": key, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as response:
            return json.load(response)
    stack_id = os.environ.get("PORTAINER_STACK_ID", "").strip()
    if stack_id:
        if not stack_id.isdecimal():
            raise ValueError("PORTAINER_STACK_ID must be numeric")
        stack = api("/stacks/" + stack_id)
    else:
        name = os.environ.get("PORTAINER_STACK_NAME") or "opencode"
        matches = [s for s in api("/stacks") if s["Name"] == name]
        if len(matches) != 1:
            raise RuntimeError("Expected exactly one existing stack; set PORTAINER_STACK_ID")
        stack = api("/stacks/" + str(matches[0]["Id"]))
    if stack.get("Type") != 2:
        raise RuntimeError("Only existing Docker Compose stacks are supported")
    if stack.get("GitConfig"):
        raise RuntimeError("Git-managed stack: update from Git in Portainer; refusing to change management mode")
    env = stack.get("Env", [])
    if not any(e.get("name") == "OPENCODE_SERVER_PASSWORD" and e.get("value") for e in env):
        raise RuntimeError("Existing stack is missing OPENCODE_SERVER_PASSWORD")
    sha = os.environ["DEPLOY_SHA"]
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("Invalid DEPLOY_SHA")
    content = Path("docker-compose.portainer.yml").read_text()
    content = content.replace("hai.opencodecontainer:latest", "hai.opencodecontainer:sha-" + sha[:7])
    api("/stacks/" + str(stack["Id"]) + "?endpointId=" + str(stack["EndpointId"]), "PUT", {"StackFileContent": content, "Env": env, "Prune": False, "PullImage": True})
    print("Updated existing stack", stack["Id"], "to", sha)

if __name__ == "__main__":
    main()
