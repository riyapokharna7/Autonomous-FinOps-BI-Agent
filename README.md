# 📊 Autonomous Cloud & LLM FinOps Text-to-SQL & BI Agent

An end-to-end **Enterprise FinOps Analytics & Autonomous BI System** that enables engineering and finance leaders to query live **MySQL 8.0** cloud and LLM billing logs in plain English—backed by a **self-correcting LangGraph SQL Agent**, **read-only security guardrails**, a **FastAPI REST service**, a **Streamlit BI app**, and an **Executive Power BI Dashboard**.

---

## 🏗️ System Architecture

```mermaid
graph TD
    A[Business / FinOps User] -->|Plain English Question| B[Streamlit BI App :8501]
    B -->|POST /analyze| C[FastAPI REST Backend :8000]
    C --> D[LangGraph StateGraph Agent]

    subgraph Self-Healing & Guardrail Pipeline
        D --> E[Node 1: Dynamic MySQL Schema Reader]
        E --> F[Node 2: Groq LLM SQL Generator]
        F --> G{Node 3: Read-Only Guardrail & Execution}
        G -->|Syntax / Schema Error < 3 Retries| F
        G -->|Valid SELECT Result| H[Node 4: Grounded Executive Summary]
    end

    G <-->|Live SQL Queries| I[(MySQL 8.0: enterprise_finops_db)]
    I -->|Direct Relational Connector| J[Executive Power BI Dashboard]
    H -->|JSON Insights + SQL + Data| B
```

---

## 🚀 Key Engineering Highlights

* **Self-Healing Text-to-SQL Loop (LangGraph):** Dynamically inspects live `SHOW CREATE TABLE` schemas and sample rows; automatically catches MySQL syntax or `ONLY_FULL_GROUP_BY` errors and self-corrects up to 3 iterations.
* **Strict Read-Only Security Guardrails:** Enforces regex and statement-level validation to allow only single `SELECT`/`WITH` queries while blocking destructive operations (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `TRUNCATE`, stacked queries).
* **Zero-Hallucination Financial Grounding:** Constrains LLM executive summaries strictly to returned SQL row values and units, preventing fabricated metrics or inflated currency scales.
* **Decoupled Microservice Design:** Separates the AI orchestration layer (`src/agent.py`), REST API (`src/api.py` with Swagger docs), interactive UI (`app.py`), and executive BI layer (`finops_dashboard.pbix`).

---

## 📸 Dashboard & UI Previews

### 1. Streamlit Autonomous FinOps BI App
![Streamlit FinOps BI App](assets/streamlit_dashboard.png)

### 2. Power BI Executive FinOps Dashboard
![Power BI Executive Dashboard](assets/powerbi_dashboard.png)

---

## 🗄️ Database Schema (`enterprise_finops_db`)

Relational MySQL 8.0 schema populated with **1,380+ realistic FinOps records**:
1. **`team_budgets`**: Department ownership and monthly USD budget caps (`GenAI Platform`, `Core Infrastructure`, `Data Engineering`, `Product Analytics`).
2. **`microservices`**: Service-to-team mapping and deployment environments (`prod`, `staging`).
3. **`cloud_infrastructure_logs`**: Daily AWS & GCP compute and storage spend per microservice.
4. **`llm_api_usage`**: Granular token consumption (`input_tokens`, `output_tokens`), latency (`ms`), and USD cost across `gpt-4o`, `claude-3.5-sonnet`, and `llama-3.1-70b`, including a simulated 15-day cost anomaly spike on `AI-Support-Bot`.

---

## ⚙️ Local Setup & Run Instructions

### 1. Clone & Install Dependencies
```bash
git clone [https://github.com/riyapokharna7/Autonomous-FinOps-BI-Agent.git](https://github.com/riyapokharna7/Autonomous-FinOps-BI-Agent.git)
cd Autonomous-FinOps-BI-Agent
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a `.env` file in the root directory:
```env
GROQ_API_KEY="your_groq_api_key"
MYSQL_HOST="localhost"
MYSQL_USER="root"
MYSQL_PASSWORD="your_mysql_password"
MYSQL_DATABASE="enterprise_finops_db"
```

### 3. Initialize MySQL Database & Launch Services
```bash
# Populate MySQL tables
python setup_mysql_finops.py

# Terminal 1: Start FastAPI Backend
uvicorn src.api:app --reload

# Terminal 2: Launch Streamlit Frontend
streamlit run app.py
```

### 4. Run via Docker
```bash
docker build -t finops-bi-agent .
docker run -p 8000:8000 -p 8501:8501 --env-file .env -e MYSQL_HOST=host.docker.internal finops-bi-agent
```