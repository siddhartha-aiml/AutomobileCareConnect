"""AutoCare Connect — Streamlit chat UI.

Run with:  streamlit run src/ui/app.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.agent.orchestrator import AutoCareAgent  # noqa: E402
from src.db.federation import get_registry  # noqa: E402
from src.db.queries import find_car, get_service_history  # noqa: E402


st.set_page_config(page_title="AutoCare Connect", layout="wide")

# ----------------------------------------------------------------- Sidebar

reg = get_registry()
branch_options = {
    f"{info.name} ({info.city})": bid for bid, info in reg.branches.items()
}

st.sidebar.title("AutoCare Connect")
st.sidebar.caption("Federated KG chatbot for service centers")

selected_branch_label = st.sidebar.selectbox(
    "Your branch", list(branch_options.keys()), index=0
)
current_branch_id = branch_options[selected_branch_label]

car_query = st.sidebar.text_input(
    "Quick lookup (Reg # or VIN)",
    placeholder="e.g. KA01MJ4567",
)

st.sidebar.divider()
st.sidebar.markdown("**Try asking:**")
st.sidebar.markdown(
    "- *Pull up service history for KA01MJ4567*\n"
    "- *2022 Hyundai Creta diesel, 45000 km, never serviced — what should we do?*\n"
    "- *What brake pads are usually used for Maruti Swift VDi?*\n"
    "- *Is AC failure a known issue with the Tata Nexon?*\n"
    "- *Estimate cost for a 60k periodic service on a Honda City 2020 petrol*\n"
    "- *Do we have OEM oil filter for Mahindra XUV700 in stock at this branch?*"
)

# ----------------------------------------------------------- Agent (cached)

@st.cache_resource
def get_agent(branch_id: str) -> AutoCareAgent:
    return AutoCareAgent(current_branch_id=branch_id)


try:
    agent = get_agent(current_branch_id)
    agent_error = None
except Exception as e:  # missing API key, etc.
    agent = None
    agent_error = str(e)


# ----------------------------------------------------------- Main layout

st.title("AutoCare Connect — Service Bay Chatbot")
st.caption(
    f"Logged in at **{selected_branch_label}** · branch_id: `{current_branch_id}`"
)

if agent_error:
    st.error(f"Agent unavailable: {agent_error}")

# Quick-lookup card
if car_query:
    st.subheader("Quick lookup")
    car = find_car(car_query)
    if not car:
        st.warning(f"No car found for `{car_query}` in any branch.")
    else:
        cols = st.columns(4)
        cols[0].metric("Reg #", car["registration_no"])
        cols[1].metric("Brand / Model", f"{car['brand']} {car['model']}")
        cols[2].metric("Year", car["year"])
        cols[3].metric("Owning branch", car["owning_branch"])
        st.caption(f"VIN: `{car['vin']}` · Variant: {car['variant']}")
        if car.get("customer"):
            st.caption(
                f"Owner: {car['customer']['name']} · {car['customer']['phone']} · {car['customer']['city']}"
            )

        history = get_service_history(car["vin"])
        if history:
            with st.expander(f"Service history ({len(history)} records)", expanded=True):
                df = pd.DataFrame(
                    [
                        {
                            "Date": r["service_date"],
                            "Branch": r["branch_id"],
                            "KM": r["odometer_km"],
                            "Service": r["service_type"],
                            "Technician": r["technician"],
                            "Cost (₹)": r["total_cost"],
                            "# Parts": len(r["parts_used"]),
                            "# Issues": len(r["issues_reported"]),
                        }
                        for r in history
                    ]
                )
                st.dataframe(df, use_container_width=True)
        else:
            st.info("No service history found for this car in any branch.")
    st.divider()

# ------------------------------------------------------------ Chat history

if "messages" not in st.session_state:
    st.session_state.messages = []
if "branch_id" not in st.session_state:
    st.session_state.branch_id = current_branch_id

# Reset history when branch changes
if st.session_state.branch_id != current_branch_id:
    st.session_state.messages = []
    st.session_state.branch_id = current_branch_id
    get_agent.clear()

st.subheader("Chat")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("tool_calls"):
            with st.expander(f"🔧 {len(msg['tool_calls'])} tool call(s)"):
                for tc in msg["tool_calls"]:
                    st.markdown(f"**`{tc['name']}`**")
                    st.json(tc.get("args", {}))
                    if "result" in tc:
                        try:
                            parsed = json.loads(tc["result"])
                            st.json(parsed)
                        except (ValueError, TypeError):
                            st.code(tc["result"])

prompt = st.chat_input("Ask about a car, parts, recommendations, or inventory…")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    if agent is None:
        with st.chat_message("assistant"):
            st.error(f"Agent unavailable: {agent_error}")
    else:
        with st.chat_message("assistant"):
            with st.spinner("Thinking…"):
                history_for_agent = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.messages[:-1]
                ]
                try:
                    result = agent.chat(prompt, history=history_for_agent)
                    answer = result["answer"]
                    tool_calls = result["tool_calls"]
                except Exception as e:
                    answer = f"Error: {e}"
                    tool_calls = []
            st.markdown(answer)
            if tool_calls:
                with st.expander(f"🔧 {len(tool_calls)} tool call(s)"):
                    for tc in tool_calls:
                        st.markdown(f"**`{tc['name']}`**")
                        st.json(tc.get("args", {}))
                        if "result" in tc:
                            try:
                                parsed = json.loads(tc["result"])
                                st.json(parsed)
                            except (ValueError, TypeError):
                                st.code(tc["result"])

        st.session_state.messages.append(
            {"role": "assistant", "content": answer, "tool_calls": tool_calls}
        )
