# ConectaPVH — API REST (Flask + PostgreSQL)

API de oportunidades (eventos, cursos e serviços) com CRUD completo e um relatório simples. Os dados são persistidos em PostgreSQL com `psycopg 3`.

## Pré-requisitos

- Python 3.10 ou superior
- PostgreSQL instalado e rodando (local ou remoto)

## Instalação

No PowerShell, dentro da pasta `myprojectc`:

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

## Configurando o banco

1. Crie o banco de dados (via pgAdmin ou `psql`):

   ```sql
   CREATE DATABASE conectapvh;
   ```

2. Copie `.env.example` para `.env` e ajuste a URL de conexão se necessário:

   ```env
   DATABASE_URL=postgresql://postgres:postgres@localhost:5432/conectapvh
   ```

   Formato: `postgresql://usuario:senha@host:porta/nome_do_banco`.

3. Inicie a API. As tabelas `categorias` e `oportunidades`, a FK, as 3 CHECK constraints, a VIEW, a function e as procedures são criadas automaticamente na primeira execução:

   ```powershell
   python run.py
   ```

   Também é possível aplicar tudo manualmente com `flask --app run init-db` ou executando `database/script.sql`.

Se o PostgreSQL estiver fora do ar, a API sobe e avisa no console; as chamadas aos endpoints retornam `503` com uma mensagem em JSON.

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/oportunidades` | Lista todas as oportunidades |
| GET | `/oportunidades/<id>` | Busca uma oportunidade pelo id |
| POST | `/oportunidades` | Cadastra uma nova oportunidade |
| PUT | `/oportunidades/<id>` | Atualiza uma oportunidade existente |
| DELETE | `/oportunidades/<id>` | Remove uma oportunidade |
| PATCH | `/oportunidades/<id>/gratuito` | Atualiza `gratuito` usando a procedure do banco |
| GET | `/oportunidades/relatorio` | Totais e contagem por categoria |

Exemplo de corpo para `POST`:

```json
{
  "titulo": "Curso de Python",
  "categoria": "Educação",
  "bairro": "Centro",
  "gratuito": true
}
```

No `PUT`, todos os campos são opcionais; apenas os enviados são alterados.

O agrupamento por categoria é feito pela **function do PostgreSQL** `relatorio_por_categoria()`, definida em `app/db.py` e chamada pelo endpoint com `SELECT categoria, quantidade FROM relatorio_por_categoria()`.

### Banco de dados (Parte 1 da atividade)

- **Normalização:** `categorias` (_id_, _nome_) e `oportunidades`, evitando repetição de texto da categoria.
- **PK:** `categorias.id` e `oportunidades.id` (`GENERATED ALWAYS AS IDENTITY`).
- **FK:** `oportunidades.categoria_id → categorias.id`.
- **3 CHECK constraints:** título com mínimo de 3 caracteres, bairro com mínimo de 2 e `status` dentro de `('Ativo', 'Cancelado', 'Concluido')`.
- **Procedure usada pela API:** `marcar_gratuito(id, booleano)`, chamada com `CALL` pelo endpoint `PATCH`.
- **Procedure com VIEW + JOIN:** `gerar_relatorio_view()` lê `vw_oportunidades_detalhes` (JOIN entre `oportunidades` e `categorias`) e emite o relatório por `RAISE NOTICE`.
- **Script completo:** `database/script.sql`, com comentário de descrição em todas as colunas.

Exemplo de relatório:

```json
{
  "total": 2,
  "total_gratuitas": 2,
  "por_categoria": [
    { "categoria": "Cultura", "quantidade": 1 },
    { "categoria": "Educação", "quantidade": 1 }
  ]
}
```

## Estrutura

```text
app/
  __init__.py      # fábrica da aplicação, config e tratamento de erro do banco
  db.py            # conexão, tabela e function SQL no PostgreSQL
  main/routes.py   # endpoints REST e validação do JSON
run.py             # ponto de entrada (porta 5000)
database/script.sql # script completo do BD, com comentários nas colunas
requirements.txt   # dependências do projeto
.env.example       # modelo de configuração da conexão
```
