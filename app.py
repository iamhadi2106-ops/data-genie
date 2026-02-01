import os
import json
import sqlite3
import tempfile
from pathlib import Path
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv(), override=True)

import streamlit as st
import pandas as pd

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from groq import APITimeoutError

# ---------------- CONFIG ---------------- #

MODEL_FAST = "llama-3.1-8b-instant"
MODEL_SMART = "llama-3.3-70b-versatile"

MAX_ROWS = 20
MAX_SCHEMA_CHARS = 3500

# ---------------- UI STYLING ---------------- #

def inject_custom_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Outfit:wght@400;600;800&display=swap');

    :root {
        --primary: #6366f1;
        --secondary: #8b5cf6;
        --bg-glass: rgba(255, 255, 255, 0.05);
        --border-glass: rgba(255, 255, 255, 0.1);
        --text-primary: #f8fafc;
        --text-secondary: #94a3b8;
    }

    [data-testid="stAppViewContainer"] {
        background: radial-gradient(circle at top right, rgba(99, 102, 241, 0.15), transparent),
                    radial-gradient(circle at bottom left, rgba(139, 92, 246, 0.15), transparent),
                    #0f172a;
        font-family: 'Inter', sans-serif;
    }

    [data-testid="stSidebar"] {
        background-color: rgba(15, 23, 42, 0.7) !important;
        backdrop-filter: blur(20px);
        border-right: 1px solid var(--border-glass);
    }

    h1, h2, h3 {
        font-family: 'Outfit', sans-serif !important;
        font-weight: 800 !important;
        letter-spacing: -0.02em;
    }

    .stButton > button {
        background: linear-gradient(135deg, var(--primary), var(--secondary)) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 0.6rem 1.5rem !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.3) !important;
    }

    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(99, 102, 241, 0.5) !important;
    }

    .glass-card {
        background: var(--bg-glass);
        backdrop-filter: blur(12px);
        border: 1px solid var(--border-glass);
        border-radius: 20px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
    }

    .chat-bubble-user {
        background: rgba(99, 102, 241, 0.2);
        border: 1px solid rgba(99, 102, 241, 0.3);
        border-radius: 18px 18px 4px 18px;
        padding: 1rem 1.2rem;
        margin-left: auto;
        max-width: 80%;
    }

    .chat-bubble-assistant {
        background: var(--bg-glass);
        border: 1px solid var(--border-glass);
        border-radius: 18px 18px 18px 4px;
        padding: 1rem 1.2rem;
        max-width: 85%;
    }

    code {
        color: #e2e8f0 !important;
        background: rgba(0, 0, 0, 0.3) !important;
    }

    /* Minimal Scrollbar */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--border-glass); border-radius: 10px; }
    </style>
    """, unsafe_allow_html=True)

# ---------------- LLM ---------------- #

@st.cache_resource
def get_llm(api_key: str, model_name: str):
    """
    Cached function to create the ChatGroq instance. 
    Passing api_key as an argument ensures that if the key changes, 
    Streamlit will clear the cache and create a new client.
    """
    return ChatGroq(
        api_key=api_key,
        model=model_name,
        temperature=0,
        timeout=30,
        max_retries=1,
        streaming=False,
    )

def test_api_key(api_key: str, model_name: str) -> bool:
    try:
        tmp_llm = ChatGroq(api_key=api_key, model=model_name, timeout=10)
        tmp_llm.invoke("Hi")
        return True
    except Exception as e:
        st.session_state.last_api_error = str(e)
        return False

# ---------------- DB HELPERS ---------------- #

def save_uploaded_db(uploaded_file) -> str:
    uploaded_file.seek(0)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        tmp.write(uploaded_file.read())
        return tmp.name

def convert_csv_to_db(uploaded_file) -> str:
    uploaded_file.seek(0)
    # Sanitize table name: must start with letter/underscore and be alphanumeric
    raw_name = Path(uploaded_file.name).stem
    clean_name = "".join(c for c in raw_name if c.isalnum() or c == "_")
    if not clean_name or clean_name[0].isdigit():
        clean_name = f"t_{clean_name}"
    
    # Use sep=None and engine='python' for auto-delimiter detection (tabs, commas, etc.)
    df = pd.read_csv(uploaded_file, sep=None, engine='python')
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        path = tmp.name
    conn = sqlite3.connect(path)
    df.to_sql(clean_name, conn, index=False, if_exists="replace")
    conn.close()
    return path

def convert_excel_to_db(uploaded_file) -> str:
    uploaded_file.seek(0)
    raw_name = Path(uploaded_file.name).stem
    clean_name = "".join(c for c in raw_name if c.isalnum() or c == "_")
    if not clean_name or clean_name[0].isdigit():
        clean_name = f"t_{clean_name}"
        
    df = pd.read_excel(uploaded_file)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
        path = tmp.name
    conn = sqlite3.connect(path)
    df.to_sql(clean_name, conn, index=False, if_exists="replace")
    conn.close()
    return path

def connect_db(path: str):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn

def get_schema(conn) -> dict:
    cur = conn.cursor()
    schema = {}
    tables = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()

    for (t,) in tables:
        cols = cur.execute(f"PRAGMA table_info({t})").fetchall()
        schema[t] = [c[1] for c in cols]

    return schema

def schema_to_text(schema: dict) -> str:
    lines = []
    for table, cols in schema.items():
        # Show up to 50 columns so the AI sees everything
        preview = ", ".join(cols[:50])
        extra = " ..." if len(cols) > 50 else ""
        lines.append(f"- {table}({preview}{extra})")

    text = "\n".join(lines)
    return text[:MAX_SCHEMA_CHARS]

# ---------------- AGENT ---------------- #

def ask_llm_for_sql(llm, question: str, schema_text: str) -> dict:
    system = SystemMessage(
        content=(
            "You are DataGenie, an expert SQLite assistant.\n"
            "Rules:\n"
            "- ONLY SELECT queries\n"
            "- Use ONLY listed tables and columns\n"
            "- ALWAYS add LIMIT 20 if missing\n"
            "- CRITICAL: Use double quotes around ANY table or column names that look unusual or start with numbers (e.g. \"1000customer\").\n"
            "- Return STRICT JSON\n\n"
            f"SCHEMA:\n{schema_text}"
        )
    )

    user = HumanMessage(
        content=(
            f"User question: {question}\n\n"
            "Return JSON only:\n"
            '{"sql":"...","thinking":"...","followups":["...","..."]}'
        )
    )

    try:
        resp = llm.invoke([system, user])
        text = resp.content.strip()
        # Find JSON block more robustly
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
             raise ValueError("No JSON found")
        json_text = text[start : end + 1]
        return json.loads(json_text)

    except Exception as e:
        return {
            "sql": "",
            "thinking": f"I had trouble generating the response: {str(e)}",
            "followups": ["Try rephrasing the question", "What tables are available?"],
        }

def run_sql(conn, sql: str):
    if not sql.lower().startswith("select"):
        return "Blocked: Only SELECT queries are allowed."

    if "limit" not in sql.lower():
        sql = f"{sql} LIMIT {MAX_ROWS}"

    try:
        return pd.read_sql_query(sql, conn)
    except Exception as e:
        return f"SQL Error: {e}"

def explain_result(llm, question, sql, result):
    if isinstance(result, pd.DataFrame):
        if result.empty:
            preview = "The query returned 0 rows."
        else:
            try:
                preview = result.head(5).to_markdown(index=False)
            except ImportError:
                preview = result.head(5).to_string(index=False)
    else:
        preview = str(result)

    system = SystemMessage(
        content=(
            "Explain the result in simple, friendly language.\n"
            "If there was an error, explain it gently.\n"
            "End with one playful DataGenie line."
        )
    )

    user = HumanMessage(
        content=f"""
