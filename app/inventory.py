"""Persistent, transactional inventory reservations for the live desk (and any multi-buyer deployment).

Lifecycle of a unit:    AVAILABLE --reserve--> RESERVED --commit--> COMMITTED
                                               RESERVED --release/expiry--> RELEASED / EXPIRED (back to AVAILABLE)

Only a COMMITTED reservation consumes stock. A reservation is a ReservationToken: an id, the holder (one negotiation),
the exact lines, and an expiry. Guarantees, and exactly where they hold:

  * No overselling and no double commit, across THREADS and across PROCESSES on ONE machine sharing one database file:
    every state change runs inside one SQLite `BEGIN IMMEDIATE` transaction, which takes the database's write lock
    before reading, so two writers can never both see the same free unit. Stock has a CHECK (on_hand >= 0) as a
    second line of defence.
  * Idempotent commit: committing a token twice (a retried request, a double click) returns ALREADY_COMMITTED and does
    not touch stock again. An optional commit_key (UNIQUE) does the same for callers that only know their own key.
  * Expiry: a reservation stops holding stock at its expiry time, even if nobody calls anything (every availability
    check ignores expired holds); expire_stale() then marks them EXPIRED for the audit trail.
  * Restart: the database survives a restart. recover() releases holds left by a previous server process (its chat
    sessions lived in memory and are gone), so stock is never stranded.
  * Audit: every change is appended to an audit table; audit() re-derives stock from the initial catalogue and the
    committed reservations and reports any mismatch.

NOT claimed: several machines. SQLite's lock is a file lock on one host; a multi-node deployment would back the same
methods with a server database (e.g. PostgreSQL row locks, SELECT ... FOR UPDATE). The interface would not change.

Also implements StockLedger's interface (available / hold / commit / release / snapshot), so the competition Seller can
use it as its `ledger` unchanged. Standard library only."""
import json
import os
import sqlite3
import threading
import time
import uuid

RESERVED, COMMITTED, RELEASED, EXPIRED = "RESERVED", "COMMITTED", "RELEASED", "EXPIRED"
# commit() results
OK, ALREADY_COMMITTED, NOT_FOUND, NOT_RESERVED, INSUFFICIENT = (
    "COMMITTED", "ALREADY_COMMITTED", "NOT_FOUND", "NOT_RESERVED", "INSUFFICIENT_STOCK")


class ReservationToken:
    __slots__ = ("token", "holder", "lines", "state", "created", "expires", "closed")

    def __init__(self, token, holder, lines, state, created, expires, closed=None):
        self.token, self.holder, self.lines, self.state = token, holder, dict(lines), state
        self.created, self.expires, self.closed = created, expires, closed

    def as_dict(self):
        return {"token": self.token, "holder": self.holder, "lines": dict(self.lines), "state": self.state,
                "created": self.created, "expires": self.expires, "closed": self.closed}

    def __repr__(self):
        return f"ReservationToken({self.token[:8]}, {self.state}, {self.lines})"


