from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.analytics import companies_by_industry, connect, facts_by_evidence

st.title("1. Industry Overview")
con = connect()

ind = st.sidebar.selectbox("Industry filter", ["All"] + [
    "Technology / SaaS", "Financial services", "Healthcare",
    "Retail / E-commerce", "Logistics / Manufacturing"
])

df = companies_by_industry(con)
if ind != "All":
    df = df[df["industry"] == ind]

st.subheader("Candidate companies")
st.caption("Candidate profiles imported from the workbook. These counts are not completed research.")
st.dataframe(df, use_container_width=True)
if not df.empty:
    fig = px.bar(df, x="industry", y="n_companies", title="Candidate companies by industry")
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Actual vs estimated cost coverage")
ev = facts_by_evidence(con)
st.dataframe(ev, use_container_width=True)
if ev.empty:
    st.warning("No consumption facts yet. This is expected in Milestone 3 seed. Costs will appear here once research facts are ingested.")
con.close()