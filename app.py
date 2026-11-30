import pandas as pd
import requests
import streamlit as st

API_BASE_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Autonomous FinOps BI Agent",
    page_icon="📊",
    layout="wide",
)

# Sidebar: Live System Status & One-Click Founder Questions
with st.sidebar:
    st.header("⚙️ System Health")
    try:
        health_res = requests.get(f"{API_BASE_URL}/health", timeout=3)
        if health_res.status_code == 200:
            st.success("FastAPI + MySQL Connected")
        else:
            st.error("Database Connection Issue")
    except Exception:
        st.error("FastAPI Server Offline (Run uvicorn first)")

    st.divider()
    st.subheader("💡 Sample FinOps Queries")
    sample_questions = [
        "Which microservice and LLM model caused the highest API cost in the last 15 days, and which team owns it?",
        "Show total cloud compute and storage cost by cloud provider (AWS vs GCP) and team.",
        "Compare total LLM API cost and average latency across all models.",
        "Which teams are closest to exceeding their monthly budget based on total cloud and LLM spend?",
    ]

    for idx, q in enumerate(sample_questions):
        if st.button(q, key=f"sample_{idx}", use_container_width=True):
            st.session_state["active_question"] = q

    st.divider()
    st.caption("Stack: MySQL 8.0 • LangGraph • Groq • FastAPI • Streamlit")

# Main Header
st.title("📊 Autonomous Cloud & LLM FinOps BI Agent")
st.markdown(
    "Ask plain-English business questions over live **MySQL (`enterprise_finops_db`)** billing logs "
    "with read-only SQL guardrails and self-healing query generation."
)

# Query Input Box
default_q = st.session_state.get("active_question", sample_questions[0])
question = st.text_input(
    "Enter your FinOps business question:",
    value=default_q,
    placeholder="e.g., Which team spent the most on gpt-4o this month?",
)

run_clicked = st.button("🚀 Run BI Analysis", type="primary")

if run_clicked and question.strip():
    with st.spinner("Agent inspecting schema, writing MySQL query & analyzing spend..."):
        try:
            response = requests.post(
                f"{API_BASE_URL}/analyze",
                json={"question": question.strip()},
                timeout=45,
            )

            if response.status_code != 200:
                st.error(f"API Error ({response.status_code}): {response.text}")
            else:
                data = response.json()

                # Top Metrics Strip
                m1, m2, m3 = st.columns(3)
                m1.metric("SQL Self-Healing Retries", data.get("retries_used", 0))
                m2.metric("Records Returned", len(data.get("rows", [])))
                m3.metric("Guardrail Status", "Read-Only Verified ✅")

                st.divider()

                # Two-Column Result Layout
                left_col, right_col = st.columns([1.1, 1])

                with left_col:
                    st.subheader("🧠 Executive FinOps Summary")
                    st.markdown(data.get("executive_summary", "No summary generated."))

                    with st.expander("🔍 View Generated MySQL Query", expanded=True):
                        st.code(data.get("sql_query", ""), language="sql")

                with right_col:
                    st.subheader("📋 Live MySQL Query Output")
                    cols = data.get("columns", [])
                    rows = data.get("rows", [])

                    if cols and rows:
                        df = pd.DataFrame(rows, columns=cols)
                        st.dataframe(df, use_container_width=True)

                        # Auto-Chart jab kam se kam 2 rows aur numeric columns hon
                        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
                        non_numeric_cols = [c for c in df.columns if c not in numeric_cols]

                        if len(df) > 1 and numeric_cols and non_numeric_cols:
                            st.subheader("📈 Visual Breakdown")
                            chart_df = df.set_index(non_numeric_cols[0])[numeric_cols]
                            if "date" in non_numeric_cols[0].lower():
                                st.line_chart(chart_df)
                            else:
                                st.bar_chart(chart_df)
                    else:
                        st.info("Query executed successfully, but returned 0 rows.")

        except requests.exceptions.ConnectionError:
            st.error(
                "FastAPI server se connection nahi ho paaya. Pehle terminal mein "
                "`uvicorn src.api:app --reload` chalu rakhein."
            )
        except Exception as e:
            st.error(f"Unexpected Error: {str(e)}")