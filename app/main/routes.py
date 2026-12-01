"""Endpoints REST de oportunidades, persistidos no PostgreSQL."""

from flask import Blueprint, jsonify, request

from app.db import get_db

main_bp = Blueprint("main", __name__)

CAMPOS = ("titulo", "categoria", "bairro")
TAMANHOS = {"titulo": 200, "categoria": 100, "bairro": 100}
STATUS_VALIDOS = ("Ativo", "Cancelado", "Concluido")
COLUNAS = "id, titulo, categoria, bairro, gratuito, status"


def validar_dados(dados, parcial=False):
    """Valida o JSON recebido e devolve uma mensagem de erro, ou None."""
    if not isinstance(dados, dict):
        return "Envie um objeto JSON válido."

    if not parcial and not dados:
        return "O corpo da requisição está vazio."

    erros = []
    for campo in CAMPOS:
        if campo in dados:
            if not isinstance(dados[campo], str) or not dados[campo].strip():
                erros.append(f"Campo '{campo}' deve ser um texto não vazio.")
            elif len(dados[campo]) > TAMANHOS[campo]:
                erros.append(
                    f"Campo '{campo}' deve ter no máximo {TAMANHOS[campo]} caracteres."
                )
        elif not parcial:
            erros.append(f"Campo '{campo}' é obrigatório.")

    if "gratuito" in dados and not isinstance(dados["gratuito"], bool):
        erros.append("Campo 'gratuito' deve ser booleano (true ou false).")

    if "status" in dados and dados["status"] not in STATUS_VALIDOS:
        erros.append(
            "Campo 'status' deve ser: Ativo, Cancelado ou Concluido."
        )

    return "; ".join(erros) or None


def dados_json():
    """Lê o JSON silenciosamente para responder com erro 400, não 415."""
    return request.get_json(silent=True)


def categoria_id(db, nome):
    """Busca a categoria pelo nome; cria quando ainda não existir."""
    db.execute(
        "INSERT INTO categorias (nome) VALUES (%s) "
        "ON CONFLICT (nome) DO NOTHING",
        (nome,),
    )
    return db.execute(
        "SELECT id FROM categorias WHERE nome = %s", (nome,)
    ).fetchone()["id"]


@main_bp.route("/oportunidades", methods=["GET"])
def listar_oportunidades():
    db = get_db()
    rows = db.execute(
        f"SELECT {COLUNAS} FROM vw_oportunidades_detalhes ORDER BY id"
    ).fetchall()
    return jsonify(rows), 200


@main_bp.route("/oportunidades/<int:id>", methods=["GET"])
def buscar_oportunidade(id):
    db = get_db()
    row = db.execute(
        f"SELECT {COLUNAS} FROM vw_oportunidades_detalhes WHERE id = %s",
        (id,),
    ).fetchone()
    if row is None:
        return jsonify({"erro": "Oportunidade não encontrada"}), 404
    return jsonify(row), 200


@main_bp.route("/oportunidades", methods=["POST"])
def criar_oportunidade():
    dados = dados_json()
    erro = validar_dados(dados)
    if erro:
        return jsonify({"erro": erro}), 400

    db = get_db()
    novo_id = db.execute(
        "INSERT INTO oportunidades (titulo, categoria_id, bairro, gratuito, status) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (
            dados["titulo"].strip(),
            categoria_id(db, dados["categoria"].strip()),
            dados["bairro"].strip(),
            dados.get("gratuito", True),
            dados.get("status", "Ativo"),
        ),
    ).fetchone()["id"]
    row = db.execute(
        f"SELECT {COLUNAS} FROM vw_oportunidades_detalhes WHERE id = %s",
        (novo_id,),
    ).fetchone()
    return jsonify({
        "mensagem": "Oportunidade cadastrada com sucesso!",
        "oportunidade": row,
    }), 201


@main_bp.route("/oportunidades/<int:id>", methods=["PUT"])
def atualizar_oportunidade(id):
    db = get_db()
    atual = db.execute(
        "SELECT id, titulo, categoria_id, categoria, bairro, gratuito, status "
        "FROM vw_oportunidades_detalhes WHERE id = %s",
        (id,),
    ).fetchone()
    if atual is None:
        return jsonify({"erro": "Oportunidade não encontrada"}), 404

    dados = dados_json()
    erro = validar_dados(dados, parcial=True)
    if erro:
        return jsonify({"erro": erro}), 400

    nova_categoria_id = (
        categoria_id(db, dados["categoria"].strip())
        if "categoria" in dados
        else atual["categoria_id"]
    )
    db.execute(
        "UPDATE oportunidades SET titulo = %s, categoria_id = %s, "
        "bairro = %s, gratuito = %s, status = %s WHERE id = %s",
        (
            dados.get("titulo", atual["titulo"]).strip(),
            nova_categoria_id,
            dados.get("bairro", atual["bairro"]).strip(),
            dados.get("gratuito", atual["gratuito"]),
            dados.get("status", atual["status"]),
            id,
        ),
    )
    row = db.execute(
        f"SELECT {COLUNAS} FROM vw_oportunidades_detalhes WHERE id = %s",
        (id,),
    ).fetchone()
    return jsonify({
        "mensagem": "Oportunidade atualizada com sucesso!",
        "oportunidade": row,
    }), 200


@main_bp.route("/oportunidades/<int:id>/gratuito", methods=["PATCH"])
def marcar_gratuito(id):
    """Usa a procedure marcar_gratuito() do banco (requisito 1.d)."""
    dados = dados_json()
    if not isinstance(dados, dict) or not isinstance(dados.get("gratuito"), bool):
        return jsonify({
            "erro": "Campo 'gratuito' deve ser booleano (true ou false)."
        }), 400

    db = get_db()
    atual = db.execute(
        "SELECT id FROM oportunidades WHERE id = %s", (id,)
    ).fetchone()
    if atual is None:
        return jsonify({"erro": "Oportunidade não encontrada"}), 404

    db.execute("CALL marcar_gratuito(%s, %s)", (id, dados["gratuito"]))
    row = db.execute(
        f"SELECT {COLUNAS} FROM vw_oportunidades_detalhes WHERE id = %s",
        (id,),
    ).fetchone()
    return jsonify({
        "mensagem": "Flag 'gratuito' atualizada pela procedure!",
        "oportunidade": row,
    }), 200


@main_bp.route("/oportunidades/<int:id>", methods=["DELETE"])
def deletar_oportunidade(id):
    db = get_db()
    row = db.execute(
        "DELETE FROM oportunidades WHERE id = %s RETURNING id", (id,)
    ).fetchone()
    if row is None:
        return jsonify({"erro": "Oportunidade não encontrada"}), 404
    return jsonify({"mensagem": "Oportunidade removida com sucesso!", "id": id}), 200


@main_bp.route("/oportunidades/relatorio", methods=["GET"])
def relatorio_oportunidades():
    """Relatório: totais e quantidade por categoria (requisito 2.f)."""
    db = get_db()
    resumo = db.execute(
        "SELECT COUNT(*) AS total, "
        "COUNT(*) FILTER (WHERE gratuito) AS total_gratuitas "
        "FROM vw_oportunidades_detalhes"
    ).fetchone()
    por_categoria = db.execute(
        "SELECT categoria, quantidade FROM relatorio_por_categoria()"
    ).fetchall()
    return jsonify({
        "total": resumo["total"],
        "total_gratuitas": resumo["total_gratuitas"],
        "por_categoria": por_categoria,
    }), 200
