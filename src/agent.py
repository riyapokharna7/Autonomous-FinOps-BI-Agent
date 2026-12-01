import os
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, List, TypedDict

import mysql.connector
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph

load_dotenv()

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0)

def get_mysql_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE")
    )


def serialize_value(val: Any) -> Any:
    """MySQL Decimal aur Date values ko clean JSON-safe Python types mein badalta hai."""
    if isinstance(val, Decimal):
        return round(float(val), 4)
    if isinstance(val, (date, datetime)):
        return val.isoformat()
    return val


class AgentState(TypedDict):
    question: str
    db_schema: str
    sql_query: str
    columns: List[str]
    rows: List[List[Any]]
    error: str
    retry_count: int
    executive_summary: str


# Node 1: MySQL se live schema aur sample rows nikaalna
def get_schema_node(state: AgentState):
    conn = get_mysql_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]

        schema_parts = []
        for table in tables:
            cursor.execute(f"SHOW CREATE TABLE {table};")
            create_stmt = cursor.fetchone()[1]

            cursor.execute(f"SELECT * FROM {table} LIMIT 2;")
            sample_rows = [
                [serialize_value(col) for col in r] for r in cursor.fetchall()
            ]
            schema_parts.append(f"{create_stmt};\n-- Sample rows: {sample_rows}")

        return {"db_schema": "\n\n".join(schema_parts), "retry_count": 0, "error": ""}
    finally:
        cursor.close()
        conn.close()


# Node 2: Plain English se MySQL 8.0 SELECT query likhna (ya pichla error fix karna)
def generate_sql_node(state: AgentState):
    system_prompt = (
        "You are a senior MySQL 8.0 FinOps Data Analyst. Given the database schema and a business question, "
        "write a single valid MySQL SELECT query to answer it.\n"
        "Strict Rules:\n"
        "1. Return ONLY raw SQL without markdown formatting, backticks, or explanations.\n"
        "2. Follow MySQL 8.0 ONLY_FULL_GROUP_BY rules properly.\n"
        "3. Use the latest date in the tables (e.g., MAX(log_date) or MAX(billing_date)) instead of CURDATE() when calculating relative days like 'last 15 days'.\n"
        "4. Never generate INSERT, UPDATE, DELETE, DROP, ALTER, or TRUNCATE."
    )

    user_prompt = (
        f"MySQL Schema:\n{state['db_schema']}\n\n"
        f"Business Question: {state['question']}"
    )

    if state.get("error"):
        user_prompt += (
            f"\n\nYour previous SQL query failed:\n{state['sql_query']}\n"
            f"MySQL Error: {state['error']}\n"
            "Fix the SQL query and return ONLY the corrected raw SQL."
        )

    response = llm.invoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    )

    clean_sql = re.sub(r"```(?:sql)?|```", "", response.content).strip()
    return {"sql_query": clean_sql}


# Node 3: Security Guardrails check karna aur MySQL par query run karna
def execute_sql_node(state: AgentState):
    sql = state["sql_query"].strip()
    retries = state.get("retry_count", 0)

    # Trailing semicolon hatayein aur multiple stacked queries block karein
    sql_no_trailing = sql.rstrip(";").strip()
    if ";" in sql_no_trailing:
        return {
            "error": "Security Guardrail: Multiple SQL statements are not allowed.",
            "retry_count": retries + 1,
        }

    # Sirf SELECT ya WITH queries allowed hain
    if not sql_no_trailing.upper().startswith(("SELECT", "WITH")):
        return {
            "error": "Security Guardrail: Only read-only SELECT queries are permitted.",
            "retry_count": retries + 1,
        }

    # Destructive keywords block karein
    forbidden = r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|REPLACE|CREATE|GRANT|REVOKE|OUTFILE)\b"
    if re.search(forbidden, sql_no_trailing, re.IGNORECASE):
        return {
            "error": "Security Guardrail: Destructive SQL keyword detected and blocked.",
            "retry_count": retries + 1,
        }

    conn = None
    cursor = None
    try:
        conn = get_mysql_connection()
        cursor = conn.cursor()
        cursor.execute(sql_no_trailing)

        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        raw_rows = cursor.fetchall()
        rows = [[serialize_value(col) for col in row] for row in raw_rows]

        return {"columns": columns, "rows": rows, "error": ""}
    except Exception as e:
        return {"error": str(e), "retry_count": retries + 1}
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# Conditional Edge: Error aane par max 3 baar khud query fix karega
def should_retry(state: AgentState):
    if state.get("error") and state.get("retry_count", 0) < 3:
        return "generate_sql"
    return "generate_insight"


# Node 4: Query result ko Executive FinOps Summary mein badalna
def generate_insight_node(state: AgentState):
    if state.get("error"):
        return {
            "executive_summary": f"Query execute nahi ho paayi: {state['error']}",
            "columns": [],
            "rows": [],
        }

    prompt = (
        f"Business Question: {state['question']}\n"
        f"Executed MySQL Query: {state['sql_query']}\n"
        f"Columns: {state['columns']}\n"
        f"Data Rows (top 30): {state['rows'][:30]}\n\n"
        "You are an Enterprise FinOps Analyst. Write a crisp executive summary in 3 bullet points "
        "and 1 concrete cost-optimization recommendation.\n"
        "STRICT GROUNDING RULES:\n"
        "- Report exact numbers and units strictly as shown in Data Rows (e.g., if cost is 1.7032, write $1.70 USD — NEVER add 'M' or 'K').\n"
        "- Do NOT invent percentages, totals, or comparisons not present in the Data Rows."
    )
    response = llm.invoke([HumanMessage(content=prompt)])
    return {"executive_summary": response.content}


# LangGraph Workflow Build & Compile
workflow = StateGraph(AgentState)
workflow.add_node("get_schema", get_schema_node)
workflow.add_node("generate_sql", generate_sql_node)
workflow.add_node("execute_sql", execute_sql_node)
workflow.add_node("generate_insight", generate_insight_node)

workflow.add_edge(START, "get_schema")
workflow.add_edge("get_schema", "generate_sql")
workflow.add_edge("generate_sql", "execute_sql")
workflow.add_conditional_edges("execute_sql", should_retry)
workflow.add_edge("generate_insight", END)

finops_agent = workflow.compile()


# Quick Local Test Block
if __name__ == "__main__":
    test_question = (
        "Which microservice and LLM model caused the highest API cost in the last 15 days, "
        "and which team owns it?"
    )
    print("Running FinOps BI Agent...\n")
    output = finops_agent.invoke({"question": test_question})

    print("=== GENERATED SQL ===")
    print(output["sql_query"])
    print(f"\nRetries Used: {output['retry_count']}")
    print("\n=== RAW DATA ===")
    print(output["columns"])
    for r in output["rows"]:
        print(r)
    print("\n=== EXECUTIVE SUMMARY ===")
    print(output["executive_summary"])