User question:
{question}

SQL:
{sql}

Result preview:
{preview}
"""
    )

    try:
        return llm.invoke([system, user]).content.strip()
    except Exception:
        return "🧞‍♂️ DataGenie had trouble explaining this result."

# ---------------- STREAMLIT UI ---------------- #

def main():
    st.set_page_config("DataGenie", "🧞‍♂️", layout="wide")
    inject_custom_css()

    st.markdown('<h1 style="text-align: center; margin-bottom: 0;">🧞‍♂️ DataGenie</h1>', unsafe_allow_html=True)
    st.markdown('<p style="text-align: center; color: #94a3b8; margin-bottom: 2rem;">Ask questions. Get SQL. Understand your data with magic.</p>', unsafe_allow_html=True)

    with st.sidebar:
        st.header("📂 Data Connection")
        uploaded = st.file_uploader(
            "Upload Data Source",
            type=["csv", "db", "sqlite", "xlsx", "xls", "tsv", "txt", "py"]
        )
        use_smart = st.checkbox("Use smarter (slower) model")
        
        st.header("🔑 API Key")
        key_input = st.text_input(
            "Enter Groq API Key",
            type="password",
            placeholder="gsk_...",
            help="Get it from console.groq.com"
        )
        env_key = (os.getenv("GROQ_API_KEY") or "").strip()
        if env_key:
            env_masked = f"{env_key[:7]}...{env_key[-4:]}" if len(env_key) > 10 else "****"
            st.success(f"✅ Found key in `.env`: `{env_masked}`")
        else:
            st.warning("⚠️ No `GROQ_API_KEY` found in `.env` file.")

        if key_input:
            st.info("Using manually entered API Key.")
            final_key = key_input.strip()
        else:
            final_key = env_key

        # Masked key display for verification of what is actually being used
        if final_key:
            masked = f"{final_key[:7]}...{final_key[-4:]}" if len(final_key) > 10 else "****"
            st.caption(f"Active Key: `{masked}`")
            st.link_button("🔑 Get Fresh Key", "https://console.groq.com/keys")
        
        model_name = MODEL_SMART if use_smart else MODEL_FAST

        if st.button("🧪 Test API Connection"):
            if not final_key:
                st.error("No API key provided to test.")
            else:
                with st.spinner("Testing..."):
                    if test_api_key(final_key, model_name):
                        st.success("✅ Connection Successful!")
                    else:
                        st.error("❌ Connection Failed.")
                        with st.expander("View Error Details"):
                            st.code(st.session_state.get("last_api_error", "Unknown error"))

    if not uploaded:
        st.warning("Upload a CSV or SQLite database to begin.")
        return

    if not final_key:
        st.warning("Please provide a Groq API Key in the sidebar or .env file.")
        st.stop()

    try:
        llm = get_llm(final_key, model_name)
    except Exception as e:
        st.error(f"Failed to initialize LLM: {str(e)}")
        st.stop()

    fname = uploaded.name.lower()
    if fname.endswith((".csv", ".tsv", ".txt", ".py")):
        db_path = convert_csv_to_db(uploaded)
    elif fname.endswith((".xlsx", ".xls")):
        db_path = convert_excel_to_db(uploaded)
    else:
        db_path = save_uploaded_db(uploaded)

    conn = connect_db(db_path)
    schema = get_schema(conn)

    if not schema:
        st.error("No tables found in this database.")
        return

    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.subheader("📚 Table & Schema")
    st.info(f"Target Table: `{list(schema.keys())[0]}`")
    
    with st.expander("👀 Raw Data Preview (First 5 Rows)"):
        try:
            df_preview = pd.read_sql_query(f"SELECT * FROM {list(schema.keys())[0]} LIMIT 5", conn)
            st.dataframe(df_preview, width="stretch")
        except Exception:
            st.warning("Could not load preview.")

    st.code(schema_to_text(schema))
    st.markdown('</div>', unsafe_allow_html=True)

    if "history" not in st.session_state:
        st.session_state.history = []

    # Chat Area
    chat_container = st.container()
    
    with chat_container:
        for msg in st.session_state.history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    question = st.chat_input("Ask DataGenie about your data...")

    if question:
        st.session_state.history.append({"role": "user", "content": question})

        with st.chat_message("assistant"):
            with st.spinner("🧠 DataGenie is thinking..."):
                plan = ask_llm_for_sql(llm, question, schema_to_text(schema))

            if plan["thinking"]:
                st.caption(f"🧠 {plan['thinking']}")

            if not plan["sql"]:
                st.error("No SQL could be generated.")
                return

            with st.expander("Generated SQL"):
                st.code(plan["sql"], "sql")

            result = run_sql(conn, plan["sql"])

            if isinstance(result, pd.DataFrame):
                st.dataframe(result, width="stretch")
            else:
                st.error(result)

            answer = explain_result(llm, question, plan["sql"], result)
            st.markdown(answer)

            for i, f in enumerate(plan["followups"]):
                if st.button(f, key=f"followup_{i}_{hash(f)}"):
                    st.session_state.history.append(
                        {"role": "user", "content": f}
                    )
                    st.rerun()

        st.session_state.history.append(
            {"role": "assistant", "content": answer}
        )

if __name__ == "__main__":
    main()
