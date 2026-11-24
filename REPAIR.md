# MCP and custom endpoint repair

Both default Dockerfiles now run OpenCode and the integrated MCP listener under one supervisor. OpenCode is pinned to 1.18.25 (v1 configuration); upgrade the pin deliberately with compatibility tests. Existing data/project volume names are unchanged. Dockerfile.gui and the legacy docker-compose.mcp.yml are NOT migrated by this repair; use docker-compose.portainer.yml or docker-compose.yml.

## Configuration

- OPENCODE_SERVER_PASSWORD: required Web UI password.
- LOCAL_ENDPOINT: optional override of the built-in OpenAI base URL; include /v1 as required by the upstream.
- CUSTOM_OPENAI_ENDPOINT: additional OpenAI-compatible base URL, including /v1.
- CUSTOM_OPENAI_API_KEY: defaults to OPENAI_API_KEY.
- CUSTOM_OPENAI_MODELS: comma-separated exact model IDs. If omitted, discovery requests <CUSTOM_OPENAI_ENDPOINT>/models at startup (5 second timeout). Discovery failure does not stop the UI; configure IDs explicitly if none are listed.
- OPENCODE_MODEL: optional default, e.g. custom_openai/<exact-model-id>.
- CUSTOM_MCP_ENDPOINT: exact remote transport URL, e.g. https://your-host/mcp. The path is never guessed or appended.
- CUSTOM_MCP_TOKEN: optional bearer credential for that external server. OAuth endpoints need separate configuration; this generated connection uses oauth:false.
- OPENCODE_MCP_TOKEN: bearer credential for the integrated MCP service. If absent, a random token is saved with mode 0600 at /root/.local/share/opencode/mcp-token and reused across restarts.
- MCP_BIND_ADDRESS: defaults to 127.0.0.1 for host ports 9000/9001. Set explicitly to a LAN address or 0.0.0.0 only behind appropriate firewall/TLS controls. Authentication is mandatory on /mcp; /health is unauthenticated.

The old unauthenticated tokens.create route is removed. OPENCODE_MCP_SECRET_KEY and old JWTs are no longer used. Use OPENCODE_MCP_TOKEN instead; there is no token-issuance endpoint. The integrated service exposes only an echo diagnostic tool, not a chat proxy or GitHub integration. External MCP servers provide their own tools.

## Deploy and verify

Rebuild/pull the NEW image and update the compose configuration together. Merely restarting an old image will not install the entrypoint. Do not treat a green image build as deployment proof; check the subsequent Portainer deployment job. Do not remove volumes.

Check the new container logs for startup failures, then authenticate to the UI, open a project and create a session. Select a model from the custom provider and send a test message (this may incur provider charges). In the MCP status view, check integrated and custom connections. Test health on host http://127.0.0.1:9001/health. The supervisor stops the container if either required process exits.

Run regression tests with `python3 -m unittest discover -s tests -v`. Docker image builds, live OpenCode UI behavior, upstream models and deployment must be verified separately.

## Automatic deployment

The deployment workflow now waits for a successful push build, checks out that exact commit, and updates an existing non-Git-managed Compose stack using its immutable sha-<7 chars> image tag. It preserves the current Portainer Env and refuses ambiguous stack names, missing passwords, Git-managed stacks and other stack types. Configure PORTAINER_URL and PORTAINER_TOKEN secrets; optionally PORTAINER_STACK_ID secret (preferred) or PORTAINER_STACK_NAME repository variable (default opencode). Tokens must be Portainer API keys. Git-managed stacks must be updated through their Git deployment path instead. There is no destructive stack deletion or automatic volume cleanup. Deployment success is not an end-to-end chat test.
