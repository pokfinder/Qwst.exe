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
