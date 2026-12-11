import hmac
import os
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import click
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.exceptions import HTTPException

from . import service as svc
from .db import close_db, get_db, init_db


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("RESOLVETI_SECRET") or secrets.token_hex(32),
        DATABASE=Path(app.instance_path) / "resolveti.sqlite3",
        MAX_CONTENT_LENGTH=64 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    @app.template_filter("local_time")
    def local_time(value):
        if not value:
            return "—"
        value = datetime.fromisoformat(value)
        try:
            return value.astimezone(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y às %H:%M")
        except ZoneInfoNotFoundError:
            return value.strftime("%d/%m/%Y às %H:%M UTC")

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    @app.context_processor
    def helpers():
        return dict(categories=svc.CATEGORIES, priorities=svc.PRIORITIES, statuses=svc.STATUSES, csrf_token=csrf_token)

    @app.before_request
    def protect_html_forms():
        if request.method != "POST" or request.path.startswith("/api/"):
            return
        token = session.get("csrf")
        received = request.form.get("csrf", "")
        if not token or not hmac.compare_digest(token.encode(), received.encode()):
            raise svc.Invalid("Formulário expirado ou inválido. Recarregue a página e tente de novo.")

    @app.after_request
    def set_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        return response

    def error(message, code):
        if request.path.startswith("/api/"):
            return jsonify(error=message), code
        return render_template("error.html", error=message), code

    @app.errorhandler(svc.Invalid)
    def invalid(exc):
        return error(str(exc), 400)

    @app.errorhandler(svc.NotFound)
    def missing(exc):
        return error(str(exc), 404)

    @app.errorhandler(sqlite3.Error)
    def database_error(exc):
        app.logger.error("Falha SQLite: %s", type(exc).__name__)
        return error("Não foi possível acessar o banco agora. Tente novamente.", 503)

    @app.errorhandler(HTTPException)
    def http_error(exc):
        labels = {404: "Página não encontrada.", 405: "Método não permitido.", 413: "O conteúdo excede o limite permitido."}
        return error(labels.get(exc.code, "Não foi possível atender a solicitação."), exc.code)

    @app.get("/")
    def dashboard():
        return render_template("dashboard.html", metrics=svc.metrics(), recent=svc.list_tickets({})[:5])

    @app.get("/chamados")
    def tickets():
        return render_template("tickets.html", tickets=svc.list_tickets(request.args), filters=request.args)

    @app.route("/chamados/novo", methods=["GET", "POST"])
    def ticket_new():
        if request.method == "POST":
            try:
                ticket = svc.create_ticket(request.form)
            except svc.Invalid as exc:
                return render_template("new.html", people=svc.list_requesters(), values=request.form, error=str(exc)), 400
            return redirect(url_for("ticket_detail", ticket_id=ticket["id"]), code=303)
        return render_template("new.html", people=svc.list_requesters(), values={})

    @app.route("/chamados/<int:ticket_id>", methods=["GET", "POST"])
    def ticket_detail(ticket_id):
        if request.method == "POST":
            try:
                svc.update_ticket(ticket_id, request.form)
            except svc.Invalid as exc:
                return render_template("detail.html", ticket=svc.get_ticket(ticket_id), error=str(exc)), 400
            return redirect(url_for("ticket_detail", ticket_id=ticket_id), code=303)
        return render_template("detail.html", ticket=svc.get_ticket(ticket_id))

    @app.route("/solicitantes", methods=["GET", "POST"])
    def requesters():
        if request.method == "POST":
            try:
                svc.create_requester(request.form)
            except svc.Invalid as exc:
                return render_template("requesters.html", people=svc.list_requesters(), error=str(exc), values=request.form), 400
            return redirect(url_for("requesters"), code=303)
        return render_template("requesters.html", people=svc.list_requesters(), values={})

    def json_data():
        data = request.get_json(silent=True)
        if not request.is_json or not isinstance(data, dict):
            raise svc.Invalid("Envie um objeto JSON no corpo da requisição.")
        return data

    @app.route("/api/chamados", methods=["GET", "POST"])
    def api_tickets():
        if request.method == "POST":
            ticket = svc.create_ticket(json_data())
            return jsonify(ticket), 201, {"Location": url_for("api_ticket", ticket_id=ticket["id"])}
        return jsonify(svc.list_tickets(request.args))

    @app.route("/api/chamados/<int:ticket_id>", methods=["GET", "PUT", "DELETE"])
    def api_ticket(ticket_id):
        if request.method == "PUT":
            return jsonify(svc.update_ticket(ticket_id, json_data()))
        if request.method == "DELETE":
            svc.archive_ticket(ticket_id)
            return "", 204
        return jsonify(svc.get_ticket(ticket_id))

    @app.route("/api/solicitantes", methods=["GET", "POST"])
    def api_requesters():
        if request.method == "POST":
            return jsonify(svc.create_requester(json_data())), 201
        return jsonify(svc.list_requesters())

    @app.cli.command("seed-demo")
    def seed_demo():
        """Insere uma base inteiramente fictícia apenas em banco vazio."""
        db = get_db()
        if db.execute("SELECT EXISTS(SELECT 1 FROM requesters) OR EXISTS(SELECT 1 FROM tickets)").fetchone()[0]:
            click.echo("O banco já tem dados. Demonstração não adicionada.")
            return
        people = [svc.create_requester({"name": name, "department": department})["id"] for name, department in (
            ("Aline Demo", "Operações"), ("Bruno Demo", "Atendimento"), ("Carla Demo", "Financeiro"),
        )]
        for index, (title, category, priority, status) in enumerate((
            ("Impressora não reconhecida", "Hardware", "media", "resolvido"),
            ("Sistema fecha ao exportar relatório", "Software", "alta", "em_atendimento"),
            ("Acesso ao painel de treinamento", "Acesso", "baixa", "aberto"),
            ("Wi-Fi instável na sala de testes", "Rede", "alta", "em_atendimento"),
            ("Atualização da estação de cadastro", "Software", "media", "resolvido"),
            ("Monitor externo sem sinal", "Hardware", "media", "aberto"),
            ("Permissão de leitura em pasta interna", "Acesso", "baixa", "aberto"),
        )):
            ticket = svc.create_ticket(dict(requester_id=people[index % 3], title=title,
                description="Ocorrência fictícia criada para demonstrar o fluxo de um chamado.",
                category=category, priority=priority))
            if status != "aberto":
                note = "Cenário simulado: funcionamento conferido." if status == "resolvido" else "Cenário simulado: investigação iniciada."
                svc.update_ticket(ticket["id"], {"status": status, "note": note})
        click.echo("Base fictícia carregada.")

    return app
