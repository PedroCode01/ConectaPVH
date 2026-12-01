# Conexão e inicialização do banco PostgreSQL (psycopg 3).

from flask import current_app, g
import psycopg
from psycopg.rows import dict_row


def get_db():
    """Reutiliza a conexão da requisição atual ou abre uma nova."""
    if "db" not in g:
        g.db = psycopg.connect(
            current_app.config["DATABASE_URL"],
            row_factory=dict_row,
            autocommit=True,
            connect_timeout=5,
        )
    return g.db


def close_db(_erro=None):
    """Fecha a conexão ao final de cada requisição."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def criar_constraint_se_ausente(db, nome, sql):
    """Adiciona uma constraint apenas se ela ainda não existir."""
    existe = db.execute(
        "SELECT 1 FROM pg_constraint WHERE conname = %s", (nome,)
    ).fetchone()
    if not existe:
        db.execute(sql)


def init_db():
    """Cria tabelas, FK, CHECKs, VIEW, function e procedures do sistema."""
    db = get_db()

    # 1. Tabela de categorias (referenciada pela chave estrangeira).
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            nome VARCHAR(100) NOT NULL UNIQUE
        )
        """
    )

    # 2. Adapta a tabela existente da entrega anterior, se ainda precisar migrar.
    db.execute(
        "ALTER TABLE oportunidades ADD COLUMN IF NOT EXISTS categoria_id INTEGER"
    )
    coluna_antiga = db.execute(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name = 'oportunidades' AND column_name = 'categoria'"
    ).fetchone()

    if coluna_antiga:
        db.execute(
            """
            INSERT INTO categorias (nome)
            SELECT DISTINCT btrim(o.categoria)
            FROM oportunidades o
            WHERE o.categoria IS NOT NULL
            ON CONFLICT (nome) DO NOTHING
            """
        )
        db.execute(
            """
            UPDATE oportunidades o
            SET categoria_id = c.id
            FROM categorias c
            WHERE c.nome = btrim(o.categoria) AND o.categoria_id IS NULL
            """
        )

    # 3. Garante que nenhuma oportunidade fique sem categoria.
    db.execute(
        "INSERT INTO categorias (nome) VALUES ('Outros') "
        "ON CONFLICT (nome) DO NOTHING"
    )
    db.execute(
        "UPDATE oportunidades SET categoria_id = "
        "(SELECT id FROM categorias WHERE nome = 'Outros') "
        "WHERE categoria_id IS NULL"
    )
    db.execute("ALTER TABLE oportunidades ALTER COLUMN categoria_id SET NOT NULL")

    criar_constraint_se_ausente(
        db,
        "fk_oportunidades_categoria",
        "ALTER TABLE oportunidades ADD CONSTRAINT fk_oportunidades_categoria "
        "FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE RESTRICT",
    )

    # 4. Coluna de status e as três CHECK constraints (requisito 1.c).
    db.execute(
        "ALTER TABLE oportunidades "
        "ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'Ativo'"
    )
    criar_constraint_se_ausente(
        db,
        "chk_oportunidades_titulo",
        "ALTER TABLE oportunidades ADD CONSTRAINT chk_oportunidades_titulo "
        "CHECK (char_length(btrim(titulo)) >= 3)",
    )
    criar_constraint_se_ausente(
        db,
        "chk_oportunidades_bairro",
        "ALTER TABLE oportunidades ADD CONSTRAINT chk_oportunidades_bairro "
        "CHECK (char_length(btrim(bairro)) >= 2)",
    )
    criar_constraint_se_ausente(
        db,
        "chk_oportunidades_status",
        "ALTER TABLE oportunidades ADD CONSTRAINT chk_oportunidades_status "
        "CHECK (status IN ('Ativo', 'Cancelado', 'Concluido'))",
    )

    # 5. Remove objetos antigos antes de recriá-los com o novo modelo.
    db.execute("DROP FUNCTION IF EXISTS relatorio_por_categoria()")
    db.execute("DROP VIEW IF EXISTS vw_oportunidades_detalhes")
    if coluna_antiga:
        db.execute("ALTER TABLE oportunidades DROP COLUMN categoria")

    # 6. VIEW com JOIN entre tabelas (usada pela procedure de relatório).
    db.execute(
        """
        CREATE VIEW vw_oportunidades_detalhes AS
        SELECT o.id, o.titulo, o.categoria_id, c.nome AS categoria,
               o.bairro, o.gratuito, o.status, o.criado_em
        FROM oportunidades o
        JOIN categorias c ON c.id = o.categoria_id
        """
    )

    # 7. Function usada pelo endpoint de relatório da Web API.
    db.execute(
        """
        CREATE FUNCTION relatorio_por_categoria()
        RETURNS TABLE (categoria VARCHAR(100), quantidade BIGINT,
                       total_gratuitas BIGINT)
        LANGUAGE sql
        AS $$
            SELECT v.categoria, COUNT(*),
                   COUNT(*) FILTER (WHERE v.gratuito)
            FROM vw_oportunidades_detalhes v
            GROUP BY v.categoria
            ORDER BY v.categoria;
        $$
        """
    )

    # 8. Procedure chamada pela API (requisito 1.d).
    db.execute(
        """
        CREATE OR REPLACE PROCEDURE marcar_gratuito(p_id INTEGER,
                                                    p_gratuito BOOLEAN)
        LANGUAGE plpgsql
        AS $$
        BEGIN
            UPDATE oportunidades SET gratuito = p_gratuito WHERE id = p_id;
        END;
        $$
        """
    )

    # 9. Procedure que usa a VIEW com JOIN para gerar um relatório (1.e).
    db.execute(
        """
        CREATE OR REPLACE PROCEDURE gerar_relatorio_view()
        LANGUAGE plpgsql
        AS $$
        DECLARE
            linha RECORD;
        BEGIN
            FOR linha IN
                SELECT v.categoria, COUNT(*) AS quantidade,
                       COUNT(*) FILTER (WHERE v.gratuito) AS gratuitas
                FROM vw_oportunidades_detalhes v
                GROUP BY v.categoria
                ORDER BY v.categoria
            LOOP
                RAISE NOTICE 'Categoria: % | Oportunidades: % | Gratuitas: %',
                    linha.categoria, linha.quantidade, linha.gratuitas;
            END LOOP;
        END;
        $$
        """
    )

    # 10. Dados iniciais para demonstração.
    for nome in ("Educação", "Cultura", "Lazer"):
        db.execute(
            "INSERT INTO categorias (nome) VALUES (%s) "
            "ON CONFLICT (nome) DO NOTHING",
            (nome,),
        )

    vazia = db.execute("SELECT 1 FROM oportunidades LIMIT 1").fetchone()
    if not vazia:
        db.execute(
            """
            INSERT INTO oportunidades (titulo, categoria_id, bairro, gratuito)
            SELECT v.titulo,
                   (SELECT c.id FROM categorias c WHERE c.nome = v.categoria),
                   v.bairro, v.gratuito
            FROM (VALUES
                ('Oficina Gratuita de Python', 'Educação', 'Centro', TRUE),
                ('Feira de Artesanato Local', 'Cultura', 'Aparecida', TRUE)
            ) AS v(titulo, categoria, bairro, gratuito)
            """
        )
