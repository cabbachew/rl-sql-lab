from fastapi import FastAPI
import psycopg2, os

app = FastAPI()

DB_DSN = os.getenv("DB_DSN", "postgresql://admin:adminpw@localhost:5433/bizdb")

@app.get("/")
def root():
    return {"status": "ok", "message": "Evaluator API running"}

@app.post("/execute")
def execute_sql(payload: dict):
    sql = payload.get("sql")
    if not sql:
        return {"ok": False, "error": "No SQL provided"}

    rows = []
    try:
        with psycopg2.connect(DB_DSN) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)

                if cur.description is None:
                    return {"ok": True, "rowcount": cur.rowcount}
                rows = cur.fetchall()
            return {"ok": True, "rows": rows[:5]}
    except Exception as e:
        return {"ok": False, "error": str(e)}