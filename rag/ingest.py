import os, io, chardet
from typing import Tuple, List
from docx import Document
from pypdf import PdfReader
from rag.splitter import chunk_text
from rag.vectorstore import FaissStore
from datetime import datetime

def read_txt(fp: str) -> str:
    with open(fp, 'rb') as f:
        raw = f.read()
    enc = chardet.detect(raw).get('encoding') or 'utf-8'
    return raw.decode(enc, errors='ignore')

def read_docx(fp: str) -> str:
    doc = Document(fp)
    return "\n".join(p.text for p in doc.paragraphs)

# def read_pdf(fp: str) -> str:
#     reader = PdfReader(fp, strict=False)
#     texts = []
#     for page in reader.pages:
#         texts.append(page.extract_text() or "")
#     return "\n".join(texts)
def read_pdf(fp: str) -> str:
    import warnings, logging
    warnings.filterwarnings("ignore")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    
    try:
        reader = PdfReader(fp, strict=False)
        texts = []
        for page in reader.pages:
            try:
                texts.append(page.extract_text() or "")
            except:
                texts.append("")
        return "\n".join(texts)
    except Exception:
        return ""


def load_text_from_file(fp: str) -> str:
    ext = os.path.splitext(fp)[1].lower()
    if ext == '.txt':
        return read_txt(fp)
    if ext == '.docx':
        return read_docx(fp)
    if ext == '.pdf':
        return read_pdf(fp)
    raise ValueError(f"Unsupported file type: {ext}")

# def ingest(fp: str, index_dir: str, api_key: str) -> int:
#     text = load_text_from_file(fp)
#     chunks = chunk_text(text, chunk_size=1800, overlap=200)
#     store = FaissStore(index_dir, api_key=api_key)
#     # reset by re-initializing the index directory (overwrite files)
#     import shutil, os
#     if os.path.exists(index_dir):
#         for name in os.listdir(index_dir):
#             os.remove(os.path.join(index_dir, name))
#     store = FaissStore(index_dir, api_key=api_key)
#     store.add_texts(chunks)
#     return len(chunks)


def ingest(fp: str, index_dir: str, api_key: str = None) -> int:
    filename = os.path.basename(fp)
    text = load_text_from_file(fp)
    
    if not text or len(text.strip()) < 10:
        raise ValueError(f"No readable text found in {filename}")
    
    chunks = chunk_text(text, chunk_size=800, overlap=100)
    if not chunks:
        raise ValueError("No chunks generated from text")
    
    metadata = []
    for i, chunk in enumerate(chunks):
        page_num = i // 6 + 1
        chunk_num = i % 6 + 1
        metadata.append({
            "text": chunk,
            "chunk_id": i,
            "source_file": filename,
            "page_number": page_num,
            "section": f"Section {i // 10 + 1}",
            "chunk_label": f"page_{page_num}_chunk_{chunk_num}",
            "timestamp": datetime.now().isoformat(),
            "chunk_size": len(chunk)
        })
    
    # Clean index directory safely
    import shutil
    if os.path.exists(index_dir):
        shutil.rmtree(index_dir)
    os.makedirs(index_dir, exist_ok=True)
    
    store = FaissStore(index_dir)
    store.add_texts(chunks, metadata)
    return len(chunks)