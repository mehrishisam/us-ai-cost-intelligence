from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.analytics import connect, get_facts
from src.cost_engine import illustrative_worked_example

st.title("4. Cost Consumption")
st.sidebar.selectbox("Evidence type", ["All", "ACTUAL", "BENCHMARK", "ESTIMATED", "ILLUSTRATIVE"])
st.sidebar.selectbox("Scenario", ["All", "LOW", "BASE", "HIGH"])

con = connect()
facts = get_facts(con)
con.close()

st.subheader("Recorded facts")
st.dataframe(facts, use_container_width=True)
if not facts.empty and "cost_amount" in facts.columns:
    by_ev = facts.groupby("evidence_type", dropna=False)["cost_amount"].sum().reset_index()
    fig = px.bar(by_ev, x="evidence_type", y="cost_amount", title="Cost by evidence type - do not sum into one total")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Illustrative synthetic example - NOT real spend")
ex = illustrative_worked_example()
st.write(f"Requests: {ex['volumes']['requests']:,.0f}")
st.write(f"Input tokens: {ex['volumes']['input_tokens_total']:,.0f}")
st.write(f"Output tokens: {ex['volumes']['output_tokens_total']:,.0f}")
st.write(f"ILLUSTRATIVE total: ${ex['cost']['total']:,.2f} (expected $7,920.00)")
