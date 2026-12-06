# UwUChat

UwUChat is a local-first AI chat application with a React web client, FastAPI/Celery backend extension, single-tenant Local Node runtime, and an optional native Qt Desktop Companion.

## Repository Layout

- `client/` — React + TypeScript + Vite web application
- `server/` — UwUChat FastAPI routes, WebSocket RPC handlers, models, tasks, and tools
- `local_node/` — Loopback-only Local Node launcher, SQLite database bootstrap, and backup/restore utilities
- `desktop_companion/` — Native PySide6 Desktop Companion application (`uwuchat-desktop-companion`)
- `hosted/` — Optional hosted deployment extension (usage reporting, prepaid code credits, identity verification)
- `deploy/` — Reference Docker Compose and Caddy configuration
- `review/` — Standalone design-review Vite entry point

## Quick Start

### 1. Python Server / Local Node

Install the package in editable mode (requires Python 3.11+ and `airunner-engine` on your Python path):

```bash
pip install -e ".[dev,local-node]"
```

Run the Local Node on loopback (`127.0.0.1:8188` by default):

```bash
python -m projects.uwuchat.local_node --data-dir ~/.local/share/uwuchat/data
```

### 2. Web Client

Build or run the Vite development server from `client/`:

```bash
cd client
npm install
npm run dev
```

If `@airunner/client` or `@airunner/extensions` are checked out outside `node_modules`, set `AIRUNNER_CLIENT_ROOT` and `AIRUNNER_EXTENSIONS_ROOT` before running `npm run dev` or `npm run build`.

### 3. Desktop Companion

Install and launch the native desktop companion from `desktop_companion/`:

```bash
cd desktop_companion
pip install -e .
uwuchat-companion
```

By default the Desktop Companion connects to the Local Node origin and queries `/api/v1/auth/capsize/config` to determine whether Capsize OIDC sign-in is enabled. Pass `--origin`, `--api-origin`, or `--oidc-issuer` to target a custom server. OIDC tokens and remembered credentials are stored in the operating system keyring.

### 4. Running Tests

```bash
pytest server/tests/
```

## Key Management & Security

- Client-side key management follows [`CLIENT_KEYS_CONTRACT.md`](./CLIENT_KEYS_CONTRACT.md): KEK derivation and DEK wrapping/unwrapping occur on the user's device, and the `/api/v1/auth/capsize/client-keys/*` endpoints accept and return only opaque wrapped-DEK blobs, salts, and KDF parameters.
- HeadlessCode project management and host-execution routes require superuser privileges and Local Node posture (unless explicitly opted into hosted mode with `HEADLESSCODE_HOSTED_ENABLED=1` and per-tenant `HEADLESSCODE_ALLOWED_ROOT` isolation).

## Licensing

See [`LICENSING.md`](./LICENSING.md) for license details across components.
