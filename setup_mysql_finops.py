import random
from datetime import datetime, timedelta
import mysql.connector
import os
from dotenv import load_dotenv

load_dotenv(override=True)

def build_enterprise_database():
    conn = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST"),
        port=int(os.getenv("MYSQL_PORT", 3306)),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE")
    )
    cursor = conn.cursor()

    cursor.execute("CREATE DATABASE IF NOT EXISTS enterprise_finops_db;")
    cursor.execute("USE enterprise_finops_db;")

    cursor.execute("DROP TABLE IF EXISTS llm_api_usage;")
    cursor.execute("DROP TABLE IF EXISTS cloud_infrastructure_logs;")
    cursor.execute("DROP TABLE IF EXISTS microservices;")
    cursor.execute("DROP TABLE IF EXISTS team_budgets;")

    # Table 1: Team Budgets
    cursor.execute("""
    CREATE TABLE team_budgets (
        team_owner VARCHAR(50) PRIMARY KEY,
        department VARCHAR(50) NOT NULL,
        monthly_budget_usd DECIMAL(10, 2) NOT NULL
    );
    """)

    # Table 2: Microservices
    cursor.execute("""
    CREATE TABLE microservices (
        service_id INT PRIMARY KEY,
        service_name VARCHAR(60) NOT NULL,
        team_owner VARCHAR(50) NOT NULL,
        environment VARCHAR(20) NOT NULL,
        FOREIGN KEY (team_owner) REFERENCES team_budgets(team_owner)
    );
    """)

    # Table 3: Cloud Infrastructure Logs
    cursor.execute("""
    CREATE TABLE cloud_infrastructure_logs (
        log_id INT AUTO_INCREMENT PRIMARY KEY,
        service_id INT NOT NULL,
        cloud_provider VARCHAR(20) NOT NULL,
        compute_cost_usd DECIMAL(10, 2) NOT NULL,
        storage_cost_usd DECIMAL(10, 2) NOT NULL,
        billing_date DATE NOT NULL,
        FOREIGN KEY (service_id) REFERENCES microservices(service_id)
    );
    """)

    # Table 4: LLM API Usage Logs
    cursor.execute("""
    CREATE TABLE llm_api_usage (
        api_log_id INT AUTO_INCREMENT PRIMARY KEY,
        service_id INT NOT NULL,
        model_name VARCHAR(40) NOT NULL,
        input_tokens INT NOT NULL,
        output_tokens INT NOT NULL,
        api_cost_usd DECIMAL(10, 4) NOT NULL,
        latency_ms INT NOT NULL,
        log_date DATE NOT NULL,
        FOREIGN KEY (service_id) REFERENCES microservices(service_id)
    );
    """)

    teams = [
        ("GenAI Platform", "AI Engineering", 4500.00),
        ("Core Backend", "Platform Engineering", 6000.00),
        ("Data Intelligence", "Analytics & BI", 3500.00),
        ("Growth & Search", "Product Engineering", 3000.00)
    ]
    cursor.executemany("INSERT INTO team_budgets VALUES (%s, %s, %s);", teams)

    services = [
        (101, "AI-Support-Bot", "GenAI Platform", "Production"),
        (102, "Contract-RAG-Engine", "GenAI Platform", "Production"),
        (103, "Auth-Billing-API", "Core Backend", "Production"),
        (104, "Payment-Gateway-Worker", "Core Backend", "Production"),
        (105, "ETL-Warehouse-Sync", "Data Intelligence", "Production"),
        (106, "BI-Query-Copilot", "Data Intelligence", "Staging"),
        (107, "Semantic-Search-API", "Growth & Search", "Production"),
        (108, "Lead-Scoring-Service", "Growth & Search", "Production")
    ]
    cursor.executemany("INSERT INTO microservices VALUES (%s, %s, %s, %s);", services)

    end_date = datetime(2026, 11, 25)
    cloud_rows = []
    llm_rows = []

    models = [
        ("llama-3.3-70b", 0.0007),
        ("gpt-4o-mini", 0.0004),
        ("claude-3.5-sonnet", 0.0090),
        ("gpt-4o", 0.0100)
    ]

    for day_offset in range(60):
        current_date = (end_date - timedelta(days=day_offset)).strftime("%Y-%m-%d")

        for svc_id, svc_name, _, _ in services:
            provider = "AWS" if svc_id % 2 == 0 else "GCP"
            compute = round(random.uniform(12.0, 48.0), 2)
            storage = round(random.uniform(3.0, 15.0), 2)
            cloud_rows.append((svc_id, provider, compute, storage, current_date))

        ai_services = [101, 102, 106, 107, 108]
        for _ in range(15):
            svc_id = random.choice(ai_services)

            if svc_id == 101 and day_offset < 15:
                model_name, rate_per_1k = random.choice([("gpt-4o", 0.0100), ("claude-3.5-sonnet", 0.0090)])
                in_tokens = random.randint(4000, 12000)
                out_tokens = random.randint(800, 2500)
                latency = random.randint(1400, 3200)
            else:
                model_name, rate_per_1k = random.choice([("llama-3.3-70b", 0.0007), ("gpt-4o-mini", 0.0004)])
                in_tokens = random.randint(800, 3500)
                out_tokens = random.randint(200, 900)
                latency = random.randint(350, 1100)

            cost = round(((in_tokens + out_tokens) / 1000) * rate_per_1k, 4)
            llm_rows.append((svc_id, model_name, in_tokens, out_tokens, cost, latency, current_date))

    cursor.executemany("""
        INSERT INTO cloud_infrastructure_logs (service_id, cloud_provider, compute_cost_usd, storage_cost_usd, billing_date)
        VALUES (%s, %s, %s, %s, %s);
    """, cloud_rows)

    cursor.executemany("""
        INSERT INTO llm_api_usage (service_id, model_name, input_tokens, output_tokens, api_cost_usd, latency_ms, log_date)
        VALUES (%s, %s, %s, %s, %s, %s, %s);
    """, llm_rows)

    conn.commit()
    cursor.close()
    conn.close()
    print("Success! 'enterprise_finops_db' MySQL mein ban gaya hai (4 tables, 1,380+ rows).")

if __name__ == "__main__":
    build_enterprise_database()