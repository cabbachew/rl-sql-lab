from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import psycopg2, os
import sqlglot

app = FastAPI(title="Evaluator (hardened-minimal)")

DB_DSN = os.getenv("DB_DSN", "postgresql://admin:adminpw@localhost:5433/bizdb")

# Per-request SQL timeout in milliseconds (DB-side fuse)
STATEMENT_TIMEOUT_MS = int(os.getenv("STATEMENT_TIMEOUT_MS", "3000"))

class SQLIn(BaseModel):
    sql: str

@app.get("/")
def root():
    return {"status": "ok", "message": "Evaluator API running"}

@app.get("/health/db")
def health_db():
    try:
        with psycopg2.connect(DB_DSN) as _conn:
            pass
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def validate_select_only(sql: str):
    """
    Validate that the SQL is a SELECT statement only.
    Reject DDL/DML statements.
    """
    try:
        # parse_one returns an AST or raises on invalid SQL
        ast = sqlglot.parse_one(sql, read="postgres")
    except Exception as e:
        # parser couldn't make sense of it
        raise HTTPException(status_code=400, detail=f"parse_error: {e}")

    # Check for unsafe top-level verbs by walking the AST tokens
    # sqlglot AST nodes have types
    unsafe = {"Insert", "Update", "Delete", "Drop", "Alter", "Create", "Truncate","Grant", "Revoke", "Copy"}
    # Top-level node class name (e.g., 'Select', 'With')
    top = ast.__class__.__name__
    if top not in {"Select", "With"}:
        raise HTTPException(status_code=400, detail=f"unsafe_top_level:{top}")


@app.post("/execute")
def execute_sql(payload: SQLIn):
    sql = (payload.sql or "").strip()
    if not sql:
        raise HTTPException(status_code=400, detail="no_sql")

    # 1) Guard: must be SELECT/WITH only
    validate_select_only(sql)

    # 2) DB execution with safety settings
    try:
        with psycopg2.connect(DB_DSN) as conn:
            with conn.cursor() as cur:
                # Set a strict statement timeout (DB aborts long queries)
                cur.execute(f"SET statement_timeout = {STATEMENT_TIMEOUT_MS};")
                # Force the session to be read-only (blocks writes even if user can)
                cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;")
                # Optional but good hygiene: restrict search_path (single schema)
                cur.execute("SET search_path TO public;")

                cur.execute(sql)

                if cur.description is None:
                    # Non-row-returning statement in a SELECT-only API?
                    # This should be rare; still return something sensible.
                    return {"ok": True, "rowcount": cur.rowcount}

                rows = cur.fetchall()
                return {"ok": True, "rows": rows[:5]}
    except psycopg2.Error as e:
        # Database error (timeout, permission, syntax at exec)
        raise HTTPException(status_code=400, detail=f"exec_error:{e.pgcode or ''}:{e.pgerror or str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"internal:{str(e)}")