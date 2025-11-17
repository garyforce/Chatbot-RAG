import streamlit as st
import os, uuid, datetime
from utils.settings import load_settings
from utils.logging import get_logger
from storage.users import upsert_field, get_all_records, get_latest_record, export_csv, export_json
from rag.ingest import ingest
from rag.vectorstore import FaissStore
from rag.retriever import Retriever
from chat.orchestrator import chat_turn

from delivery.emailer import send_user_record_smtp
from delivery.sheets import send_user_record_to_sheets

logger = get_logger("app")
st.set_page_config(page_title="AI Market Pro – RAG", layout="wide")

settings = load_settings()

# Session state
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "history" not in st.session_state:
    st.session_state.history = [{"role": "assistant", "content": "Education only. Not investment advice. I'm your market pro—shoot."}]

st.sidebar.header("Controls")
uploaded = st.sidebar.file_uploader("Upload knowledge base (.txt/.pdf/.docx)", type=["txt","pdf","docx"]) 
model = st.sidebar.selectbox("Model", ["gpt-4o-mini", "gpt-4o"], index=0)
temperature = st.sidebar.slider("Temperature", 0.0, 1.5, 0.4, 0.1)

kb_status = st.sidebar.empty()
rebuild_btn = st.sidebar.button("Rebuild vector index", width="stretch")

DATA_DIR = os.path.join("data")
KB_DIR = os.path.join(DATA_DIR, "kb")
INDEX_DIR = os.path.join(DATA_DIR, "faiss_index")
os.makedirs(KB_DIR, exist_ok=True)
os.makedirs(INDEX_DIR, exist_ok=True)

# Save uploaded file and (re)ingest
if uploaded is not None:
    kb_path = os.path.join(KB_DIR, uploaded.name)
    with open(kb_path, "wb") as f:
        f.write(uploaded.getbuffer())
    
    with st.spinner("Processing document..."):
        try:
            n_chunks = ingest(kb_path, INDEX_DIR)
            st.sidebar.success(f"KB loaded with {n_chunks} chunks.")
        except Exception as e:
            st.sidebar.error(f"Ingest failed: {e}")
            logger.error(f"Ingest error: {e}")

if rebuild_btn:
    with st.spinner("Rebuilding index..."):
        try:
            files = sorted([os.path.join(KB_DIR, f) for f in os.listdir(KB_DIR)], key=os.path.getmtime, reverse=True)
            if files:
                n_chunks = ingest(files[0], INDEX_DIR) 
                st.sidebar.success(f"Index rebuilt: {n_chunks} chunks.")
            else:
                st.sidebar.warning("No KB file found.")
        except Exception as e:
            st.sidebar.error(f"Rebuild failed: {e}")
            logger.error(f"Rebuild error: {e}")

# Create retriever if index exists
retriever = None
if os.path.exists(os.path.join(INDEX_DIR, "index.faiss")):
    try:
        store = FaissStore(INDEX_DIR)
        retriever = Retriever(store)
        kb_status.info(f"KB ready: {len(store.metadatas)} chunks")
    except Exception as e:
        kb_status.error(f"Index error: {str(e)[:100]}")
else:
    kb_status.warning("No KB indexed yet")

st.title("AI Markets")
tab_chat, tab_data, tab_delivery, tab_settings = st.tabs(["Chat", "Data", "Delivery", "Settings"])

with tab_chat:
    st.markdown(":small_orange_diamond: **Stay on markets. Education Purpose only; No investment advice.**")
    
    # Display all messages from history
    for m in st.session_state.history:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    # Handle new user input
    user_msg = st.chat_input("Type your question…")
    if user_msg:
        # Add user message to history
        st.session_state.history.append({"role": "user", "content": user_msg})
        
        # Display user message immediately
        with st.chat_message("user"):
            st.markdown(user_msg)
        
        # Extract structured fields
        import re
        
        # Extract email
        email_match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', user_msg)
        if email_match:
            upsert_field(st.session_state.session_id, "email", email_match.group())
        
        # Extract income
        income_match = re.search(r'\b(\d+k|\d+,?\d*k?|\$?\d+,?\d*)\b', user_msg, re.IGNORECASE)
        if income_match and any(k in user_msg.lower() for k in ["income", "salary", "earn", "make"]):
            upsert_field(st.session_state.session_id, "income", income_match.group())
        
        # Extract name
        lower = user_msg.lower()
        for pattern in ["my name is ", "i am ", "i'm ", "call me ", "name: ", "name is "]:
            if pattern in lower:
                idx = lower.find(pattern) + len(pattern)
                name = user_msg[idx:].split()[0].strip(",.!?")
                if name and len(name) > 1:
                    upsert_field(st.session_state.session_id, "name", name)
                    break

        # Get assistant response
        try:
            reply = chat_turn(
                history=st.session_state.history,
                retriever=retriever,
                user_profile=get_latest_record(st.session_state.session_id) or {},
                model=model,
                temperature=temperature,
                api_key=settings["openai_api_key"]
            )
        except Exception as e:
            reply = f"Error: {str(e)[:200]}"
        
        # Add assistant response to history
        st.session_state.history.append({"role": "assistant", "content": reply})
        
        # Display assistant response
        with st.chat_message("assistant"):
            st.markdown(reply)
        
        # Force rerun to update display
        st.rerun()

with tab_data:
    st.subheader("Captured User Records")
    recs = get_all_records()
    st.dataframe(recs, width="stretch")
    c1, c2 = st.columns(2)
    if c1.button("Export CSV"):
        try:
            path = export_csv(os.path.join(DATA_DIR, "records.csv"))
            st.success(f"Exported: {path}")
            with open(path,'rb') as f:
                st.download_button("Download CSV", data=f.read(), file_name="records.csv")
        except Exception as e:
            st.error(f"Export failed: {e}")
    if c2.button("Export JSON"):
        try:
            path = export_json(os.path.join(DATA_DIR, "records.json"))
            st.success(f"Exported: {path}")
            with open(path,'rb') as f:
                st.download_button("Download JSON", data=f.read(), file_name="records.json")
        except Exception as e:
            st.error(f"Export failed: {e}")

with tab_delivery:
    st.subheader("Deliver Latest Record")
    latest = get_latest_record(st.session_state.session_id)
    st.write(latest or "No record yet for this session.")
    mode = st.selectbox("Mode", ["Email", "Google Sheets Webhook"]) 
    if mode == "Email":
        to_email = st.text_input("Recipient email", value=settings.get("smtp_from") or "")
        if st.button("Send Email"):
            if not latest:
                st.error("No record to send.")
            else:
                ok, msg = send_user_record_smtp(
                    latest, to_email,
                    settings["smtp_host"], settings["smtp_port"],
                    settings["smtp_user"], settings["smtp_pass"], settings["smtp_from"]
                )
                st.success(msg) if ok else st.error(msg)
    else:
        url = st.text_input("Sheets webhook URL", value=settings.get("sheets_webhook_url") or "")
        if st.button("Send to Sheets"):
            if not latest:
                st.error("No record to send.")
            else:
                ok, msg = send_user_record_to_sheets(latest, url)
                st.success(msg) if ok else st.error(msg)

with tab_settings:
    st.caption("OpenAI key is read from environment. SMTP and Sheets values from .env.")
    st.text(f"Session: {st.session_state.session_id}")
