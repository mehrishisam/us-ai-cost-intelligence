from __future__ import annotations

import streamlit as st

from src.analytics import connect, get_evidence, get_facts, get_workflows

st.title("3. Workflow Analysis")
con = connect()
wf = get_workflows(con)
ev = get_evidence(con)
facts = get_facts(con)

wid = st.sidebar.selectbox("Workflow", ["All"] + wf["workflow_id"].tolist() if not wf.empty else ["All"])
if wid != "All":
    st.write(wf[wf["workflow_id"] == wid].to_dict(orient="records"))
    if not ev.empty:
        st.subheader("Evidence coverage")
        st.dataframe(ev[ev["workflow_id"] == wid], use_container_width=True)
    if not facts.empty:
        st.subheader("Consumption")
        st.dataframe(facts[facts["workflow_id"] == wid], use_container_width=True)
else:
    st.subheader("Workflow catalog W01-W14")
    st.dataframe(wf, use_container_width=True)
    st.subheader("Evidence count by workflow")
    if ev.empty:
        st.info("No adoption evidence yet.")
    else:
        st.dataframe(ev.groupby("workflow_id").size().reset_index(name="n_evidence"), use_container_width=True)
con.close()
