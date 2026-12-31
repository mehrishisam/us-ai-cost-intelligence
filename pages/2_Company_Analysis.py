from __future__ import annotations

import streamlit as st

from src.analytics import connect, get_companies, get_evidence, get_facts

st.title("2. Company Analysis")
con = connect()
companies = get_companies(con)
if companies.empty:
    st.warning("No companies found.")
    st.stop()

cid = st.sidebar.selectbox("Company", companies["company_id"].tolist())
row = companies[companies["company_id"] == cid].iloc[0]

st.subheader(f"{row['company_name']} ({cid})")
st.write(f"Industry: {row['industry']}")
st.write(f"Subindustry: {row.get('subindustry', '')}")
st.write(f"HQ: {row.get('headquarters_city', '')}, {row.get('headquarters_state', '')}, {row.get('headquarters_country', '')}")
st.write(f"Ownership: {row.get('ownership_type', '')} | Size: {row.get('company_size_segment', '')}")
st.write(f"Research status: {row.get('research_status', '')}")
st.write(f"Website: {row.get('website', '')}")

st.subheader("Adoption evidence")
ev = get_evidence(con)
ev = ev[ev["company_id"] == cid] if not ev.empty else ev
st.dataframe(ev, use_container_width=True)

st.subheader("Costs - actual and estimated kept separate")
facts = get_facts(con)
facts = facts[facts["company_id"] == cid] if not facts.empty else facts
st.dataframe(facts, use_container_width=True)
if facts.empty:
    st.info("No cost facts for this company yet. An announcement alone does not establish production usage or spend.")
con.close()
