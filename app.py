from __future__ import annotations

import streamlit as st

from src.analytics import (
    connect,
    get_companies,
    get_cost_categories,
    get_workflows,
)

st.set_page_config(page_title="US AI Cost Intelligence", layout="wide")

st.title("US AI Cost Intelligence - MVP")
st.write(
    "Research platform for AI adoption, workflows, providers, "
    "consumption and expenditure. Actual and estimated costs are "
    "always kept separate. Unknown values are NULL, not zero."
)

try:
    con = connect()
    companies = get_companies(con)
    workflows = get_workflows(con)
    cats = get_cost_categories(con)
    con.close()
except Exception as e:
    st.error(f"Cannot open database. Run: python -m src.init_db --seed-companies. Details: {e}")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Companies", len(companies))
c2.metric("Workflows W01-W14", len(workflows))
c3.metric("Cost categories C01-C18", len(cats))

st.info("Use the Pages menu on the left: Industry Overview, Company Analysis, Workflow Analysis, Cost Consumption, Model Pricing, Research Evidence.")
st.write("Run with: ./.venv/bin/python -m streamlit run app.py")