class InventoryReservationManager:
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS stock (sku TEXT PRIMARY KEY, initial INTEGER NOT NULL, on_hand INTEGER NOT NULL CHECK (on_hand >= 0));
    CREATE TABLE IF NOT EXISTS reservations (token TEXT PRIMARY KEY, holder TEXT NOT NULL, state TEXT NOT NULL,
        created REAL NOT NULL, expires REAL NOT NULL, closed REAL, commit_key TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS reservation_lines (token TEXT NOT NULL, sku TEXT NOT NULL, qty INTEGER NOT NULL CHECK (qty > 0),
        PRIMARY KEY (token, sku));
    CREATE INDEX IF NOT EXISTS res_state ON reservations (state, expires);
    CREATE INDEX IF NOT EXISTS res_holder ON reservations (holder, state);
    CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, token TEXT, event TEXT NOT NULL, detail TEXT);
    """

    def __init__(self, db_path, store, hold_seconds=900, clock=None, initial_stock=None):
        """store: the catalogue {sku: row}; on first use the database is seeded with each row's stock (or with
        initial_stock[sku] when given, e.g. the legacy data/inventory.json of an existing installation)."""
        self.path = str(db_path)
        self.hold_seconds = hold_seconds
        self._clock = clock or time.time
        self._local = threading.local()
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)) or ".", exist_ok=True)
        else:
            self._shared = self._connect()          # one in-memory database, shared by every thread (tests)
            self._mem_lock = threading.RLock()
        conn = self._conn()
        conn.executescript(self.SCHEMA)
        with self._tx() as db:
            if db.execute("SELECT COUNT(*) FROM stock").fetchone()[0] == 0:
                for sku, row in store.items():
                    n = int((initial_stock or {}).get(sku, row["stock"]))
                    db.execute("INSERT INTO stock (sku, initial, on_hand) VALUES (?, ?, ?)",
                               (sku, int(row["stock"]), max(0, n)))
                    if n < int(row["stock"]):      # stock already sold before this database existed: keep the books whole
                        self._log(db, None, "migrated_sale", {"sku": sku, "qty": int(row["stock"]) - max(0, n)})
                self._log(db, None, "seeded", {"skus": len(store)})

    def close(self):
        """Close every connection this manager opened (any thread). The database file stays as it is."""
        for c in getattr(self, "_all", []):
            try:
                c.close()
            except Exception:
                pass
        self._all = []
        self._local = threading.local()

    def __del__(self):
        self.close()

    # ----------------------------------------------------------------- plumbing
    def _connect(self):
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
        self._all = getattr(self, "_all", [])
        self._all.append(c)
        c.execute("PRAGMA busy_timeout = 30000")
        if self.path != ":memory:":
            c.execute("PRAGMA journal_mode = WAL")
            c.execute("PRAGMA synchronous = NORMAL")
        return c

    def _conn(self):
        if self.path == ":memory:":
            return self._shared
        c = getattr(self._local, "c", None)
        if c is None:
            c = self._local.c = self._connect()
        return c

    class _Tx:
        def __init__(self, mgr):
            self.mgr = mgr

        def __enter__(self):
            if self.mgr.path == ":memory:":
                self.mgr._mem_lock.acquire()
            self.db = self.mgr._conn()
            self.db.execute("BEGIN IMMEDIATE")     # take the write lock BEFORE reading: no two writers see the same unit
            return self.db

        def __exit__(self, et, ev, tb):
            try:
                self.db.execute("ROLLBACK" if et else "COMMIT")
            finally:
                if self.mgr.path == ":memory:":
                    self.mgr._mem_lock.release()
            return False

    def _tx(self):
        return self._Tx(self)

    @staticmethod
    def _log(db, token, event, detail=None):
        db.execute("INSERT INTO audit (ts, token, event, detail) VALUES (?, ?, ?, ?)",
                   (time.time(), token, event, json.dumps(detail or {}, sort_keys=True)))

    def _held(self, db, sku, now, exclude_holder=None):
        q = ("SELECT COALESCE(SUM(l.qty), 0) FROM reservation_lines l JOIN reservations r ON r.token = l.token "
             "WHERE l.sku = ? AND r.state = ? AND r.expires > ?")
        args = [sku, RESERVED, now]
        if exclude_holder is not None:
            q += " AND r.holder != ?"
            args.append(exclude_holder)
        return db.execute(q, args).fetchone()[0]

    def _on_hand(self, db, sku):
        row = db.execute("SELECT on_hand FROM stock WHERE sku = ?", (sku,)).fetchone()
        return row[0] if row else 0

    def _free(self, db, sku, now, holder=None):
        return self._on_hand(db, sku) - self._held(db, sku, now, holder)

    def _load(self, db, token):
        r = db.execute("SELECT token, holder, state, created, expires, closed FROM reservations WHERE token = ?",
                       (token,)).fetchone()
        if not r:
            return None
        lines = {s: q for s, q in db.execute("SELECT sku, qty FROM reservation_lines WHERE token = ?", (token,))}
        return ReservationToken(r[0], r[1], lines, r[2], r[3], r[4], r[5])

    def _active_token(self, db, holder, now):
        r = db.execute("SELECT token FROM reservations WHERE holder = ? AND state = ? AND expires > ? "
                       "ORDER BY created DESC LIMIT 1", (holder, RESERVED, now)).fetchone()
        return r[0] if r else None

    # ----------------------------------------------------------------- token API
    def reserve(self, holder, lines, hold_seconds=None):
        """All-or-nothing: reserve every line or nothing. Replaces this holder's previous reservation (a negotiation
        holds exactly one basket: its current offer). Returns a ReservationToken, or None if any line is not free."""
        lines = {s: int(q) for s, q in lines.items() if int(q) > 0}
        if not lines:
            return None
        now = self._clock()
        with self._tx() as db:
            for sku, qty in lines.items():
                if qty > self._free(db, sku, now, holder):
                    self._log(db, None, "reserve_refused", {"holder": holder, "sku": sku, "qty": qty})
                    return None
            self._release_holder(db, holder, now, "replaced")
            tok = uuid.uuid4().hex
            exp = now + (self.hold_seconds if hold_seconds is None else hold_seconds)
            db.execute("INSERT INTO reservations (token, holder, state, created, expires) VALUES (?, ?, ?, ?, ?)",
                       (tok, holder, RESERVED, now, exp))
            db.executemany("INSERT INTO reservation_lines (token, sku, qty) VALUES (?, ?, ?)",
                           [(tok, s, q) for s, q in lines.items()])
            self._log(db, tok, "reserved", {"holder": holder, "lines": lines, "expires": exp})
            return ReservationToken(tok, holder, lines, RESERVED, now, exp)

    def commit(self, token, commit_key=None):
        """Turn a reservation into a sale, atomically. Idempotent: a second commit of the same token (or the same
        commit_key) returns ALREADY_COMMITTED and changes nothing. Returns (result, ReservationToken or None)."""
        now = self._clock()
        with self._tx() as db:
            if commit_key is not None:
                r = db.execute("SELECT token FROM reservations WHERE commit_key = ?", (commit_key,)).fetchone()
                if r:
                    self._log(db, r[0], "duplicate_commit", {"commit_key": commit_key})
                    return ALREADY_COMMITTED, self._load(db, r[0])
            t = self._load(db, token)
            if t is None:
                return NOT_FOUND, None
            if t.state == COMMITTED:
                self._log(db, token, "duplicate_commit", {})
                return ALREADY_COMMITTED, t
            if t.state != RESERVED or t.expires <= now:
                if t.state == RESERVED:
                    db.execute("UPDATE reservations SET state = ?, closed = ? WHERE token = ?", (EXPIRED, now, token))
                    self._log(db, token, "expired", {"at_commit": True})
                    t.state = EXPIRED
                return NOT_RESERVED, t
            for sku, qty in t.lines.items():    # its own hold is counted in on_hand; others' holds are not ours to take
                if qty > self._free(db, sku, now, t.holder):
                    self._log(db, token, "commit_refused", {"sku": sku})
                    return INSUFFICIENT, t
            for sku, qty in t.lines.items():
                db.execute("UPDATE stock SET on_hand = on_hand - ? WHERE sku = ?", (qty, sku))
            db.execute("UPDATE reservations SET state = ?, closed = ?, commit_key = ? WHERE token = ?",
                       (COMMITTED, now, commit_key, token))
            self._log(db, token, "committed", {"lines": t.lines, "commit_key": commit_key})
            t.state, t.closed = COMMITTED, now
            return OK, t

    def release(self, token):
        """Give a reservation back (walk-away, abandoned chat). Releasing twice, or a committed token, does nothing."""
        now = self._clock()
        with self._tx() as db:
            t = self._load(db, token)
            if t is None or t.state != RESERVED:
                return False
            db.execute("UPDATE reservations SET state = ?, closed = ? WHERE token = ?", (RELEASED, now, token))
            self._log(db, token, "released", {})
            return True

    def _release_holder(self, db, holder, now, why):
        toks = [r[0] for r in db.execute("SELECT token FROM reservations WHERE holder = ? AND state = ?", (holder, RESERVED))]
        for tok in toks:
            db.execute("UPDATE reservations SET state = ?, closed = ? WHERE token = ?", (RELEASED, now, tok))
            self._log(db, tok, "released", {"why": why})
        return len(toks)

    def get(self, token):
        with self._tx() as db:
            return self._load(db, token)

    def token_for(self, holder):
        """The holder's live reservation token id, or None (used as the inventory reference in signed offers)."""
        with self._tx() as db:
            return self._active_token(db, holder, self._clock())

    def expire_stale(self):
        """Mark every reservation past its expiry as EXPIRED (they already stopped holding stock). Returns how many."""
        now = self._clock()
        with self._tx() as db:
            toks = [r[0] for r in db.execute("SELECT token FROM reservations WHERE state = ? AND expires <= ?", (RESERVED, now))]
            for tok in toks:
                db.execute("UPDATE reservations SET state = ?, closed = ? WHERE token = ?", (EXPIRED, now, tok))
                self._log(db, tok, "expired", {})
            return len(toks)

    def recover(self):
        """At server start: holds from a previous process belong to chats that no longer exist. Release them and mark
        expired ones. Committed sales are untouched. Returns (released, expired)."""
        expired = self.expire_stale()
        now = self._clock()
        with self._tx() as db:
            toks = [r[0] for r in db.execute("SELECT token FROM reservations WHERE state = ?", (RESERVED,))]
            for tok in toks:
                db.execute("UPDATE reservations SET state = ?, closed = ? WHERE token = ?", (RELEASED, now, tok))
                self._log(db, tok, "released", {"why": "server restart"})
            return len(toks), expired

    def reset(self):
        """Owner reset: stock back to the catalogue, every reservation and audit line removed."""
        with self._tx() as db:
            db.execute("DELETE FROM reservation_lines")
            db.execute("DELETE FROM reservations")
            db.execute("DELETE FROM audit")
            db.execute("UPDATE stock SET on_hand = initial")
            self._log(db, None, "reset", {})

    # ----------------------------------------------------------------- reporting
    def on_hand(self):
        with self._tx() as db:
            return {s: n for s, n in db.execute("SELECT sku, on_hand FROM stock")}

    def audit(self):
        """Re-derive every SKU's stock from the catalogue and the committed reservations, and compare. Also reports
        live holds and checks no SKU is over-committed. ok=False means the books do not balance."""
        now = self._clock()
        with self._tx() as db:
            rows = db.execute("SELECT sku, initial, on_hand FROM stock").fetchall()
            sold = {s: q for s, q in db.execute(
                "SELECT l.sku, SUM(l.qty) FROM reservation_lines l JOIN reservations r ON r.token = l.token "
                "WHERE r.state = ? GROUP BY l.sku", (COMMITTED,))}
            migrated = {}
            for (d,) in db.execute("SELECT detail FROM audit WHERE event = 'migrated_sale'"):
                x = json.loads(d)
                migrated[x["sku"]] = migrated.get(x["sku"], 0) + x["qty"]
            bad, held = [], {}
            for sku, initial, on_hand in rows:
                h = self._held(db, sku, now)
                if h:
                    held[sku] = h
                expect = initial - sold.get(sku, 0) - migrated.get(sku, 0)
                if on_hand != expect or on_hand < 0 or h > on_hand:
                    bad.append({"sku": sku, "initial": initial, "sold": sold.get(sku, 0), "on_hand": on_hand,
                                "expected": expect, "held": h})
            states = {s: n for s, n in db.execute("SELECT state, COUNT(*) FROM reservations GROUP BY state")}
            return {"ok": not bad, "mismatches": bad, "units_sold": sum(sold.values()), "live_holds": held,
                    "reservations": states}

    # ----------------------------------------------------------------- StockLedger-compatible interface
    def available(self, sku, holder=None):
        now = self._clock()
        with self._tx() as db:
            return max(0, self._free(db, sku, now, holder))

    def hold(self, holder, lines):
        """StockLedger.hold: replace this holder's hold with {sku: qty} clipped to what is free; returns what was held."""
        now = self._clock()
        with self._tx() as db:
            got = {}
            for sku, qty in lines.items():
                n = min(int(qty), self._free(db, sku, now, holder))
                if n > 0:
                    got[sku] = n
            self._release_holder(db, holder, now, "replaced")
            if got:
                tok = uuid.uuid4().hex
                db.execute("INSERT INTO reservations (token, holder, state, created, expires) VALUES (?, ?, ?, ?, ?)",
                           (tok, holder, RESERVED, now, now + self.hold_seconds))
                db.executemany("INSERT INTO reservation_lines (token, sku, qty) VALUES (?, ?, ?)",
                               [(tok, s, q) for s, q in got.items()])
                self._log(db, tok, "reserved", {"holder": holder, "lines": got})
            return got

    def commit_lines(self, holder, lines, commit_key=None):
        """StockLedger.commit with a result code: sell {sku: qty} for this holder, all-or-nothing, using its live
        reservation when it covers the lines, otherwise free stock. Idempotent on commit_key."""
        now = self._clock()
        lines = {s: int(q) for s, q in lines.items()}
        with self._tx() as db:
            if commit_key is not None:
                r = db.execute("SELECT token FROM reservations WHERE commit_key = ?", (commit_key,)).fetchone()
                if r:
                    self._log(db, r[0], "duplicate_commit", {"commit_key": commit_key})
                    return ALREADY_COMMITTED, r[0]
            for sku, qty in lines.items():
                if qty < 1 or qty > self._free(db, sku, now, holder):
                    self._log(db, None, "commit_refused", {"holder": holder, "sku": sku})
                    return INSUFFICIENT, None
            self._release_holder(db, holder, now, "committed")
            tok = uuid.uuid4().hex
            for sku, qty in lines.items():
                db.execute("UPDATE stock SET on_hand = on_hand - ? WHERE sku = ?", (qty, sku))
            db.execute("INSERT INTO reservations (token, holder, state, created, expires, closed, commit_key) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?)", (tok, holder, COMMITTED, now, now, now, commit_key))
            db.executemany("INSERT INTO reservation_lines (token, sku, qty) VALUES (?, ?, ?)",
                           [(tok, s, q) for s, q in lines.items()])
            self._log(db, tok, "committed", {"holder": holder, "lines": lines, "commit_key": commit_key})
            return OK, tok

    def commit_holder(self, holder, lines):
        return self.commit_lines(holder, lines)[0] == OK

    def release_holder(self, holder):
        now = self._clock()
        with self._tx() as db:
            return self._release_holder(db, holder, now, "released")

    def snapshot(self, skus):
        with self._tx() as db:
            return {s: self._on_hand(db, s) for s in skus}


