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
                cur.execute("""SELECT title, official_url, scope_summary, disclosure_rules, reward_terms, expires_at
                    FROM discovery_reviews WHERE worker_review AND manager_review AND head_review
                    AND expires_at > now() AND reviewed_at > now() - interval '7 days'
                    ORDER BY expires_at LIMIT 100""")
                rows=cur.fetchall()
        return jsonify(quests=[dict(zip(("title","official_url","scope_summary","disclosure_rules","reward_terms","expires_at"),r)) for r in rows], source_sync="not_configured", payments="not_enabled")
    except Exception:
        app.logger.exception("Discovery unavailable")
        return jsonify(error="Discovery unavailable"),503
