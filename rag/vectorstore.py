import os
import faiss
import numpy as np
from typing import List, Tuple, Dict, Any
from datetime import datetime

class FaissStore:
    def __init__(self, dirpath: str, api_key: str = None):
        self.dir = dirpath
        os.makedirs(self.dir, exist_ok=True)
        self.index_path = os.path.join(self.dir, "index.faiss")
        self.meta_path = os.path.join(self.dir, "meta.npy")
        self.emb_dim = 384
        self.index = faiss.IndexFlatIP(self.emb_dim)
        self.metadatas: List[Dict[str, Any]] = []
        self._embeddings = None

        if os.path.exists(self.index_path) and os.path.exists(self.meta_path):
            self.index = faiss.read_index(self.index_path)
            self.metadatas = np.load(self.meta_path, allow_pickle=True).tolist()

    @property
    def embeddings(self):
        if self._embeddings is None:
            os.environ['TOKENIZERS_PARALLELISM'] = 'false'
            from langchain_huggingface import HuggingFaceEmbeddings
            self._embeddings = HuggingFaceEmbeddings(
                model_name="all-MiniLM-L6-v2",
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True}
            )
        return self._embeddings

    def _embed(self, texts: List[str]) -> np.ndarray:
        vecs = self.embeddings.embed_documents(texts)
        vecs = np.array(vecs, dtype="float32")
        faiss.normalize_L2(vecs)
        return vecs

    def add_texts(self, chunks: List[str], metadata: List[Dict[str, Any]] = None):
        if not chunks:
            return
        vecs = self._embed(chunks)
        self.index.add(vecs)
        
        if metadata:
            self.metadatas.extend(metadata)
        else:
            for i, chunk in enumerate(chunks):
                self.metadatas.append({
                    "text": chunk,
                    "chunk_id": len(self.metadatas) + i,
                    "timestamp": datetime.now().isoformat()
                })
        
        faiss.write_index(self.index, self.index_path)
        np.save(self.meta_path, np.array(self.metadatas, dtype=object))
    
    def search(self, query: str, k: int = 4) -> List[Tuple[Dict[str, Any], float]]:
        if len(self.metadatas) == 0:
            return []
        q_vec = self.embeddings.embed_query(query)
        q = np.array([q_vec], dtype="float32")
        faiss.normalize_L2(q)
        D, I = self.index.search(q, k)
        results = []
        for idx, score in zip(I[0], D[0]):
            if idx == -1:
                continue
            results.append((self.metadatas[idx], float(score)))
        return results
