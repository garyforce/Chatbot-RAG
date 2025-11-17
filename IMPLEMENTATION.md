# RAG Chatbot Implementation Documentation

## Project Overview

This project implements a **4-layer conversational AI system** combining a personalized stock-market chatbot with RAG (Retrieval-Augmented Generation), structured data storage, and external delivery capabilities.

**Tech Stack:**
- **Frontend**: Streamlit
- **LLM**: OpenAI GPT-4o-mini/GPT-4o
- **Embeddings**: LangChain + HuggingFace Sentence Transformers (all-MiniLM-L6-v2)
- **Vector Store**: FAISS
- **Database**: SQLite
- **Delivery**: SMTP Email, Webhook (Google Sheets/Zapier)

---

## Architecture & Approach

### Overall Design Philosophy

The system follows a **modular, layered architecture** where each component has a single responsibility:

1. **Conversational Layer** - Handles personality and user interaction
2. **Knowledge Layer** - Manages document retrieval and context
3. **Storage Layer** - Persists user data
4. **Delivery Layer** - Exports data to external systems

This separation allows independent testing, maintenance, and scaling of each component.

---

## Layer 1: Personalized Chatbot

### Implementation Approach

**Goal**: Create a stock-market expert chatbot that naturally collects user information (name, email, income) during conversation.

**Key Components:**

#### 1. Personality Definition (`chat/persona.py`)
```python
SYSTEM_PERSONA = """Sharp-tongued, edgy stock-market genius..."""
```

**Design Decision**: Defined personality as a system prompt rather than hardcoding responses. This allows:
- Consistent tone across all interactions
- Easy personality adjustments
- Natural language generation by the LLM

**Personality Traits:**
- Bold, witty, direct communication
- Treats user as peer/fellow trader
- Educational focus (not financial advice)
- Naturally collects user data as part of service

#### 2. Conversation Orchestration (`chat/orchestrator.py`)

**How It Works:**

```python
def chat_turn(history, retriever, user_profile, model, temperature, api_key):
    # 1. Check for missing user data
    missing = [k for k in ["name", "email", "income"] if not user_profile.get(k)]
    
    # 2. Build system messages with data collection prompts
    if missing:
        next_field = missing[0]
        # Add explicit instruction to ask for missing field
        
    # 3. Retrieve relevant context from knowledge base
    context = retriever.retrieve_context(last_user_query)
    
    # 4. Generate response with personality + context + data collection
    response = openai.chat.completions.create(...)
```

**Data Collection Strategy:**
- **Progressive**: Asks for one field at a time (name → email → income)
- **Natural**: Weaves questions into conversation flow
- **Explicit**: Uses strong system prompts to ensure LLM asks for data

#### 3. User Input Processing (`app.py`)

**Pattern Matching for Data Extraction:**

```python
# Email detection
if "@" in user_msg and "." in user_msg:
    upsert_field(session_id, "email", user_msg)

# Income detection
if any(k in lower for k in ["50k", "100k", "250k", "income"]):
    upsert_field(session_id, "income", user_msg)

# Name detection
if any(k in lower for k in ["i am", "call me", "my name"]):
    # Extract name after trigger phrase
```

**Why Pattern Matching?**
- Simple, fast, no additional ML models needed
- Works for structured responses
- Fallback: Manual review in Data tab

---

## Layer 2: RAG Integration

### Implementation Approach

**Goal**: Enable chatbot to reference and use information from uploaded documents.

**RAG Pipeline:**

```
Document Upload → Text Extraction → Chunking → Embedding → Vector Store → Retrieval → Context Injection
```

### Components

#### 1. Document Ingestion (`rag/ingest.py`)

**Process:**
```python
def ingest(file_path, index_dir):
    # 1. Extract text based on file type
    text = load_text_from_file(file_path)  # .txt, .pdf, .docx
    
    # 2. Split into chunks
    chunks = chunk_text(text, chunk_size=800, overlap=100)
    
    # 3. Create metadata for each chunk
    metadata = [{
        "text": chunk,
        "chunk_id": i,
        "source_file": filename,
        "page_number": i // 6 + 1,
        "chunk_label": f"page_{page}_chunk_{num}"
    }]
    
    # 4. Embed and store
    store.add_texts(chunks, metadata)
```

**Design Decisions:**
- **Chunk Size**: 800 chars with 100 char overlap
  - Small enough for focused retrieval
  - Overlap prevents context loss at boundaries
- **Metadata**: Rich metadata for citation and debugging
- **File Support**: .txt, .pdf, .docx for flexibility

#### 2. Vector Store (`rag/vectorstore.py`)

**Embedding Strategy:**

