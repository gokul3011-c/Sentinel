CREATE TABLE IF NOT EXISTS users (
 username TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('analyst','admin','customer','manager')),
 account TEXT, password TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, demo INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
 digest TEXT PRIMARY KEY, username TEXT REFERENCES users(username), expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, account TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0),
 recipient TEXT NOT NULL, score REAL NOT NULL CHECK(score BETWEEN 0 AND 100), band TEXT NOT NULL,
 reason TEXT NOT NULL, payload TEXT NOT NULL, evidence TEXT NOT NULL, actor TEXT NOT NULL, request_key TEXT,
 UNIQUE(actor,request_key)
);
CREATE INDEX IF NOT EXISTS by_account ON events(account,ts);
CREATE INDEX IF NOT EXISTS by_time ON events(ts);
CREATE TABLE IF NOT EXISTS cases (
 event_id INTEGER PRIMARY KEY REFERENCES events(id), status TEXT NOT NULL CHECK(status IN ('Open','Review','Cleared','Fraud')),
 source TEXT NOT NULL, owner TEXT REFERENCES users(username)
);
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
 event_id INTEGER REFERENCES events(id), note TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_event ON audit(event_id,id);

CREATE TABLE IF NOT EXISTS imports (
 fingerprint TEXT PRIMARY KEY, actor TEXT NOT NULL REFERENCES users(username),
 ts INTEGER NOT NULL, ids TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
 id INTEGER PRIMARY KEY,
 event_id INTEGER NOT NULL REFERENCES cases(event_id),
 kind TEXT NOT NULL CHECK(kind IN ('Escalation','Appeal')),
 requester TEXT NOT NULL REFERENCES users(username),
 created INTEGER NOT NULL, message TEXT NOT NULL,
 outcome TEXT CHECK(outcome IN ('Cleared','Fraud')),
 reviewer TEXT REFERENCES users(username), decided INTEGER, reason TEXT,
 UNIQUE(event_id,kind),
 CHECK((outcome IS NULL AND reviewer IS NULL AND decided IS NULL AND reason IS NULL)
    OR (outcome IS NOT NULL AND reviewer IS NOT NULL AND decided IS NOT NULL AND reason IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_ticket ON tickets(event_id) WHERE outcome IS NULL;

CREATE TABLE IF NOT EXISTS notices (
 id INTEGER PRIMARY KEY,
 event_id INTEGER NOT NULL REFERENCES cases(event_id),
 kind TEXT NOT NULL CHECK(kind IN ('Fraud','Approved','Upheld')),
 created INTEGER NOT NULL, read_at INTEGER,
 UNIQUE(event_id,kind)
);

-- Separate registrations from bearer sessions. Old sessions remain valid until expiry.
CREATE TABLE IF NOT EXISTS devices (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username),
 fingerprint TEXT NOT NULL, browser TEXT NOT NULL, os TEXT NOT NULL,
 registered INTEGER NOT NULL, seen INTEGER NOT NULL, trust TEXT NOT NULL DEFAULT 'Unverified',
 UNIQUE(username,fingerprint)
);
CREATE TABLE IF NOT EXISTS logins (
 id INTEGER PRIMARY KEY, device INTEGER NOT NULL REFERENCES devices(id),
 session TEXT UNIQUE REFERENCES sessions(digest) ON DELETE SET NULL, created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS device_logins ON logins(device,created);
CREATE TABLE IF NOT EXISTS preferences (
 username TEXT PRIMARY KEY REFERENCES users(username), preferred TEXT NOT NULL, compact INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS concerns (
 ref TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username),
 category TEXT NOT NULL, event INTEGER REFERENCES events(id), device INTEGER REFERENCES devices(id),
 submitted INTEGER NOT NULL, updated INTEGER NOT NULL, state TEXT NOT NULL,
 outcome TEXT, detail TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0,
 UNIQUE(event,category), UNIQUE(device,category)
);
CREATE INDEX IF NOT EXISTS by_customer ON concerns(username,updated);
CREATE TABLE IF NOT EXISTS updates (
 id INTEGER PRIMARY KEY, ref TEXT NOT NULL REFERENCES concerns(ref),
 state TEXT NOT NULL, ts INTEGER NOT NULL, actor TEXT NOT NULL,
 message TEXT NOT NULL, evidence TEXT
);
CREATE INDEX IF NOT EXISTS by_concern ON updates(ref,id);
CREATE TABLE IF NOT EXISTS alerts (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username), ts INTEGER NOT NULL,
 message TEXT NOT NULL, ref TEXT REFERENCES concerns(ref), opened INTEGER
);
CREATE INDEX IF NOT EXISTS by_inbox ON alerts(username,id);
CREATE TABLE IF NOT EXISTS investigations (
 id INTEGER PRIMARY KEY, event INTEGER REFERENCES cases(event_id), audit_id INTEGER REFERENCES audit(id),
 created INTEGER NOT NULL, report TEXT NOT NULL, UNIQUE(event,audit_id)
);
CREATE TABLE IF NOT EXISTS evaluations (
 version TEXT PRIMARY KEY, created INTEGER NOT NULL, result TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS resolved_by_owner ON cases(status,event_id);

-- Immutable payment evidence stays in events. These are ticket replay attempts.
CREATE TABLE IF NOT EXISTS review_runs (
 id INTEGER PRIMARY KEY, event INTEGER NOT NULL REFERENCES cases(event_id),
 ref TEXT NOT NULL REFERENCES concerns(ref), started REAL NOT NULL, updated REAL NOT NULL,
 stage INTEGER NOT NULL DEFAULT 0 CHECK(stage BETWEEN 0 AND 5),
 state TEXT NOT NULL CHECK(state IN ('Running','Done','Failed')),
 timings TEXT NOT NULL DEFAULT '[]', result TEXT
);
CREATE INDEX IF NOT EXISTS runs_by_event ON review_runs(event,id);

-- One outgoing event, one recipient projection and a shared review decision.
CREATE TABLE IF NOT EXISTS transfers (
 event_id INTEGER PRIMARY KEY REFERENCES events(id),
 payee TEXT NOT NULL REFERENCES users(username)
);
CREATE INDEX IF NOT EXISTS incoming_payments ON transfers(payee,event_id);
