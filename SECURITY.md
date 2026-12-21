# Security & privacy model

garmin-mcp handles credentials for an account that holds health, sleep, heart-rate and GPS data. It's designed so that **your Garmin password is never stored, and no credential ever leaves your machine except to Garmin itself.**

## Threat model

| Asset | Where it lives | Protection |
|---|---|---|
| Garmin password | Nowhere | Typed once, either into the dashboard's sign-in page (sent over loopback to the dashboard on the same machine) or into `garmin-mcp-login`'s hidden prompt. Sent on over HTTPS only to `sso.garmin.com`, then dropped. Never written to disk, env vars, config files or logs. |
| Session tokens (DI OAuth access + refresh) | `~/.garmin_mcp/tokens/garmin_tokens.json` | File mode `0600` inside a `0700` directory. Written atomically through a random temp file opened with `O_EXCL` (and `O_NOFOLLOW` where available), and symlinked paths are refused (enforced by `garminconnect`). Refreshed tokens are re-saved in place. |
| Activity & health data | Garmin's servers; returned to the MCP client on request | Only fetched when a tool is called. Not cached by this server. |

The MCP server process (`garmin-mcp`) **never receives your password**. It can only resume an existing session from the token file. If there isn't a valid session, tools return an error asking you to sign in yourself, through `./run dashboard` or `garmin-mcp-login`.

## Network boundary

The only hosts contacted are Garmin's own:

- `sso.garmin.com`: login (only from `garmin-mcp-login` and the dashboard's sign-in page, never from the MCP server)
- `diauth.garmin.com`: token exchange and refresh
- `connectapi.garmin.com`: data and workout API calls
- `connect.garmin.com`: session establishment

`garminconnect`'s auth client rejects any domain other than `garmin.com` / `garmin.cn`. There's no backend, relay, analytics or telemetry. The MCP SDK includes only the OpenTelemetry *API*, with no SDK or exporter installed, so spans are no-ops.

Dependency audit notes (garminconnect 0.3.16, mcp 2.2.0):
- `curl_cffi` is used for TLS fingerprinting during login. Its optional fingerprint-update endpoint is only called through its manual `curl-cffi pro update` CLI, never automatically. DNS-over-HTTPS is off unless a `doh_url` is passed, and garminconnect never passes one.
- `ua_generator` generates user-agent strings locally and has no network code.

CI enforces part of this: `tests/test_boundary.py` fails if any non-Garmin host appears in `src/`, if the server module handles passwords, or if a token shows up in any tool output. Every push also runs `gitleaks` against the full git history.

## Dashboard

`garmin-dashboard` (started by `./run dashboard`) is a small HTTP server for the local analytics UI.

- **Loopback only.** It binds to `127.0.0.1`, so nothing else on your network can reach it.
- **DNS-rebinding defense.** Requests whose `Host` header isn't `127.0.0.1:<port>` or `localhost:<port>` are refused, so a malicious web page can't read your data through a rebound domain.
- **CSRF defense.** Every state-changing request (sync and sign-in) requires a custom `X-Garmin-Dashboard` header and rejects any foreign `Origin`. Browsers won't send either from another site without a CORS preflight, which the server never approves.
- **No remote resources.** A strict Content-Security-Policy (`default-src 'none'`, scripts only from the server itself) blocks remote scripts, fonts, images and connections. The UI has no CDN dependencies, analytics or fonts, and `tests/test_boundary.py` fails if any remote host appears in its source.
- **Private cache.** Synced data is saved to `~/.garmin_mcp/cache/dashboard.json` (0600, in a 0700 folder) so the page loads instantly. Only the activity fields the charts use are kept; names, device IDs and profile-image URLs are dropped. It holds no tokens, and you can delete it at any time.
- **Sign-in.** When there's no valid session, the page asks for your Garmin email and password. They go in one request body (never a URL) from your browser to the dashboard process over loopback, and from there only to Garmin.
  - The page clears the password field as soon as the request finishes, and the server drops its copy once Garmin answers, even while it waits for a one-time code.
  - Failures log only the type of error, never its message or anything you typed.
  - A sign-in waiting for a code lives in memory only. It expires after 10 minutes, or when you choose "Start over".
  - The hop between browser and dashboard is plain HTTP, which is why the server listens on loopback only. Don't use `--host` to expose it on a network.
  - If you'd rather not type your password into a browser, `garmin-mcp-login` does the same job in the terminal.

## Docker

The image (`Dockerfile`, `compose.yaml`) is built to hold no secrets:

- Tokens and the dashboard cache live in `~/.garmin_mcp` on the host, bind-mounted at `/data`. `.dockerignore` keeps `.env` files, token files and local state out of the build context.
- The container runs as your user (non-root), with a read-only root filesystem, every Linux capability dropped and `no-new-privileges`.
- Compose publishes the dashboard on `127.0.0.1` only. Inside its own network namespace the server listens on `0.0.0.0` so the port mapping can reach it, and the `Host` check still accepts only `127.0.0.1` and `localhost`.
- Base images are pinned by digest and updated by Dependabot.

## Working with AI agents

- **Never paste your Garmin password into a chat.** Only type it into the dashboard's sign-in page at `127.0.0.1`, or the `garmin-mcp-login` prompt in your own terminal. Type it yourself; don't have an agent fill in the form.
- **Deny your agent read access to `~/.garmin_mcp/`.** Coding agents send whatever files they read to their model provider. Most agents support a deny-list in their permission settings. Add the token directory, and any `.env` files, to it.
- **Never register the server with secrets in its environment** (e.g. `-e GARMIN_PASSWORD=...`). Client configs are usually plaintext JSON. The server needs no env vars.
- **Tool output does reach your assistant.** Activity, wellness and workout data you ask for goes into the conversation, and therefore to whichever model provider your client uses. Credentials and tokens never do.

## macOS note

macOS privacy protection (TCC) stops desktop apps from executing files under `~/Documents`, `~/Desktop` and `~/Downloads` unless you grant them folder access. Instead of asking for that broad grant, `./run` installs the server to `~/.local/bin/garmin-mcp` with `uv tool install`. MCP clients launch that copy, so they never need access to your source folder.

## Revoking access

1. `uv run garmin-mcp-login --logout` deletes the local token file. Delete `~/.garmin_mcp/cache/` too if you've used the dashboard.
2. To also invalidate the session on Garmin's side, change your Garmin password, or sign out of all sessions in your Garmin account security settings.

## Reporting a vulnerability

Please report security issues **privately** through [GitHub Security Advisories](https://github.com/agogte/garmin_mcp/security/advisories/new) rather than in a public issue. Never include real credentials or token files in a report.
