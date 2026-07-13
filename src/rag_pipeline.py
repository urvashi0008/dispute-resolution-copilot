"""
rag_pipeline.py
----------------
The RAG (Retrieval-Augmented Generation) layer of the Dispute Resolution Copilot.

PIPELINE (this is the thing to be able to explain out loud):
1. CHUNK   -- split the policy doc + past-case summaries into small text pieces.
              Chunking matters because embeddings work best on focused, single-topic
              text; a whole 3-page doc embedded as one vector would blur every
              section together and retrieval would get confused about which part
              is relevant.
2. EMBED   -- turn each chunk into a vector using a local sentence-transformer
              model (all-MiniLM-L6-v2). Similar meaning -> nearby vectors.
              This runs locally, no API key, no cost.
3. STORE   -- persist the vectors in ChromaDB, a lightweight local vector database.
4. RETRIEVE -- when a query comes in, embed the query the same way, then find
              the K most similar chunks (cosine similarity) in the store.
5. GENERATE -- stuff the retrieved chunks into a prompt alongside the query and
              ask an LLM to answer *using only that context*, and to cite which
              chunk each part of the answer came from. This is what makes it RAG
              instead of just "call an LLM": the model is grounded in retrieved
              text, not relying on its own (possibly wrong/hallucinated) training
              knowledge about dispute policy.

WHY THIS MATTERS FOR A FINTECH/COMPLIANCE CONTEXT:
Because every answer can be traced back to a specific policy clause or case,
this is explainable -- an auditor or compliance reviewer can check the citation,
unlike a black-box model answering from memory. That traceability is the real
selling point of RAG over just fine-tuning or prompting a model with no context.
"""

import os
import json
import re
import chromadb
from chromadb.utils import embedding_functions

BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
DATA_DIR = os.path.join(BASE_DIR, "data")
CHROMA_DIR = os.path.join(DATA_DIR, "chroma_store")

COLLECTION_NAME = "dispute_knowledge"

# Local embedding model -- no API key needed, runs on CPU fine for this scale.
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"


# ---- 1. Chunking ----------------------------------------------------------

def chunk_markdown_by_section(md_text: str, source_name: str):
    """Splits the policy markdown by ## headers -- a natural chunk boundary
    since each section is a self-contained topic (one dispute category, or
    one rule group). This is simpler than a generic fixed-size splitter and
    works well because the source doc is already well-structured."""
    sections = re.split(r"\n(?=## )", md_text)
    chunks = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        # Use the header line as a readable chunk title
        title_match = re.match(r"##\s*(.+)", section)
        title = title_match.group(1) if title_match else source_name
        chunks.append({
            "text": section,
            "source": source_name,
            "title": title,
        })
    return chunks


def chunk_case_summaries(json_path: str):
    """Each past-case summary is already short and self-contained -- one
    summary = one chunk. No further splitting needed."""
    with open(json_path) as f:
        cases = json.load(f)
    chunks = []
    for c in cases:
        chunks.append({
            "text": c["text"],
            "source": "past_case_summaries.json",
            "title": f"Past Case {c['id']}",
        })
    return chunks


# ---- 2 & 3. Embed + store --------------------------------------------------

def build_vector_store(force_rebuild=False):
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    existing = [c.name for c in client.list_collections()]
    if COLLECTION_NAME in existing and not force_rebuild:
        return client.get_collection(
            COLLECTION_NAME,
            embedding_function=embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL_NAME),
        )

    if COLLECTION_NAME in existing:
        client.delete_collection(COLLECTION_NAME)

    embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL_NAME)
    collection = client.create_collection(COLLECTION_NAME, embedding_function=embed_fn)

    policy_path = os.path.join(DATA_DIR, "dispute_policy.md")
    cases_path = os.path.join(DATA_DIR, "past_case_summaries.json")

    with open(policy_path) as f:
        policy_text = f.read()

    all_chunks = chunk_markdown_by_section(policy_text, "dispute_policy.md")
    all_chunks += chunk_case_summaries(cases_path)

    collection.add(
        documents=[c["text"] for c in all_chunks],
        metadatas=[{"source": c["source"], "title": c["title"]} for c in all_chunks],
        ids=[f"chunk_{i}" for i in range(len(all_chunks))],
    )
    return collection


# ---- 4. Retrieve -----------------------------------------------------------

def retrieve(collection, query: str, k: int = 4):
    results = collection.query(query_texts=[query], n_results=k)
    retrieved = []
    for doc, meta, dist in zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    ):
        retrieved.append({"text": doc, "source": meta["source"], "title": meta["title"], "distance": dist})
    return retrieved


# ---- 5. Generate (grounded, with citations) --------------------------------

def build_grounded_prompt(query: str, retrieved_chunks: list):
    context_blocks = []
    for i, chunk in enumerate(retrieved_chunks, start=1):
        context_blocks.append(f"[Source {i}: {chunk['title']}]\n{chunk['text']}")
    context_text = "\n\n".join(context_blocks)

    prompt = f"""You are a dispute-resolution assistant for a card issuer's support team.
Answer the agent's question using ONLY the context below. Do not use outside
knowledge. If the context doesn't contain enough information, say so explicitly.
After your answer, list which Source numbers you used.

CONTEXT:
{context_text}

AGENT QUESTION:
{query}

ANSWER (cite Source numbers inline like [Source 1]):"""
    return prompt


def generate_answer(query: str, collection, k: int = 4, llm_call=None):
    """
    llm_call: a function(prompt: str) -> str, injected so this module has no
    hard dependency on a specific LLM provider. If None, falls back to a
    simple extractive summary of the retrieved chunks (still cited, still
    useful, just not a fluent generated sentence) -- this means the RAG
    retrieval half of the demo works even with zero API keys configured.
    """
    retrieved = retrieve(collection, query, k=k)
    prompt = build_grounded_prompt(query, retrieved)

    if llm_call is not None:
        answer = llm_call(prompt)
    else:
        # Fallback: extractive mode, no LLM required.
        lines = [f"(No LLM configured -- showing retrieved context directly.)\n"]
        for i, chunk in enumerate(retrieved, start=1):
            lines.append(f"[Source {i}: {chunk['title']}]\n{chunk['text']}\n")
        answer = "\n".join(lines)

    return {"answer": answer, "sources": retrieved, "prompt": prompt}


if __name__ == "__main__":
    print("Building vector store (embedding policy doc + case summaries)...")
    collection = build_vector_store(force_rebuild=True)
    print(f"Vector store ready with {collection.count()} chunks.\n")

    test_query = "Customer disputes a $340 hotel charge, merchant appears to have shut down"
    print(f"Test query: {test_query}\n")
    result = generate_answer(test_query, collection, k=3)
    print("Retrieved sources:")
    for s in result["sources"]:
        print(f"  - {s['title']} (source: {s['source']}, distance: {s['distance']:.3f})")
    print("\n--- Fallback (extractive) answer preview ---")
    print(result["answer"][:600])
