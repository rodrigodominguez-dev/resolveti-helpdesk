CREATE TABLE IF NOT EXISTS requesters (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    department TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester_id INTEGER NOT NULL REFERENCES requesters(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN ('Hardware','Software','Rede','Acesso','Outros')),
    priority TEXT NOT NULL CHECK(priority IN ('baixa','media','alta')),
    status TEXT NOT NULL DEFAULT 'aberto' CHECK(status IN ('aberto','em_atendimento','resolvido')),
    opened_at TEXT NOT NULL,
    resolved_at TEXT,
    archived_at TEXT,
    CHECK ((status = 'resolvido') = (resolved_at IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    action TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_ticket ON history(ticket_id, id);
