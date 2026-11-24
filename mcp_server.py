#!/usr/bin/env python3
"""Stateless MCP HTTP endpoint with bearer authentication and a health listener."""
import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOOL = {"name": "echo", "description": "Echo text to check the MCP connection", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}

def make_handler(token, health_only=False):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body=None):
            data = b"" if body is None else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health":
                self.reply(200, {"status": "healthy"})
            else:
                self.reply(405 if self.path == "/mcp" else 404)

        def do_POST(self):
            if health_only or self.path != "/mcp":
                self.reply(404)
                return
            supplied = self.headers.get("Authorization", "")
            if not hmac.compare_digest(supplied.encode(), ("Bearer " + token).encode()):
                self.reply(401, {"error": "Unauthorized"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 1048576:
                    self.reply(413)
                    return
                request = json.loads(self.rfile.read(length))
                if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or not isinstance(request.get("method"), str):
                    raise ValueError("Invalid request")
            except (ValueError, TypeError):
                self.reply(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}})
                return
            method = request["method"]
            if "id" not in request:
                self.reply(202)
                return
            params = request.get("params", {})
            result, error = None, None
            if not isinstance(params, dict):
                error = {"code": -32602, "message": "Invalid params"}
            elif method == "initialize":
                versions = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
                requested = params.get("protocolVersion")
                result = {"protocolVersion": requested if requested in versions else "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "hAI.OpenCodeContainer", "version": "1.1.0"}}
            elif method == "ping":
                result = {}
            elif method in ("tools/list", "tools.list"):
                result = {"tools": [TOOL]}
            elif method == "tools/call":
                args = params.get("arguments", {})
                if params.get("name") != "echo" or not isinstance(args, dict) or not isinstance(args.get("text"), str):
                    error = {"code": -32602, "message": "Expected echo with a text argument"}
                else:
                    result = {"content": [{"type": "text", "text": args["text"]}]}
            else:
                error = {"code": -32601, "message": "Method not found"}
            self.reply(200, {"jsonrpc": "2.0", "id": request["id"], **({"error": error} if error else {"result": result})})
    return Handler

def start_server():
    token = os.environ.get("OPENCODE_MCP_TOKEN", "")
    if not token:
        raise RuntimeError("OPENCODE_MCP_TOKEN must be set")
    port = int(os.environ.get("OPENCODE_MCP_PORT", os.environ.get("MCP_PORT", "9000")))
    health_port = int(os.environ.get("OPENCODE_MCP_HEALTH_PORT", "9001"))
    health = ThreadingHTTPServer(("0.0.0.0", health_port), make_handler(token, True))
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(token))
    threading.Thread(target=health.serve_forever, daemon=True).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()
        health.shutdown()
        health.server_close()

if __name__ == "__main__":
    start_server()