class LedgerAdapter:
    """Presents an InventoryReservationManager with EXACTLY StockLedger's method names and semantics, for
    my_seller.Seller(ledger=...): hold/commit/release take a holder; commit returns a bool."""

    def __init__(self, mgr):
        self.mgr = mgr
        self.hold_seconds = mgr.hold_seconds
        self._committed = {}            # holder -> token of its committed sale (for the deal's signed reference)

    def available(self, sku, holder=None):
        return self.mgr.available(sku, holder)

    def hold(self, holder, lines):
        return self.mgr.hold(holder, lines)

    def commit(self, holder, lines):
        res, tok = self.mgr.commit_lines(holder, lines, commit_key=f"seller-deal:{holder}")
        if res in (OK, ALREADY_COMMITTED) and tok:
            self._committed[holder] = tok
        return res == OK

    def release(self, holder):
        self.mgr.release_holder(holder)

    def snapshot(self, skus):
        return self.mgr.snapshot(skus)

    def reservation_ref(self, holder):
        """The holder's live reservation token, or (after a sale) the token of its committed sale."""
        return self.mgr.token_for(holder) or self._committed.get(holder)

    def lookup(self, ref):
        """For IndependentOfferVerifier(reservation_lookup=...): what the ledger says about a reference."""
        t = self.mgr.get(ref)
        return None if t is None else {"state": t.state, "lines": dict(t.lines)}
