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
