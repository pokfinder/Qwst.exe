import os
from flask import Flask, jsonify, send_from_directory
import psycopg
app=Flask(__name__)
def connect():
    return psycopg.connect(os.environ["DATABASE_URL"],connect_timeout=5)
@app.get("/")
def home():
    return send_from_directory(".", "index.html")
@app.get("/healthz")
def health():
    try:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE TABLE IF NOT EXISTS quests (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, title text NOT NULL, source_url text NOT NULL, verified boolean NOT NULL DEFAULT false)")
                cur.execute("SELECT count(*) FROM quests WHERE verified")
                count=cur.fetchone()[0]
        return jsonify(status="ok",database="connected",verified_quests=count)
    except Exception:
        app.logger.exception("Database health check failed")
        return jsonify(status="unavailable"),503

@app.get("/api/discovery")
def discovery():
    try:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("""CREATE TABLE IF NOT EXISTS discovery_reviews (
                    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    title text NOT NULL,
                    official_url text NOT NULL UNIQUE CHECK (official_url LIKE 'https://%'),
                    scope_summary text NOT NULL,
                    disclosure_rules text NOT NULL,
                    reward_terms text NOT NULL,
                    expires_at timestamptz NOT NULL,
                    reviewed_at timestamptz NOT NULL DEFAULT now(),
                    worker_review boolean NOT NULL DEFAULT false,
                    manager_review boolean NOT NULL DEFAULT false,
                    head_review boolean NOT NULL DEFAULT false
                )""")
                cur.execute("ALTER TABLE discovery_reviews ADD COLUMN IF NOT EXISTS availability text NOT NULL DEFAULT 'pending' CHECK (availability IN ('pending','active','claimed','closed'))")
                cur.execute("ALTER TABLE discovery_reviews ADD COLUMN IF NOT EXISTS payout_authorized boolean NOT NULL DEFAULT false")
                cur.execute("""SELECT title, official_url, scope_summary, disclosure_rules, reward_terms, expires_at, reviewed_at, payout_authorized
                    FROM discovery_reviews WHERE worker_review AND manager_review AND head_review AND availability = 'active'
                    AND expires_at > now() AND reviewed_at > now() - interval '7 days'
                    ORDER BY expires_at LIMIT 100""")
                rows=cur.fetchall()
        return jsonify(quests=[dict(zip(("title","official_url","scope_summary","disclosure_rules","reward_terms","expires_at","reviewed_at","payout_authorized"),r)) for r in rows], source_sync="not_configured", payments="not_enabled")
    except Exception:
        app.logger.exception("Discovery unavailable")
        return jsonify(error="Discovery unavailable"),503

# Read-only provider diagnostic; never publishes or returns raw provider data.
import time
import threading
from lean_discovery import probe
_lean_lock = threading.Lock()
_lean_cache = {"until": 0, "result": None, "code": 503}

@app.get("/api/sources/lean/status")
def lean_status():
    if not _lean_lock.acquire(blocking=False):
        return jsonify(source="Lean Client", status="checking"), 202
    try:
        if time.monotonic() >= _lean_cache["until"]:
            try:
                probe()
                result = {"source":"Lean Client","status":"response_received","publication":"manual_review_required"}
                code = 200
            except Exception:
                app.logger.warning("Lean proof directory diagnostic failed")
                result = {"source":"Lean Client","status":"unavailable","publication":"disabled"}
                code = 503
            _lean_cache.update(until=time.monotonic()+300,result=result,code=code)
        return jsonify(_lean_cache["result"]), _lean_cache["code"]
    finally:
        _lean_lock.release()
