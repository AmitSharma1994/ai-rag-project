"""Local-only effect sink with a transactional idempotency key."""
import hashlib
from contextlib import closing
import sqlite3
from pathlib import Path

def put_ticket(db_path, request_id, summary):
    if not summary.strip() or len(summary) > 300:
        raise ValueError('Ticket summary must contain 1–300 characters.')
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    ticket_id = 'LAB-' + hashlib.sha256(request_id.encode()).hexdigest()[:16]
    with closing(sqlite3.connect(str(db_path), timeout=10)) as db:
        with db:
            db.execute('CREATE TABLE IF NOT EXISTS tickets (request_id TEXT PRIMARY KEY, ticket_id TEXT NOT NULL, summary TEXT NOT NULL)')
            db.execute('INSERT INTO tickets VALUES (?, ?, ?) ON CONFLICT(request_id) DO NOTHING',
                       (request_id, ticket_id, summary))
            row = db.execute('SELECT ticket_id, summary FROM tickets WHERE request_id=?', (request_id,)).fetchone()
            if row[1] != summary:
                raise ValueError('Idempotency key already belongs to a different ticket payload.')
    return row[0]