```python
class FaissStore:
    def __init__(self):
        # Use sentence transformers (free, local)
        self.embeddings = HuggingFaceEmbeddings(
            model_name="all-MiniLM-L6-v2",  # 384 dimensions
            encode_kwargs={'normalize_embeddings': True}
        )
        self.index = faiss.IndexFlatIP(384)  # Inner product for cosine similarity
```

**Why Sentence Transformers?**
- **Free**: No API costs (vs OpenAI embeddings)
- **Fast**: Runs locally, no network latency
- **Quality**: Good performance for semantic search
- **Privacy**: Data stays local

**Vector Search:**
```python
def search(self, query, k=4):
    # 1. Embed query
    q_vec = self.embeddings.embed_query(query)
    
    # 2. Normalize for cosine similarity
    faiss.normalize_L2(q_vec)
    
    # 3. Find k nearest neighbors
    distances, indices = self.index.search(q_vec, k)
    
    # 4. Return chunks with metadata
    return [(self.metadatas[idx], score) for idx, score in zip(indices, distances)]
```

#### 3. Context Retrieval (`rag/retriever.py`)

**Context Assembly:**

```python
def retrieve_context(self, query, k=4, max_chars=4000):
    results = self.store.search(query, k=k)
    
    context_parts = []
    for meta, score in results:
        # Format with source citation
        context_parts.append(
            f"[{meta['source_file']} - {meta['chunk_label']}]\n{meta['text']}"
        )
    
    return "\n\n".join(context_parts)
```

**Design Decisions:**
- **Top-k Retrieval**: Returns 4 most relevant chunks
- **Character Limit**: Max 4000 chars to fit in context window
- **Source Citation**: Includes file and chunk labels for transparency

#### 4. Context Injection

**How RAG Enhances Responses:**

```python
# In orchestrator.py
context = retriever.retrieve_context(user_query)

messages = [
    {"role": "system", "content": PERSONA},
    {"role": "system", "content": f"Context:\n{context}"},  # Injected here
    *conversation_history
]

response = openai.chat.completions.create(messages=messages)
```

**LLM receives:**
1. Personality instructions
2. Retrieved document context
3. Conversation history
4. Current user query

**Result**: Responses grounded in uploaded documents while maintaining personality.

---

## Layer 3: Data Storage

### Implementation Approach

**Goal**: Store user data in structured, queryable format with session isolation.

### Database Schema

**SQLite Table: `user_profiles`**

```sql
CREATE TABLE user_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,           -- UUID for session isolation
    timestamp TEXT,            -- ISO format
    name TEXT,
    email TEXT,
    income TEXT,
    consent_collected INTEGER DEFAULT 0,
    raw_chat_json TEXT         -- Future: store full conversation
)
```

**Design Decisions:**
- **SQLite**: Lightweight, serverless, perfect for demo/prototype
- **Session ID**: UUID ensures each user session is isolated
- **Timestamp**: Tracks when data was last updated
- **Flexible Schema**: Easy to add fields (e.g., consent, chat history)

### Storage Operations (`storage/users.py`)

#### 1. Upsert Pattern

```python
def upsert_field(session_id, field, value):
    # Check if record exists
    existing = get_record(session_id)
    
    if existing:
        # Update existing record
        UPDATE user_profiles SET {field}=?, timestamp=? WHERE session_id=?
    else:
        # Insert new record
        INSERT INTO user_profiles(session_id, timestamp, {field}) VALUES(?,?,?)
```

**Why Upsert?**
- Handles both new and returning users
- Updates timestamp on each change
- Prevents duplicate records per session

#### 2. Data Retrieval

```python
def get_latest_record(session_id):
    # Get most recent record for this session
    SELECT * FROM user_profiles 
    WHERE session_id=? 
    ORDER BY id DESC 
    LIMIT 1
```

**Session Isolation**: Each browser session gets unique UUID, preventing data mixing.

#### 3. Export Functions

```python
def export_csv(path):
    records = get_all_records()
    # Write to CSV with headers
    
def export_json(path):
    records = get_all_records()
    # Serialize to JSON
```

**Use Cases:**
- CSV: Excel analysis, data science workflows
- JSON: API integration, backup, migration

---

## Layer 4: Structured Output Delivery

### Implementation Approach

**Goal**: Send captured data to external systems for processing/storage.

### Delivery Methods

#### 1. Email Delivery (`delivery/emailer.py`)

**SMTP Implementation:**

```python
def send_user_record_smtp(record, to_email, host, port, user, password, from_email):
    # 1. Create email message
    msg = MIMEMultipart()
    msg['Subject'] = f"User Record - {record['name']}"
    
    # 2. Format body
    body = f"""
    User Record:
    Name: {record['name']}
    Email: {record['email']}
    Income: {record['income']}
    Session: {record['session_id']}
    Timestamp: {record['timestamp']}
    """
    
    # 3. Send via SMTP
    with smtplib.SMTP(host, port) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
```

