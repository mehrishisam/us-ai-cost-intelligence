from __future__ import annotations

import streamlit as st

from src.analytics import connect, get_pricing

st.title("5. Model Pricing")
con = connect()
df = get_pricing(con)
con.close()

st.write("Pricing history uses effective_start / effective_end. Old rows are never overwritten.")
if df.empty:
    st.info("No pricing rows yet. Add them via CSV ingestion in Milestone 4.")
else:
    st.sidebar.text_input("Provider filter", "")
    st.dataframe(df, use_container_width=True)
    