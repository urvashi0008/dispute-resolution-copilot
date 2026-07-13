"""
streamlit_app.py
-----------------
Dispute Resolution Copilot -- the deployable Streamlit app.

Two tabs:
  1. MIS Dashboard   -- SQL-backed structured analytics (volume, merchant risk,
                        aging, escalation rate, sentiment-driven priority queue).
  2. Copilot (RAG)   -- chat interface where an agent asks about a case and
                        gets a grounded, cited answer pulled from the policy
                        doc + past resolved cases.

Run locally with:  streamlit run app/streamlit_app.py
"""

import sys
import os
import streamlit as st
import pandas as pd
import plotly.express as px

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from mis_queries import (
    get_connection, dispute_volume_by_category, merchant_risk_ranking,
    aging_analysis, escalation_rate_by_category, priority_queue,
)
from rag_pipeline import build_vector_store, generate_answer
from llm_client import get_llm_call

st.set_page_config(page_title="Dispute Resolution Copilot", layout="wide")

st.title("Dispute Resolution Copilot")
st.caption(
    "MIS dashboard + RAG-grounded assistant for dispute/risk case handling. "
    "Synthetic demo data -- not real transaction data."
)

tab1, tab2 = st.tabs(["MIS Dashboard", "Copilot (RAG Chat)"])

# ---------------------------------------------------------------------------
# TAB 1: MIS Dashboard
# ---------------------------------------------------------------------------
with tab1:
    conn = get_connection()

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Dispute Volume by Category")
        vol_df = dispute_volume_by_category(conn)
        fig = px.bar(vol_df, x="category", y="dispute_count", color="category",
                     labels={"dispute_count": "Number of Disputes"})
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Escalation Rate by Category")
        esc_df = escalation_rate_by_category(conn)
        fig2 = px.bar(esc_df, x="category", y="escalation_rate_pct", color="category",
                      labels={"escalation_rate_pct": "Escalation Rate (%)"})
        st.plotly_chart(fig2, use_container_width=True)

    col3, col4 = st.columns(2)

    with col3:
        st.subheader("Merchant Risk Ranking")
        merch_df = merchant_risk_ranking(conn)
        st.dataframe(merch_df, use_container_width=True, hide_index=True)

    with col4:
        st.subheader("Aging Analysis (Open/Under Review/Escalated)")
        aging_df = aging_analysis(conn)
        fig3 = px.pie(aging_df, names="aging_bucket", values="case_count")
        st.plotly_chart(fig3, use_container_width=True)

    st.subheader("Priority Queue (Sentiment + Amount + Aging)")
    st.caption(
        "Ranked worklist: negative-sentiment complaints, higher amounts, and "
        "longer-pending cases surface first -- per the policy doc's Section 3 guidance."
    )
    pq_df = priority_queue(conn, top_n=15)
    st.dataframe(pq_df, use_container_width=True, hide_index=True)

# ---------------------------------------------------------------------------
# TAB 2: RAG Copilot
# ---------------------------------------------------------------------------
with tab2:
    st.subheader("Ask about a dispute case")
    st.caption(
        "Answers are grounded in the policy doc and past resolved cases only -- "
        "not the model's general knowledge. Sources are cited below each answer."
    )

    llm_call = get_llm_call()
    if llm_call is None:
        st.info(
            "No LLM API key configured (GROQ_API_KEY env var not set). "
            "Showing retrieved context directly instead of a generated answer. "
            "See README for how to add a free Groq API key.",
            icon="ℹ️",
        )

    if "vector_store" not in st.session_state:
        with st.spinner("Loading knowledge base (policy doc + past cases)..."):
            st.session_state.vector_store = build_vector_store()

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for entry in st.session_state.chat_history:
        with st.chat_message(entry["role"]):
            st.markdown(entry["content"])

    query = st.chat_input("e.g. Customer disputes a $340 hotel charge, merchant appears shut down")
    if query:
        st.session_state.chat_history.append({"role": "user", "content": query})
        with st.chat_message("user"):
            st.markdown(query)

        with st.chat_message("assistant"):
            with st.spinner("Retrieving relevant policy + case context..."):
                result = generate_answer(query, st.session_state.vector_store, k=4, llm_call=llm_call)

            st.markdown(result["answer"])

            with st.expander("Sources retrieved for this answer"):
                for i, s in enumerate(result["sources"], start=1):
                    st.markdown(f"**Source {i}: {s['title']}** (source file: `{s['source']}`)")
                    st.caption(s["text"][:300] + ("..." if len(s["text"]) > 300 else ""))

        st.session_state.chat_history.append({"role": "assistant", "content": result["answer"]})