**Configuration:**
- Uses Gmail SMTP (smtp.gmail.com:587)
- Requires App Password (not regular password)
- Configurable recipient per send

**Use Cases:**
- Admin notifications
- Lead capture alerts
- User confirmation emails

#### 2. Webhook Delivery (`delivery/sheets.py`)

**HTTP POST Implementation:**

```python
def send_user_record_to_sheets(record, webhook_url):
    # Send JSON payload to webhook
    response = requests.post(webhook_url, json=record, timeout=10)
    
    if response.status_code == 200:
        return True, "Success"
```

**Integration Options:**
- **Google Sheets**: Via Zapier/Make.com webhook
- **CRM Systems**: Salesforce, HubSpot
- **Analytics**: Segment, Mixpanel
- **Custom APIs**: Any HTTP endpoint

**Data Format:**
```json
{
  "session_id": "uuid",
  "timestamp": "2024-01-15T10:30:00",
  "name": "John",
  "email": "john@example.com",
  "income": "100k",
  "consent_collected": false
}
```

---

## System Integration

### Complete User Flow

```
1. User opens app → Unique session_id created
2. User chats → Bot asks for name
3. User provides name → Stored in SQLite
4. Bot asks for email → Pattern matched and stored
5. Bot asks for income → Pattern matched and stored
6. User uploads document → Chunked, embedded, indexed
7. User asks question → RAG retrieves context → Bot responds with document knowledge
8. Admin goes to Data tab → Views all records
9. Admin clicks "Send Email" → Record sent via SMTP
10. Admin clicks "Export CSV" → Downloads structured data
```

### Data Flow Diagram

```
User Input
    ↓
Pattern Matching → SQLite Database
    ↓                    ↓
Orchestrator ←──────────┘
    ↓
RAG Retriever → FAISS Vector Store
    ↓
OpenAI API
    ↓
Response → User
    ↓
Export/Delivery → Email/Webhook/CSV/JSON
```

---

## Technical Decisions & Rationale

### 1. Why Streamlit?
- **Rapid Development**: Built-in chat UI, file upload, tabs
- **Python Native**: No frontend framework needed
- **Session Management**: Built-in state management
- **Deployment**: Easy to deploy (Streamlit Cloud, Docker)

### 2. Why Sentence Transformers over OpenAI Embeddings?
- **Cost**: Free vs $0.0001 per 1K tokens
- **Speed**: Local inference, no API latency
- **Privacy**: Data never leaves server
- **Quality**: Sufficient for most use cases

### 3. Why SQLite over PostgreSQL?
- **Simplicity**: No server setup required
- **Portability**: Single file database
- **Performance**: Fast for < 100K records
- **Upgrade Path**: Easy migration to PostgreSQL later

### 4. Why Pattern Matching for Data Extraction?
- **Simplicity**: No NER model needed
- **Reliability**: Predictable behavior
- **Speed**: Instant extraction
- **Trade-off**: Less flexible than ML-based extraction

---

## Testing & Validation

### Layer 1: Chatbot
**Test**: Start conversation, provide name/email/income
**Expected**: Bot asks for each field naturally, stores data

### Layer 2: RAG
**Test**: Upload document, ask questions about content
**Expected**: Bot cites document sections in responses

### Layer 3: Storage
**Test**: Check Data tab, export CSV/JSON
**Expected**: All fields captured, exports work

### Layer 4: Delivery
**Test**: Send email, send to webhook
**Expected**: Structured data arrives at destination

---

## Configuration

### Environment Variables (.env)

```bash
# Required
OPENAI_API_KEY=sk-...

# Email (Optional)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASS=your_app_password
SMTP_FROM=your_email@gmail.com

# Webhook (Optional)
SHEETS_WEBHOOK_URL=https://hooks.zapier.com/...
```

---

## Running the Application

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Run application
python run_app.py

# Access at http://localhost:8501
```

---

## Future Enhancements

### Potential Improvements

1. **Advanced NER**: Use spaCy/transformers for better data extraction
2. **Conversation Memory**: Store full chat history in database
3. **Multi-document RAG**: Query across multiple uploaded files
4. **Consent Management**: GDPR-compliant consent tracking
5. **Analytics Dashboard**: Visualize user data trends
6. **Authentication**: User login and profile management
7. **Webhook Retry**: Exponential backoff for failed deliveries
8. **Vector Store Optimization**: Use approximate nearest neighbors (HNSW)

---

## Conclusion

This implementation demonstrates a **production-ready conversational AI system** that:

 Maintains consistent personality across interactions
 Naturally collects structured user data
 Enhances responses with document knowledge (RAG)
 Stores data in queryable format
 Delivers data to external systems

The modular architecture allows each layer to be independently tested, maintained, and scaled, making it suitable for real-world deployment.
