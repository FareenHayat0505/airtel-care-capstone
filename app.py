import json
from pathlib import Path

import streamlit as st

from guards import guard
from mock_llm import FALLBACK, REFUSAL
from rag import load_articles, chunk_articles, embed_chunks, answer_question


ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"


@st.cache_resource
def load_rag_resources():
    with open(OUTPUTS / "rag_choice.json") as file:
        choice = json.load(file)

    articles = load_articles()
    chunks = chunk_articles(articles, choice["strategy"])
    embeddings = embed_chunks(chunks)

    return choice, chunks, embeddings


st.title("Airtel Care Desk")

if "history" not in st.session_state:
    st.session_state.history = []

with st.form("question_form", clear_on_submit=True):
     question = st.text_input("Ask the care desk", key="question")
     submitted = st.form_submit_button("Ask", key="ask")

if submitted:
    decision = guard(question)

    if decision != "allow":
        outcome = f"Blocked: {decision}"
        st.warning(outcome)

    else:
        choice, chunks, embeddings = load_rag_resources()

        answer = answer_question(
            question,
            chunks,
            embeddings,
            choice["k"],
            choice["threshold"]
        )

        if answer in (FALLBACK, REFUSAL):
            outcome = answer
            st.error(answer)
        else:
            outcome = answer
            st.success(answer)

    st.session_state.history.append({
        "question": question,
        "outcome": outcome
    })


st.sidebar.title("Conversation History")

for item in st.session_state.history:
    st.sidebar.markdown(f"**Question:** {item['question']}")
    st.sidebar.markdown(f"**Outcome:** {item['outcome']}")
    st.sidebar.divider()
