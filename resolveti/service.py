"""Regras compartilhadas pelas páginas HTML e pelos endpoints JSON."""

from datetime import datetime, timezone
from .db import get_db

CATEGORIES = ("Hardware", "Software", "Rede", "Acesso", "Outros")
PRIORITIES = {"baixa": "Baixa", "media": "Média", "alta": "Alta"}
STATUSES = {"aberto": "Aberto", "em_atendimento": "Em atendimento", "resolvido": "Resolvido"}

JOIN = """SELECT t.*, r.name AS requester, r.department
          FROM tickets t JOIN requesters r ON r.id = t.requester_id"""


class Invalid(ValueError):
    pass


class NotFound(LookupError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def field(data, key, label, minimum, maximum):
    value = data.get(key)
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise Invalid(f"{label}: use de {minimum} a {maximum} caracteres.")
    return value.strip()


def choice(data, key, label, choices):
    value = data.get(key)
    if not isinstance(value, str) or value not in choices:
        raise Invalid(f"{label} inválida(o).")
    return value


def present(row):
    ticket = dict(row)
    ticket["protocol"] = f"RT-{ticket['id']:06d}"
    return ticket


def list_requesters():
    return [dict(row) for row in get_db().execute("SELECT * FROM requesters ORDER BY name, id")]


def create_requester(data):
    name = field(data, "name", "Nome", 2, 80)
    department = field(data, "department", "Departamento", 2, 80)
    db = get_db()
    with db:
        key = db.execute("INSERT INTO requesters(name, department) VALUES (?, ?)", (name, department)).lastrowid
    return dict(id=key, name=name, department=department)


def add_history(db, ticket_id, action, note):
    db.execute("INSERT INTO history(ticket_id,action,note,created_at) VALUES (?,?,?,?)",
               (ticket_id, action, note, now()))


def create_ticket(data):
    title = field(data, "title", "Título", 3, 100)
    description = field(data, "description", "Descrição", 5, 1500)
    category = choice(data, "category", "Categoria", CATEGORIES)
    priority = choice(data, "priority", "Prioridade", PRIORITIES)
    requester_id = data.get("requester_id")
    if type(requester_id) is int:
        key = requester_id
    elif isinstance(requester_id, str) and requester_id.isascii() and requester_id.isdigit() and len(requester_id) <= 18:
        key = int(requester_id)
    else:
        raise Invalid("Selecione um solicitante cadastrado.")
    db = get_db()
    with db:
        if not 0 < key < 2**63 or not db.execute("SELECT 1 FROM requesters WHERE id = ?", (key,)).fetchone():
            raise Invalid("Selecione um solicitante cadastrado.")
        ticket_id = db.execute(
            """INSERT INTO tickets(requester_id,title,description,category,priority,opened_at)
               VALUES (?,?,?,?,?,?)""", (key, title, description, category, priority, now())
        ).lastrowid
        add_history(db, ticket_id, "Abertura", "Chamado registrado.")
    return get_ticket(ticket_id)


def get_ticket(ticket_id):
    if not 0 < ticket_id < 2**63:
        raise NotFound("Chamado não encontrado.")
    db = get_db()
    row = db.execute(JOIN + " WHERE t.id = ? AND t.archived_at IS NULL", (ticket_id,)).fetchone()
    if row is None:
        raise NotFound("Chamado não encontrado.")
    ticket = present(row)
    ticket["history"] = [dict(entry) for entry in db.execute(
        "SELECT action,note,created_at FROM history WHERE ticket_id = ? ORDER BY id DESC", (ticket_id,))]
    return ticket


def list_tickets(filters):
    sql = JOIN + " WHERE t.archived_at IS NULL"
    params = []
    q = filters.get("q", "").strip()
    if len(q) > 100:
        raise Invalid("Busca: use até 100 caracteres.")
    if q:
        fragment = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        sql += """ AND (t.title LIKE ? ESCAPE '\\' OR r.name LIKE ? ESCAPE '\\'
                    OR printf('RT-%06d',t.id) LIKE ? ESCAPE '\\')"""
        params.extend([fragment] * 3)
    # Somente os três nomes de coluna definidos no código chegam ao SQL.
    for column, options in (("category", CATEGORIES), ("priority", PRIORITIES), ("status", STATUSES)):
        value = filters.get(column)
        if value:
            choice(filters, column, column, options)
            sql += f" AND t.{column} = ?"
            params.append(value)
    return [present(row) for row in get_db().execute(sql + " ORDER BY t.id DESC LIMIT 250", params)]


def update_ticket(ticket_id, data):
    status = choice(data, "status", "Status", STATUSES)
    note = data.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > 1000:
        raise Invalid("A nota deve ser texto de até 1.000 caracteres.")
    note = note.strip()
    db = get_db()
    with db:
        db.execute("BEGIN IMMEDIATE")
        ticket = get_ticket(ticket_id)
        priority = choice(data, "priority", "Prioridade", PRIORITIES) if "priority" in data else ticket["priority"]
        category = choice(data, "category", "Categoria", CATEGORIES) if "category" in data else ticket["category"]
        resolved_at = (ticket["resolved_at"] or now()) if status == "resolvido" else None
        changes = []
        for label, old, new in (
            ("Status", STATUSES[ticket["status"]], STATUSES[status]),
            ("Prioridade", PRIORITIES[ticket["priority"]], PRIORITIES[priority]),
            ("Categoria", ticket["category"], category),
        ):
            if old != new:
                changes.append(f"{label}: {old} → {new}.")
        if not changes and not note:
            return ticket
        db.execute("UPDATE tickets SET status=?, priority=?, category=?, resolved_at=? WHERE id=?",
                   (status, priority, category, resolved_at, ticket_id))
        add_history(db, ticket_id, "Atualização", " ".join([*changes, note]).strip())
    return get_ticket(ticket_id)


def archive_ticket(ticket_id):
    db = get_db()
    with db:
        db.execute("BEGIN IMMEDIATE")
        get_ticket(ticket_id)
        db.execute("UPDATE tickets SET archived_at = ? WHERE id = ?", (now(), ticket_id))
        add_history(db, ticket_id, "Arquivamento", "Removido da lista ativa; histórico preservado.")


def metrics():
    rows = get_db().execute("SELECT status, COUNT(*) AS n FROM tickets WHERE archived_at IS NULL GROUP BY status")
    counts = {key: 0 for key in STATUSES}
    counts.update({row["status"]: row["n"] for row in rows})
    return {"total": sum(counts.values()), **counts}
