#!/usr/bin/env python3
"""
OpenCode MCP Server
JWT-authenticated MCP server integrated with OpenCode
"""

import json
import logging
import os
import secrets
import sys
from datetime import datetime, timedelta
import threading
import time

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# JWT error handling
try:
    from jwt.exceptions import PyJWTError
except ImportError:
    PyJWTError = Exception

# Configuration
SECRET_KEY = os.environ.get('OPENCODE_MCP_SECRET_KEY', secrets.token_urlsafe(32))
# TOKEN_EXPIRY removed - tokens have unlimited validity
MCP_PORT = int(os.environ.get('MCP_PORT', 9000))
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')

# Setup logging
logging.basicConfig(level=getattr(logging, LOG_LEVEL))
logger = logging.getLogger(__name__)

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

class MCPHandler(BaseHTTPRequestHandler):
    def _send_response(self, status_code, content, content_type='application/json'):
        """Send HTTP response"""
        self.send_response(status_code)
        self.send_header('Content-Type', content_type)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()
        self.wfile.write(content.encode())
    
    def _validate_token(self, auth_header):
        """Validate JWT token (no expiry check)"""
        if not auth_header or not auth_header.startswith('Bearer '):
            return None
        
        token = auth_header[7:]  # Remove 'Bearer ' prefix
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'], options={"verify_exp": False})
            return payload
        except PyJWTError:
            return None
    
    def _generate_token(self, user_id='opencode'):
        """Generate JWT token without expiry"""
        payload = {
            'user': user_id,
            'iat': datetime.utcnow()
        }
        return jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    
    def _handle_mcp_request(self, token_payload, method, params):
        """Handle MCP requests"""
        if method == 'tools.list':
            # List available tools
            tools = [
                {
                    "name": "echo",
                    "description": "Echo back the input text",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "text": {
                                "type": "string",
                                "description": "Text to echo back"
                            }
                        },
                        "required": ["text"]
                    }
                }
            ]
            return {"tools": tools}
        
            elif method == 'initialize':
                # Initialize the MCP server
                return {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {
                            "listChanged": True
                        },
                        "resources": {
                            "subscribe": False,
                            "read": False
                        },
                        "logging": {
                            "subscribe": False
                        }
                    },
                    "serverInfo": {
                        "name": "OpenCode MCP Server",
                        "version": "1.0.0"
                    }
                }
        
            elif method == 'echo':
                # Simple echo tool
                text = params.get('text', '')
                return {
                    "content": [
                        {
                            "type": "text",
                            "text": f"Echo: {text}"
                        }
                    ]
                }
        
            else:
                return {
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method}"
                    }
                }
    
    def _handle_options(self):
        """Handle CORS OPTIONS requests"""
        self._send_response(200, "")
    
    def do_OPTIONS(self):
        """Handle CORS OPTIONS requests"""
        self._handle_options()
    
    def do_POST(self):
        """Handle POST requests"""
        if self.path == '/mcp':
            # Extract authorization header
            auth_header = self.headers.get('Authorization')
            
            # Parse JSON request first to check method
            try:
                content_length = int(self.headers['Content-Length'])
                post_data = self.rfile.read(content_length)
                request_data = json.loads(post_data.decode('utf-8'))
                method = request_data.get('method', '')
            except:
                self._send_response(400, json.dumps({"error": "Invalid JSON"}))
                return
            
            # Special case for token creation (no token required)
            if method == 'tokens.create':
                token = self._generate_token()
                response = {
                    "jsonrpc": "2.0",
                    "result": {"token": token},
                    "id": request_data.get('id', 1)
                }
                self._send_response(200, json.dumps(response))
                return
            
            # Validate token for other requests
            if not auth_header:
                self._send_response(401, json.dumps({"error": "Missing Authorization header"}))
                return
            
            token_payload = self._validate_token(auth_header)
            if not token_payload:
                self._send_response(401, json.dumps({"error": "Invalid or expired token"}))
                return
            
            # Process MCP request
            try:
                method = request_data.get('method')
                params = request_data.get('params', {})
                result = self._handle_mcp_request(token_payload, method, params)
                
                response = {
                    "jsonrpc": "2.0",
                    "result": result,
                    "id": request_data.get('id', 1)
                }
                self._send_response(200, json.dumps(response))
            except Exception as e:
                logger.error(f"MCP request error: {e}")
                response = {
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32603,
                        "message": f"Internal error: {str(e)}"
                    },
                    "id": request_data.get('id', 1)
                }
                self._send_response(500, json.dumps(response))
        
        elif self.path == '/health':
            # Health check endpoint
            response = {
                "status": "healthy",
                "timestamp": datetime.utcnow().isoformat(),
                "version": "1.0.0"
            }
            self._send_response(200, json.dumps(response))
        
        else:
            self._send_response(404, json.dumps({"error": "Not found"}))
    
    def log_message(self, format, *args):
        """Override to use our logger"""
        logger.info(f"{self.address_string()} - {format % args}")

def start_server():
    """Start the MCP server"""
    server = HTTPServer(('', MCP_PORT), MCPHandler)
    logger.info(f"MCP Server started on port {MCP_PORT}")
    logger.info(f"Health check available on port {MCP_PORT + 1}")
    logger.info(f"Local access: http://localhost:{MCP_PORT}")
    logger.info(f"Network access: http://0.0.0.0:{MCP_PORT}")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server shutting down...")
        server.shutdown()
        sys.exit(0)

if __name__ == '__main__':
    # Import jwt here after checking config
    import jwt
    start_server()