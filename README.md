# AI RAG Streamlit (OpenAI + FAISS + SQLite)

A Streamlit app that combines an **edgy stock-market persona chatbot**, **RAG over one uploaded file**,
**structured user data capture** (name, email, income) and **external delivery** (Email or Google Sheets).

## Quickstart
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill OPENAI_API_KEY and SMTP creds
streamlit run app.py
```

## Features
- OpenAI Chat with a market-pro persona (education only; not advice).
- Upload `.txt/.pdf/.docx` as a knowledge base; FAISS vector search.
- Natural intake of name/email/income; persisted to SQLite.
- Export table to CSV/JSON.
- Send recent record via SMTP or Google Sheets webhook.
