import os
from dotenv import load_dotenv
from flask import Flask, jsonify
from psycopg import OperationalError

load_dotenv()


def create_app():
    app = Flask(__name__)

    app.config["DATABASE_URL"] = os.environ.get(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/conectapvh",
    )

    from app.db import close_db, init_db
    from app.main.routes import main_bp

    app.register_blueprint(main_bp)
    app.teardown_appcontext(close_db)

    @app.errorhandler(OperationalError)
    def banco_indisponivel(erro):
        return jsonify({
            "erro": "Não foi possível conectar ao PostgreSQL.",
            "detalhe": str(erro),
        }), 503

    @app.errorhandler(404)
    def rota_nao_encontrada(_erro):
        return jsonify({
            "erro": "Rota não encontrada. Verifique a URL e o método HTTP."
        }), 404

    @app.errorhandler(405)
    def metodo_nao_permitido(_erro):
        return jsonify({
            "erro": "Método HTTP não permitido para esta rota."
        }), 405

    @app.errorhandler(500)
    def erro_interno(_erro):
        return jsonify({
            "erro": "Erro interno no servidor."
        }), 500

    @app.cli.command("init-db")
    def init_db_command():
        """Cria a tabela oportunidades no banco configurado."""
        init_db()
        print("Banco inicializado com sucesso!")

    # Inicializa automaticamente ao subir; se o banco ainda não estiver
    # disponível, a API continua no ar e avisa no console.
    try:
        with app.app_context():
            init_db()
    except OperationalError as erro:
        print(f"[aviso] PostgreSQL indisponível: {erro}")

    return app
