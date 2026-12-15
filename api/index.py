import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("DESK_DATA_DIR", "/tmp/desk-data")   # only /tmp is writable on Vercel
os.environ.setdefault("DESK_TRUST_PROXY", "1")             # rate-limit by the real visitor address
sys.path.insert(0, str(ROOT / "app"))
import server

# server.py's __main__ block does not run here, so repeat its public-host safety checks
if len(server.OWNER_KEY) < server.MIN_OWNER_KEY:
    raise RuntimeError("Set DESK_OWNER_KEY (12+ characters) in the Vercel project settings")
server.BIND_LOCAL = False

class handler(server.Handler):
    pass
