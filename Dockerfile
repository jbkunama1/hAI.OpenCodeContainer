FROM node:22-bookworm-slim
ARG OPENCODE_VERSION=2.6.7
RUN apt-get update && apt-get install -y --no-install-recommends python3 git curl bash ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN npm install -g @opencode/cli@${OPENCODE_VERSION} \
    && opencode --version \
    && opencode serve --help | grep -q -- --hostname
RUN printf '#!/bin/sh\nexit 0\n' > /usr/local/bin/xdg-open && chmod +x /usr/local/bin/xdg-open
COPY mcp_server.py entrypoint.py /app/
RUN python3 -m py_compile /app/mcp_server.py /app/entrypoint.py \
    && mkdir -p /root/.local/share/opencode /workspace
WORKDIR /workspace
EXPOSE 8076 9000 9001
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -fsS http://127.0.0.1:9001/health >/dev/null && curl -sS -o /dev/null http://127.0.0.1:8076/ || exit 1
ENTRYPOINT ["python3", "/app/entrypoint.py"]
CMD ["opencode", "serve", "--port", "8076", "--hostname", "0.0.0.0"]
