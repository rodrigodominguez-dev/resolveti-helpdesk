import re

import pytest

from resolveti import create_app
from resolveti.db import get_db


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": tmp_path / "test.sqlite3"})


@pytest.fixture
def client(app):
    return app.test_client()


def create_ticket(client, **changes):
    person = client.post("/api/solicitantes", json={"name": "Pessoa Demo", "department": "TI"}).get_json()
    data = dict(title="Wi-Fi da sala de testes", description="Desconecta durante a demonstração.",
                requester_id=person["id"], category="Rede", priority="alta")
    return client.post("/api/chamados", json={**data, **changes})


def test_dashboard_empty(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Painel de atendimento" in response.data
    assert "Content-Security-Policy" in response.headers


def test_api_open_list_detail(client):
    response = create_ticket(client)
    assert response.status_code == 201
    ticket = response.get_json()
    assert ticket["protocol"] == "RT-000001"
    assert ticket["status"] == "aberto"
    assert ticket["resolved_at"] is None
    assert ticket["history"][0]["action"] == "Abertura"
    detail = client.get(response.headers["Location"])
    assert detail.get_json() == ticket
    assert client.get("/api/chamados").get_json()[0]["id"] == ticket["id"]


def test_filters_and_literal_wildcard(client):
    create_ticket(client)
    create_ticket(client, title="100% ocupado", category="Software", priority="baixa")
    assert len(client.get("/api/chamados?category=Rede&priority=alta").get_json()) == 1
    assert client.get("/api/chamados?q=RT-000002").get_json()[0]["category"] == "Software"
    assert len(client.get("/api/chamados", query_string={"q": "%"}).get_json()) == 1
    assert client.get("/api/chamados?status=indevido").status_code == 400


def test_resolution_reopen_and_history(client):
    ticket = create_ticket(client).get_json()
    path = f"/api/chamados/{ticket['id']}"
    working = client.put(path, json={"status": "em_atendimento", "note": "Investigando."}).get_json()
    assert working["resolved_at"] is None
    fixed = client.put(path, json={"status": "resolvido", "note": "Rede conferida.", "priority": "media"}).get_json()
    assert fixed["resolved_at"]
    assert fixed["priority"] == "media"
    assert "Rede conferida." in fixed["history"][0]["note"]
    assert len(fixed["history"]) == 3
    still_fixed = client.put(path, json={"status": "resolvido"}).get_json()
    assert still_fixed["resolved_at"] == fixed["resolved_at"]
    assert len(still_fixed["history"]) == 3
    reopened = client.put(path, json={"status": "aberto"}).get_json()
    assert reopened["resolved_at"] is None
    assert len(reopened["history"]) == 4


def test_delete_archive_preserves_history(client, app):
    path = create_ticket(client).headers["Location"]
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get("/api/chamados").get_json() == []
    with app.app_context():
        assert get_db().execute("SELECT archived_at FROM tickets").fetchone()[0]
        assert get_db().execute("SELECT COUNT(*) FROM history").fetchone()[0] == 2


@pytest.mark.parametrize("changes", [
    {"title": ""}, {"category": "não existe"}, {"priority": "urgentíssima"},
    {"description": " "}, {"requester_id": 999}, {"requester_id": True}, {"requester_id": 2**70},
])
def test_reject_invalid_ticket(client, changes):
    response = create_ticket(client, **changes)
    assert response.status_code == 400
    assert response.get_json()["error"]
    assert client.get("/api/chamados").get_json() == []


def test_bad_payload_and_missing_ticket(client):
    assert client.post("/api/chamados", json=[]).status_code == 400
    assert client.post("/api/chamados", data="hi").status_code == 400
    assert client.get("/api/chamados/999").status_code == 404
    assert client.get("/api/chamados/9999999999999999999999").status_code == 404
    assert client.put("/api/chamados/999", json={"status": "aberto"}).status_code == 404


def test_invalid_update_leaves_state_intact(client):
    path = create_ticket(client).headers["Location"]
    assert client.put(path, json={"status": "resolvido", "category": ["Rede"]}).status_code == 400
    assert client.get(path).get_json()["status"] == "aberto"
    assert len(client.get(path).get_json()["history"]) == 1


def test_html_form_flow(client):
    response = client.get("/solicitantes")
    csrf = re.search(rb'name="csrf" value="([^"]+)"', response.data).group(1).decode()
    assert client.post("/solicitantes", data={"name": "Pessoa Demo", "department": "TI"}).status_code == 400
    response = client.post("/solicitantes", data={"csrf": csrf, "name": "Pessoa Demo", "department": "TI"})
    assert response.status_code == 303
    assert b"Pessoa Demo" in client.get("/chamados/novo").data
    response = client.post("/chamados/novo", data={
        "csrf": csrf, "requester_id": 1, "title": "Acesso ao sistema de teste",
        "description": "Validar conta fictícia.", "category": "Acesso", "priority": "baixa",
    })
    assert response.status_code == 303
    assert b"RT-000001" in client.get(response.headers["Location"]).data


def test_seed_is_repeat_safe(app, client):
    runner = app.test_cli_runner()
    assert runner.invoke(args=["seed-demo"]).exit_code == 0
    assert len(client.get("/api/chamados").get_json()) == 7
    assert runner.invoke(args=["seed-demo"]).exit_code == 0
    assert len(client.get("/api/chamados").get_json()) == 7
