-- ============================================================
-- ConectaPVH - Script completo do banco de dados (PostgreSQL)
-- Atividade 2 - Desenvolvimento Web III + Banco de Dados II
-- ============================================================
-- Este arquivo recria todo o banco do zero. Também é possível
-- executar `python run.py`, pois app/db.py aplica a mesma estrutura.

-- ------------------------------------------------------------
-- 1. Limpeza (para recriar o schema)
-- ------------------------------------------------------------
DROP VIEW IF EXISTS vw_oportunidades_detalhes;
DROP FUNCTION IF EXISTS relatorio_por_categoria();
DROP PROCEDURE IF EXISTS gerar_relatorio_view();
DROP PROCEDURE IF EXISTS marcar_gratuito(INTEGER, BOOLEAN);
DROP TABLE IF EXISTS oportunidades;
DROP TABLE IF EXISTS categorias;

-- ------------------------------------------------------------
-- 2. Tabelas normalizadas
-- ------------------------------------------------------------
CREATE TABLE categorias (
    id     INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- chave primária da categoria
    nome   VARCHAR(100) NOT NULL UNIQUE                      -- nome único da categoria (ex.: Educação)
);

COMMENT ON COLUMN categorias.id IS 'Identificador único gerado automaticamente para a categoria.';
COMMENT ON COLUMN categorias.nome IS 'Nome da categoria usado na classificação das oportunidades.';

CREATE TABLE oportunidades (
    id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- chave primária da oportunidade
    titulo       VARCHAR(200) NOT NULL,                            -- título do evento/curso/serviço
    categoria_id INTEGER NOT NULL,                                 -- chave estrangeira para categorias(id)
    bairro       VARCHAR(100) NOT NULL,                            -- bairro onde a oportunidade ocorre
    gratuito     BOOLEAN NOT NULL DEFAULT TRUE,                    -- indica se o acesso é gratuito
    status       VARCHAR(20) NOT NULL DEFAULT 'Ativo',             -- situação: Ativo, Cancelado ou Concluido
    criado_em    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP      -- data/hora do cadastro
);

COMMENT ON COLUMN oportunidades.id IS 'Identificador único gerado automaticamente para a oportunidade.';
COMMENT ON COLUMN oportunidades.titulo IS 'Título da oportunidade divulgada.';
COMMENT ON COLUMN oportunidades.categoria_id IS 'Categoria da oportunidade; referencia categorias(id).';
COMMENT ON COLUMN oportunidades.bairro IS 'Bairro de realização da oportunidade.';
COMMENT ON COLUMN oportunidades.gratuito IS 'Verdadeiro quando a oportunidade é gratuita.';
COMMENT ON COLUMN oportunidades.status IS 'Situação atual: Ativo, Cancelado ou Concluido.';
COMMENT ON COLUMN oportunidades.criado_em IS 'Data e hora em que o registro foi criado.';

-- ------------------------------------------------------------
-- 3. Chave estrangeira e CHECK constraints (3 regras)
-- ------------------------------------------------------------
ALTER TABLE oportunidades
    ADD CONSTRAINT fk_oportunidades_categoria
    FOREIGN KEY (categoria_id) REFERENCES categorias(id)
    ON DELETE RESTRICT;

ALTER TABLE oportunidades
    ADD CONSTRAINT chk_oportunidades_titulo
    CHECK (char_length(btrim(titulo)) >= 3);

ALTER TABLE oportunidades
    ADD CONSTRAINT chk_oportunidades_bairro
    CHECK (char_length(btrim(bairro)) >= 2);

ALTER TABLE oportunidades
    ADD CONSTRAINT chk_oportunidades_status
    CHECK (status IN ('Ativo', 'Cancelado', 'Concluido'));

-- ------------------------------------------------------------
-- 4. Dados iniciais
-- ------------------------------------------------------------
INSERT INTO categorias (nome) VALUES
    ('Educação'), ('Cultura'), ('Lazer'), ('Outros');

INSERT INTO oportunidades (titulo, categoria_id, bairro, gratuito)
SELECT v.titulo,
       (SELECT c.id FROM categorias c WHERE c.nome = v.categoria),
       v.bairro,
       v.gratuito
FROM (VALUES
    ('Oficina Gratuita de Python', 'Educação', 'Centro', TRUE),
    ('Feira de Artesanato Local', 'Cultura', 'Aparecida', TRUE)
) AS v(titulo, categoria, bairro, gratuito);

-- ------------------------------------------------------------
-- 5. VIEW com JOIN entre tabelas
-- ------------------------------------------------------------
CREATE VIEW vw_oportunidades_detalhes AS
SELECT o.id,
       o.titulo,
       o.categoria_id,
       c.nome AS categoria,
       o.bairro,
       o.gratuito,
       o.status,
       o.criado_em
FROM oportunidades o
JOIN categorias c ON c.id = o.categoria_id;

-- ------------------------------------------------------------
-- 6. Function usada pelo endpoint de relatório da Web API
-- ------------------------------------------------------------
CREATE FUNCTION relatorio_por_categoria()
RETURNS TABLE (categoria VARCHAR(100), quantidade BIGINT,
               total_gratuitas BIGINT)
LANGUAGE sql
AS $$
    SELECT v.categoria, COUNT(*), COUNT(*) FILTER (WHERE v.gratuito)
    FROM vw_oportunidades_detalhes v
    GROUP BY v.categoria
    ORDER BY v.categoria;
$$;

-- ------------------------------------------------------------
-- 7. Stored procedure chamada pela Web API (PATCH)
-- ------------------------------------------------------------
CREATE PROCEDURE marcar_gratuito(p_id INTEGER, p_gratuito BOOLEAN)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE oportunidades SET gratuito = p_gratuito WHERE id = p_id;
END;
$$;

-- Exemplo de chamada pela API: CALL marcar_gratuito(1, false);

-- ------------------------------------------------------------
-- 8. Stored procedure que usa a VIEW com JOIN para gerar relatório
--    (não precisa ser chamada pela API)
-- ------------------------------------------------------------
CREATE PROCEDURE gerar_relatorio_view()
LANGUAGE plpgsql
AS $$
DECLARE
    linha RECORD;
BEGIN
    FOR linha IN
        SELECT v.categoria,
               COUNT(*) AS quantidade,
               COUNT(*) FILTER (WHERE v.gratuito) AS gratuitas
        FROM vw_oportunidades_detalhes v
        GROUP BY v.categoria
        ORDER BY v.categoria
    LOOP
        RAISE NOTICE 'Categoria: % | Oportunidades: % | Gratuitas: %',
            linha.categoria, linha.quantidade, linha.gratuitas;
    END LOOP;
END;
$$;

-- Exemplo: CALL gerar_relatorio_view();
-- Exemplo: SELECT * FROM relatorio_por_categoria();
