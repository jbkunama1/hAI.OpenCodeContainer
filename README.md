# hAI.OpenCodeContainer

Docker-Setup fuer [OpenCode](https://opencode.ai) (Web-UI) mit integriertem MCP-Server, Unterstuetzung fuer eigene OpenAI-kompatible LLMs und Image-Build per GitHub Actions.

## Ablauf

```
git push origin master
        |
GitHub Actions: Build & Push -> ghcr.io/jbkunama1/hai.opencodecontainer
        |
Portainer: Stack manuell updaten ("Re-pull image and redeploy")
        |
OpenCode Web-UI auf Port 8076
```

Ein automatisches Deployment nach Portainer gibt es bewusst nicht. Der Workflow baut nur das Image.

## Quick Start mit Portainer

### 1. Netzwerk anlegen (falls nicht vorhanden)

```bash
docker network create highfishNetwork
```

### 2. Verzeichnisse auf dem Host anlegen

Alle Daten liegen per Bind-Mount auf dem Host und ueberstehen Restarts und Redeploys. Immer **absolute** Pfade verwenden, kein `~`.

```bash
mkdir -p /opencode/{data,config,state,cache,projects}
```

| Host-Pfad (Default) | Container-Pfad | Inhalt |
|---|---|---|
| `/opencode/data` | `/root/.local/share/opencode` | Sessions-DB, `auth.json`, `mcp-token` |
| `/opencode/config` | `/root/.config/opencode` | globale Config, Plugins, Agents |
| `/opencode/state` | `/root/.local/state/opencode` | UI-/Laufzeit-State |
| `/opencode/cache` | `/root/.cache/opencode` | Cache |
| `/opencode/projects` | `/workspace` | Projekte (ein Git-Repo, Unterordner pro Projekt) |

### 3. GHCR-Zugriff

- Option A: Package `hai.opencodecontainer` auf GitHub auf *Public* stellen.
- Option B: In Portainer unter Registries `ghcr.io` mit GitHub-PAT (`read:packages`) eintragen.

### 4. Stack anlegen

Stacks -> Add stack -> Name `opencode` -> Stack file `docker-compose.portainer.yml` (Web-Editor oder Git) -> Environment Variables setzen -> Deploy.

### 5. Update

Nach einem erfolgreichen Build: Stack -> **Update the stack** mit aktiviertem **Re-pull image and redeploy**. Vorher am besten `docker stop opencode` bzw. den Stack stoppen lassen, damit die SQLite-DB sauber geschlossen wird (`stop_grace_period: 30s` ist gesetzt).

## Environment Variables

### Pflicht

| Variable | Beschreibung |
|---|---|
| `OPENCODE_SERVER_PASSWORD` | Login-Passwort der Web-UI |

### Optional

| Variable | Default | Beschreibung |
|---|---|---|
| `OPENCODE_SERVER_USERNAME` | `opencode` | Login-Username |
| `OPENCODE_PORT` | `8076` | Externer Port |
| `TZ` | `Europe/Berlin` | Zeitzone |
| `OPENCODE_DATA_DIR` | `/opencode/data` | Daten (Sessions, Auth, MCP-Token) |
| `OPENCODE_CONFIG_DIR` | `/opencode/config` | Config und Plugins |
| `OPENCODE_STATE_DIR` | `/opencode/state` | State |
| `OPENCODE_CACHE_DIR` | `/opencode/cache` | Cache |
| `OPENCODE_PROJECTS_DIR` | `/opencode/projects` | Projekte |
| `OPENAI_API_KEY` | leer | API-Key (OpenAI oder kompatibel) |
| `LOCAL_ENDPOINT` | leer | Ueberschreibt die OpenAI-Base-URL (inkl. `/v1`) |
| `CUSTOM_OPENAI_ENDPOINT` | leer | Zusaetzlicher OpenAI-kompatibler Endpoint (inkl. `/v1`) |
| `CUSTOM_OPENAI_API_KEY` | `OPENAI_API_KEY` | Key fuer den Custom-Endpoint |
| `CUSTOM_OPENAI_MODELS` | leer | Kommagetrennte Modell-IDs, sonst Discovery per `/models` |
| `OPENCODE_MODEL` | leer | Standardmodell, z. B. `custom_openai/<modell-id>` |
| `CUSTOM_MCP_ENDPOINT` | leer | Externer MCP-Server (exakte URL, z. B. `https://host/mcp`) |
| `CUSTOM_MCP_TOKEN` | leer | Bearer-Token fuer den externen MCP-Server |
| `OPENCODE_MCP_TOKEN` | auto | Bearer-Token fuer den integrierten MCP-Dienst |
| `MCP_BIND_ADDRESS` | `127.0.0.1` | Bind-Adresse der Host-Ports 9000/9001 |

Secrets nie ins Repo committen, Variablen ueber die Portainer-UI setzen.

## Login

Erreichbar unter `http://<server-ip>:8076`. Benutzer ist `opencode` (oder `OPENCODE_SERVER_USERNAME`), Passwort ist `OPENCODE_SERVER_PASSWORD`.

## Weitermachen nach Restart

- Sessions liegen in `/opencode/data/opencode.db` und bleiben erhalten.
- In der Web-UI das Projekt `/workspace` oeffnen und die Session waehlen.
- Per CLI: `docker exec -it opencode opencode -c` (letzte Session).
- Backup: Container stoppen, dann `cp -a /opencode/data /opencode/data.bak-$(date +%F)`.

## Integrierter MCP-Server

Laeuft zusammen mit der Web-UI im selben Container (Supervisor in `entrypoint.py`).

- Port 9000: `/mcp` (Bearer-Auth Pflicht), Port 9001: `/health` (ohne Auth).
- Token: `OPENCODE_MCP_TOKEN`, sonst wird einmalig ein Zufallstoken in `/root/.local/share/opencode/mcp-token` (Modus 0600) angelegt und wiederverwendet.
- Der Dienst stellt nur ein Diagnose-Tool (`echo`) bereit. Weitere Tools kommen von externen MCP-Servern (`CUSTOM_MCP_ENDPOINT`).
- Details siehe `REPAIR.md`.

## Netzwerk

Das Setup nutzt das externe Docker-Netzwerk `highfishNetwork`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Troubleshooting

| Problem | Ursache | Loesung |
|---|---|---|
| `xdg-open` Crash | Container hat keinen Browser | Fake-Script im Image vorhanden |
| `unhealthy` + 401 | Healthcheck trifft Auth | Healthcheck akzeptiert jede HTTP-Antwort |
| Nicht erreichbar | Server bindet auf 127.0.0.1 | `--hostname 0.0.0.0` ist gesetzt |
| GHCR pull denied | Image ist private | Public machen oder Registry-Auth in Portainer |
| Port 8076 belegt | Anderer Dienst nutzt den Port | `OPENCODE_PORT` aendern |
| Sessions weg nach Redeploy | Bind-Mounts fehlen oder `~`-Pfad | Absolute Pfade und alle fuenf Mounts pruefen (`docker inspect opencode --format '{{json .Mounts}}'`) |

---

**Repository:** https://github.com/jbkunama1/hAI.OpenCodeContainer
**Image:** https://github.com/jbkunama1/hAI.OpenCodeContainer/pkgs/container/hai.opencodecontainer
