from rag.vectorstore import FaissStore

class Retriever:
    def __init__(self, store: FaissStore):
        self.store = store
    
    def retrieve_context(self, query: str, k: int = 4, max_chars: int = 4000) -> str:
        results = self.store.search(query, k=k)
        context_parts = []
        total_chars = 0
        for meta, score in results:
            text = meta.get("text", "")
            if total_chars + len(text) > max_chars:
                break
            context_parts.append(f"[{meta.get('source_file', 'unknown')} - {meta.get('chunk_label', '')}]\n{text}")
            total_chars += len(text)
        return "\n\n".join(context_parts)
