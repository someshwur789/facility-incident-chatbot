"""Streamlit UI: chat assistant and live incident dashboard.  Run: streamlit run app.py"""
import hmac
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from core import agent, db, tools
from core.ml import CATEGORIES, MODEL_PATH, PRIORITIES, STATUSES, TEAMS

st.set_page_config(page_title="Facility Assistant", page_icon="🛠️", layout="wide")


def require_password():
    """Set APP_PASSWORD (in .env or the host's secrets) before putting the app online."""
    password = os.getenv("APP_PASSWORD")
    if password:
        entered = st.sidebar.text_input("App password", type="password")
        if not hmac.compare_digest(entered.encode(), password.encode()):
            st.info("Enter the app password in the sidebar.")
            st.stop()


require_password()


def chat_page():
    st.title("Facility & Incident Assistant")
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("agent_state", {})
    if not agent.llm_settings():
        st.info("Offline mode: no LLM configured. Set OPENAI_API_KEY or OPENAI_BASE_URL in .env "
                "for natural conversation.")
    if not st.session_state.messages:
        st.caption("Try: “Water is leaking from the ceiling in the 3rd floor pantry” · "
                   "“show open critical incidents” · “mark INC-1 in progress”")
    for message in st.session_state.messages:
        st.chat_message(message["role"]).markdown(message["content"])
    if prompt := st.chat_input("Describe an issue or ask about a ticket"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.chat_message("user").markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Working..."):
                try:
                    reply, _ = agent.respond(st.session_state.messages, st.session_state.agent_state,
                                             st.session_state.user)
                except Exception as exc:
                    agent.log.exception("Chat failed")
                    reply = f"Something went wrong ({type(exc).__name__}). Check the dashboard before retrying."
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})


def csv_safe(frame):
    """Stop spreadsheet apps from executing text that starts like a formula."""
    return frame.map(lambda v: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v)


@st.fragment(run_every="10s")
def live_view():
    everything = db.search(limit=5000)
    active = [i for i in everything if i["status"] not in ("Resolved", "Closed")]
    cols = st.columns(4)
    cols[0].metric("Total", len(everything))
    cols[1].metric("Active", len(active))
    cols[2].metric("Active critical", sum(i["priority"] == "Critical" for i in active))
    cols[3].metric("Resolved / closed", len(everything) - len(active))

    row = st.columns([2, 1, 1, 1, 1])
    query = row[0].text_input("Search", placeholder="Description, location, issue type or INC-12")
    status = row[1].multiselect("Status", STATUSES)
    priority = row[2].multiselect("Priority", PRIORITIES)
    category = row[3].multiselect("Category", CATEGORIES)
    team = row[4].multiselect("Team", sorted(TEAMS.values()))
    rows = db.search(query=query, status=status, priority=priority, category=category, team=team, limit=5000)

    if not rows:
        st.write("No incidents match." if everything else "No incidents yet. Report one in the chat.")
        return
    frame = pd.DataFrame(rows)[["incident_id", "status", "priority", "category", "issue_type", "location",
                                "description", "team", "reported_by", "created_at"]]
    st.dataframe(frame, hide_index=True, width="stretch")
    st.download_button("Download CSV", csv_safe(frame).to_csv(index=False), "incidents.csv", "text/csv")
    left, right = st.columns(2)
    left.caption("By category")
    left.bar_chart(frame["category"].value_counts(), horizontal=True)
    right.caption("By priority")
    right.bar_chart(frame["priority"].value_counts().reindex(PRIORITIES, fill_value=0), horizontal=True, sort=False)


def manage_form():
    st.subheader("Manage an incident")
    ids = [i["incident_id"] for i in db.search(limit=500)]
    if not ids:
        return
    chosen = st.selectbox("Incident", ids)
    incident = db.get(chosen)
    with st.form(f"edit-{chosen}"):
        st.write(f"**{incident['location']}** — {incident['description']}")
        cols = st.columns(3)
        status = cols[0].selectbox("Status", STATUSES, STATUSES.index(incident["status"]))
        priority = cols[1].selectbox("Priority", PRIORITIES, PRIORITIES.index(incident["priority"]))
        category = cols[2].selectbox("Category", CATEGORIES, CATEGORIES.index(incident["category"]))
        note = st.text_input("Note")
        verified = st.checkbox("Classification is correct (use it for retraining)",
                               value=incident["human_verified"])
        if st.form_submit_button("Save"):
            changes = {k: v for k, v in (("status", status), ("priority", priority), ("category", category))
                       if v != incident[k]}
            result = tools.update_incident(chosen, note=note or None, verified=verified,
                                           changed_by=st.session_state.user, **changes)
            if "error" in result:
                st.warning(result["error"])
            else:
                st.rerun()
    with st.expander("History"):
        for entry in incident["history"]:
            st.text(f"{entry['at'][:19]}  {entry['by']}: {entry['change']}")


def dashboard_page():
    st.title("Incident dashboard")
    live_view()
    manage_form()


def model_page():
    st.title("Classification model")
    metrics_file = Path(MODEL_PATH).with_name("metrics.json")
    if metrics_file.exists():
        st.json(json.loads(metrics_file.read_text()))
    st.write(f"Human-verified incidents available for retraining: **{len(db.verified_examples())}**")
    if st.button("Retrain now"):
        from ml.train import main
        with st.spinner("Training..."):
            main(include_db=True)
        st.rerun()


try:
    db.init_db()
except Exception as exc:
    st.error(f"Cannot connect to the database ({type(exc).__name__}). Start PostgreSQL "
             "(`docker compose up -d`) and check DATABASE_URL.")
    st.stop()
if not MODEL_PATH.exists():
    st.error("No trained model. Run `python ml/train.py` first.")
    st.stop()

st.session_state.user = st.sidebar.text_input("Your name", key="name").strip() or "anonymous"
st.navigation([
    st.Page(chat_page, title="Chat", icon="💬", default=True),
    st.Page(dashboard_page, title="Dashboard", icon="📊", url_path="dashboard"),
    st.Page(model_page, title="Model", icon="🧠", url_path="model"),
]).run()
