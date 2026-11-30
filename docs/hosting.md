# Hosting the seller desk

The desk (`app/server.py`) uses only the Python standard library, so it runs on any machine or cloud service that has Python 3.9 or newer. Nothing needs installing.

## Settings (environment variables)

| variable | default | what it does |
|---|---|---|
| `PORT` | `9090` | Port to listen on. Cloud hosts set this for you. |
| `HOST` | `127.0.0.1` | Address to listen on. `127.0.0.1` means this computer only. On a cloud host, set `0.0.0.0`. |
| `DESK_OWNER_KEY` | not set | Owner password. When it is set, visitors see only the buyer view. Costs, margins, minimum prices and stock counts are removed from every response, and resetting the store needs the password. **Always set this on a public address.** |
| `STORE_SIGNING_KEY` | public demo key | 64 hex characters: the store's private Ed25519 signing key. Without it, offers are signed with the demo key, which is published, so anyone could forge them. |
| `DESK_ALLOW_ORIGIN` | not set | Your shop's web address, if a page on another site calls the desk from the browser. A wildcard (`*`) is ignored. |
| `DESK_TRUST_PROXY` | not set | Set to `1` only when the desk sits behind your own reverse proxy, so rate limits use the real visitor address from `X-Forwarded-For`. Leave unset otherwise, or visitors could fake their address. |

## Built-in protections
- If the desk listens on a public address and no `DESK_OWNER_KEY` is set, it generates a one-off owner password at start-up and prints it, instead of serving costs and reset to everyone.
- Per-address limits: 40 chat messages, 10 payment calls, 12 simulation runs and 30 fairness-audit or guided-demo loads a minute (at most 2 heavy computations run at once server-wide); 10 wrong owner passwords lock that address out of owner access for 15 minutes.
- Requests over 64 KB, non-JSON POSTs and slow connections (15 s) are refused. At most 64 connections are open at once and at most 12 per address (`DESK_MAX_CONN`, `DESK_MAX_CONN_IP`), so one client's half-open sockets cannot starve other visitors; behind your own proxy (`DESK_TRUST_PROXY=1`) the per-address cap is off and your proxy should enforce it.
- A public address needs an owner password of at least 12 characters, and every wrong owner password costs 0.3 s on top of the lockout. Security headers (CSP, no framing, no sniffing) on every response.
- Conversations and live transactions (which contain session ids) are owner-only. Session ids are 128-bit random.
- Errors are logged to `data/errors.log` (rotated at 2 MB); visitors never see internal error text.
- Signing and checking use the `cryptography` library's Ed25519 when it is installed, with the pure-Python code as the fallback; the checker requires both to agree.

Make a signing key once, and keep it secret:
```
python -c "import secrets; print(secrets.token_hex(32))"
```
Buyers get the matching public key from `GET /api/public-key` and check offers with `verifier/verify_offer.py --pubkey <hex>`.

Never put either key in a file in the project, in Git or in the Drive folder. Enter them in the host's settings page, where they are stored as secrets.

## Option 1: on your own laptop, for the judges or a demo (no account needed)
```
cd "D:\IIT Bombay TechFest\...\quidcraft"
python app\server.py
```
Open `http://127.0.0.1:9090`. To let a phone on the same Wi-Fi open it:
```
set HOST=0.0.0.0
set DESK_OWNER_KEY=choose-a-password
python app\server.py
```
Then open `http://<your laptop's IP address>:9090` on the phone. `ipconfig` shows the IP address. Windows may ask whether to allow Python through the firewall; allow it on private networks only.

## Option 2: Render (free web service)
1. Put the project in a GitHub repository. The submission folder has no keys; check with `git status` before pushing.
2. On render.com: **New** > **Blueprint**, then pick the repository. `render.yaml` in the project sets the start command and `HOST=0.0.0.0`.
3. When Render asks, enter `DESK_OWNER_KEY` and `STORE_SIGNING_KEY`.
4. Open the `https://....onrender.com` address it gives you. `GET /api/health` should return `"ok": true` and `"owner_locked": true`.

Free instances sleep after a period with no visits, so the first page load can take about a minute. Wake it up before a judge opens the link. Live chats and the stock database (`data/inventory.db`) are lost when a free instance restarts on fresh disk; that is fine for a demo. On a host with a persistent disk, sales and stock survive restarts and abandoned holds are released at start-up. A real store would keep its catalogue in its own database.

## Option 3: any other host (Railway, Fly.io, a VPS)
Start command: `python app/server.py`, with `HOST=0.0.0.0` and the two keys set as secrets. Put it behind the host's HTTPS. On a VPS, use nginx or Caddy in front for HTTPS.

## What is safe to make public
- Visitors (no owner password): Negotiate in the buyer view, the Guided demo, AI vs AI, Benchmark, AI buyers, Fairness and the Agent card. Signed offers and the tamper test work for everyone.
- Owner only: Overview, Financials, Inventory, Analytics and Transactions, the owner view of a chat, and store reset.
- Tested in `tests/test_hosting.py`: without the password, no response contains `cost`, `floor`, `profit`, `margin` or `min_total`, and reset is refused.

## Limits of this demo server
It is a single process that keeps sessions in memory (at most 2,000, idle ones dropped after 6 hours). That is enough for a demo or a small pilot. A large store would run the seller (`my_seller.py`, under 1 ms per turn) inside its own backend; see `docs/cost_and_feasibility.md` and `docs/pilot.md`.

## Voice chat
The Negotiate page has a microphone button and two switches: **Read replies aloud** and **Hands-free** (talk, hear the
reply, and the mic opens again by itself). It uses the browser's built-in speech recognition and speech synthesis: no
API key, nothing to install, and nothing changes on the server, so the seller's prices, checks and speed are exactly
the same as typed chat. Spoken words become an ordinary text message, so every guard still applies.

- Works in Chrome and Edge (desktop and Android) and Safari. Firefox has no speech recognition, so it only reads replies aloud.
- The microphone needs a secure page: `http://127.0.0.1` or `localhost` on your laptop, or `https://` when hosted. On a
  phone over plain `http://<laptop IP>` the browser will refuse the mic.
- In Chrome and Edge, the browser sends the recorded speech to its own speech service to turn it into text. Nothing is
  stored by this app.
