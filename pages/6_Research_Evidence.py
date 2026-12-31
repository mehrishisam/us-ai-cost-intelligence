from __future__ import annotations

import streamlit as st

from src.analytics import connect, get_evidence, get_sources

st.title("6. Research Evidence")
con = connect()
ev = get_evidence(con)
src = get_sources(con)
con.close()

st.subheader("Adoption evidence")
st.dataframe(ev, use_container_width=True)
st.subheader("Sources")
st.dataframe(src, use_container_width=True)
if ev.empty:
    st.info("Research gap: no verified production usage yet. Announcements alone are not actual spend.")
    