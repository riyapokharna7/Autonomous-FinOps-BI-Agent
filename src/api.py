from typing import Any, List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from src.agent import finops_agent, get_mysql_connection

app = FastAPI(
    title="Autonomous FinOps Text-to-SQL & BI API",
    description="Self-correcting LangGraph SQL Agent with MySQL 8.0 and Read-Only Guardrails",
    version="1.0.0",
)


class QueryRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=5,
        example="Which team exceeded their monthly budget and what is their total spend?",
    )


class QueryResponse(BaseModel):
    question: str
    sql_query: str
    columns: List[str]
    rows: List[List[Any]]
    retries_used: int
    executive_summary: str


@app.get("/health")
def health_check():
    """MySQL database aur API server ki connectivity check karta hai."""
    try:
        conn = get_mysql_connection()
        conn.close()
        return {"status": "healthy", "database": "enterprise_finops_db connected"}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database connection failed: {str(e)}")


@app.get("/schema")
def list_tables():
    """Connected MySQL database ki saari tables ki list return karta hai."""
    conn = get_mysql_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]
        return {"database": "enterprise_finops_db", "tables": tables}
    finally:
        cursor.close()
        conn.close()


@app.post("/analyze", response_model=QueryResponse)
def analyze_finops_data(request: QueryRequest):
    """Plain English business question ko safe MySQL query aur BI summary mein badalta hai."""
    try:
        result = finops_agent.invoke({"question": request.question})
        return QueryResponse(
            question=request.question,
            sql_query=result.get("sql_query", ""),
            columns=result.get("columns", []),
            rows=result.get("rows", []),
            retries_used=result.get("retry_count", 0),
            executive_summary=result.get("executive_summary", ""),
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))