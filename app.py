import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="CyberGuard | Cybersecurity Audit",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).parent
EXCEL_PATH = BASE_DIR / "Infosec_project_Nada_network_security_completed.xlsx"
STATE_PATH = BASE_DIR / "audit_progress.json"
STATUSES = ["Open", "In Progress", "Completed"]

REQUIRED_COLUMNS = [
    "Section", "Control / Topic", "Standard & Control", "Audit Question",
    "Associated Action Items", "Risk / Severity", "Urgency", "Justification", "Status"
]

st.markdown("""
<style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1500px;}
    [data-testid="stMetric"] {background: rgba(120,120,120,.07); padding: 14px 16px; border-radius: 12px;}
    .hero {padding: 1.15rem 1.35rem; border-radius: 16px;
           background: linear-gradient(115deg, rgba(27,55,91,.98), rgba(35,92,112,.94));
           color: white; margin-bottom: 1.2rem;}
    .hero p {color: #e5edf5; margin-bottom: .2rem;}
    .muted {color: #8290a2; font-size: .85rem;}
    .small-note {font-size: .83rem; color: #8290a2;}
    .nav-pos {text-align: center; font-weight: 600; padding-top: .35rem;}
    button[data-baseweb="tab"] {font-weight: 600;}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Data loading
# --------------------------------------------------------------------------- #
def split_actions(raw):
    """Split numbered action-item text into separate steps (1., 2., 3. ...).

    Numbers may sit on one line ("1. ... 2. ... 3. ...") or on separate lines,
    with or without a space after the dot ("1.Text"). Steps are found in
    sequence, so decimals and standard numbers (e.g. "27001") are not split.
    """
    if pd.isna(raw) or not str(raw).strip():
        return []
    text = re.sub(r"\s+", " ", str(raw)).strip()

    marks, pos, n = [], 0, 1
    while True:
        m = re.compile(rf"(?:^|(?<=\s)){n}\s*[.)]\s*(?=\S)").search(text, pos)
        if not m:
            break
        marks.append((m.start(), m.end()))
        pos = m.end()
        n += 1

    if not marks:  # no numbering: fall back to bullets / lines
        return [
            re.sub(r"^\s*[-•]\s*", "", line).strip()
            for line in str(raw).replace("\r", "\n").splitlines() if line.strip()
        ]

    items = []
    lead = text[:marks[0][0]].strip()
    if lead:
        items.append(lead)
    for k, (_, end) in enumerate(marks):
        stop = marks[k + 1][0] if k + 1 < len(marks) else len(text)
        piece = text[end:stop].strip()
        if piece:
            items.append(piece)
    return items


def find_workbook():
    if EXCEL_PATH.exists():
        return EXCEL_PATH
    matches = sorted(BASE_DIR.glob("Infosec_project*.xlsx"))
    return matches[0] if matches else None


@st.cache_data(show_spinner=False)
def read_workbook(path_str, mtime):
    """Cached read of the raw sheet only. Step splitting happens outside the cache."""
    df = pd.read_excel(path_str, sheet_name="Checklist")
    df = df.dropna(subset=["Control / Topic"]).copy()
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ""
    df = df[REQUIRED_COLUMNS].fillna("")
    for col in ["Section", "Control / Topic", "Urgency"]:
        df[col] = df[col].astype(str).str.strip()
    df["Risk / Severity"] = df["Risk / Severity"].astype(str).str.strip().str.title()
    df["Section"] = df["Section"].replace("", "Unclassified")
    df["ID"] = [f"CTRL-{i:03d}" for i in range(1, len(df) + 1)]
    return df.reset_index(drop=True)


wb = find_workbook()
if wb is None:
    st.error("Checklist workbook not found. Keep the Excel file beside app.py.")
    st.stop()

df = read_workbook(str(wb), wb.stat().st_mtime).copy()
df["Action List"] = df["Associated Action Items"].apply(split_actions)


def fresh_record(row):
    """Every control starts Open with all action items unchecked."""
    return {
        "status": "Open",
        "actions": [False] * len(row["Action List"]),
        "notes": "",
        "owner": "",
    }


def fresh_progress():
    return {row["ID"]: fresh_record(row) for _, row in df.iterrows()}


def as_ordered_prefix(ticks, count):
    """Keep ticks in order: once one step is unchecked, every later step is too."""
    ticks = [bool(t) for t in list(ticks)[:count]]
    ticks += [False] * (count - len(ticks))
    out, broken = [], False
    for t in ticks:
        broken = broken or not t
        out.append(not broken)
    return out


def sync_progress_shape(progress):
    """Make saved/session progress match the current number of steps per control."""
    for _, row in df.iterrows():
        rec = progress.setdefault(row["ID"], fresh_record(row))
        rec["actions"] = as_ordered_prefix(rec.get("actions", []), len(row["Action List"]))
        rec.setdefault("status", "Open")
        rec.setdefault("notes", "")
        rec.setdefault("owner", "")
    return progress


def load_progress():
    """Load previously saved progress (only when the auditor asks for it)."""
    progress = fresh_progress()
    if STATE_PATH.exists():
        try:
            saved = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            for key, value in saved.items():
                if key not in progress:
                    continue
                rec = progress[key]
                status = value.get("status", "Open")
                rec["status"] = status if status in STATUSES else "Open"
                rec["notes"] = value.get("notes", "")
                rec["owner"] = value.get("owner", "")
                rec["actions"] = as_ordered_prefix(value.get("actions", []), len(rec["actions"]))
        except (json.JSONDecodeError, OSError, AttributeError):
            pass
    return progress


def save_progress():
    try:
        STATE_PATH.write_text(
            json.dumps(st.session_state.progress, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


def clear_widget_state():
    for k in list(st.session_state.keys()):
        if k.startswith(("action_", "status_", "notes_", "owner_")):
            del st.session_state[k]


if "progress" not in st.session_state:
    st.session_state.progress = fresh_progress()
else:
    st.session_state.progress = sync_progress_shape(st.session_state.progress)
if "nav" not in st.session_state:
    st.session_state.nav = {}
if "filter_sig" not in st.session_state:
    st.session_state.filter_sig = None


# --------------------------------------------------------------------------- #
# Callbacks
# --------------------------------------------------------------------------- #
def cb_action(cid, i, key):
    """Tick the current step. Steps can only be checked one at a time, in order."""
    acts = st.session_state.progress[cid]["actions"]
    if st.session_state.get(key) and all(acts[:i]):
        acts[i] = True
    save_progress()


def cb_undo(cid):
    """Bring back the most recently checked step."""
    acts = st.session_state.progress[cid]["actions"]
    if True in acts:
        last = len(acts) - 1 - acts[::-1].index(True)
        for j in range(last, len(acts)):
            acts[j] = False
        st.session_state[f"action_{cid}_{last}"] = False
    save_progress()


def cb_text(cid, field, key):
    st.session_state.progress[cid][field] = st.session_state[key]
    save_progress()


def cb_status(cid, key):
    st.session_state.progress[cid]["status"] = st.session_state[key]
    save_progress()


def cb_set_status(cid, new_status, section=None, advance=False):
    st.session_state.progress[cid]["status"] = new_status
    st.session_state[f"status_{cid}"] = new_status
    if advance and section is not None:
        st.session_state.nav[section] = st.session_state.nav.get(section, 0) + 1
    save_progress()


def cb_move(section, delta):
    st.session_state.nav[section] = st.session_state.nav.get(section, 0) + delta


def cb_jump(section, key, ids):
    chosen = st.session_state[key]
    if chosen in ids:
        st.session_state.nav[section] = ids.index(chosen)


def cb_reset():
    st.session_state.progress = fresh_progress()
    clear_widget_state()
    st.session_state.nav = {}
    save_progress()


def cb_load_saved():
    st.session_state.progress = load_progress()
    clear_widget_state()
    st.session_state.nav = {}


# --------------------------------------------------------------------------- #
# Header and metrics
# --------------------------------------------------------------------------- #
st.markdown("""
<div class="hero">
  <p>CYBERGUARD · SECURITY ASSURANCE WORKSPACE</p>
  <h1 style="margin:.15rem 0 .35rem 0;">Cybersecurity Audit Dashboard</h1>
  <p>Banking sector · Interactive security posture assessment</p>
</div>
""", unsafe_allow_html=True)

progress = st.session_state.progress
statuses = {k: v["status"] for k, v in progress.items()}
completed = sum(v == "Completed" for v in statuses.values())
in_progress = sum(v == "In Progress" for v in statuses.values())
open_count = len(df) - completed - in_progress
completion_pct = round(completed / len(df) * 100) if len(df) else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total controls", len(df))
m2.metric("Completed", completed)
m3.metric("In progress", in_progress)
m4.metric("Outstanding", open_count)
st.progress(completion_pct / 100, text=f"Overall audit completion · {completion_pct}%")

# --------------------------------------------------------------------------- #
# Sidebar filters
# --------------------------------------------------------------------------- #
st.sidebar.title("Audit navigation")
st.sidebar.caption("Filter and locate checklist controls")
sections_all = list(dict.fromkeys(df["Section"].tolist()))
selected_section = st.sidebar.selectbox("Functional domain", ["All domains"] + sections_all)
risk_order = {"High": 0, "Medium": 1, "Low": 2}
risk_vals = sorted(df["Risk / Severity"].unique().tolist(), key=lambda r: risk_order.get(r, 9))
selected_risk = st.sidebar.selectbox("Risk / severity", ["All risks"] + risk_vals)
selected_urgency = st.sidebar.selectbox(
    "Urgency", ["All urgency levels"] + list(dict.fromkeys(df["Urgency"].tolist()))
)
status_filter = st.sidebar.selectbox("Control status", ["All statuses"] + STATUSES)
search = st.sidebar.text_input("Search checklist", placeholder="Search topic, question, or standard...")
hide_completed = st.sidebar.toggle("Hide completed controls", value=False, key="hide_completed")
view_mode = st.sidebar.radio("View mode", ["Step-by-step", "Show all"], horizontal=True)
st.sidebar.divider()
st.sidebar.caption("Progress is saved locally in audit_progress.json while the app is running on its host.")
st.sidebar.button("Load previously saved progress", use_container_width=True, on_click=cb_load_saved)
st.sidebar.button("Reset all audit progress", use_container_width=True, on_click=cb_reset)

# --------------------------------------------------------------------------- #
# Apply filters
# --------------------------------------------------------------------------- #
effective_hide = hide_completed and status_filter != "Completed"

filtered = df.copy()
if selected_section != "All domains":
    filtered = filtered[filtered["Section"] == selected_section]
if selected_risk != "All risks":
    filtered = filtered[filtered["Risk / Severity"] == selected_risk]
if selected_urgency != "All urgency levels":
    filtered = filtered[filtered["Urgency"] == selected_urgency]
if status_filter != "All statuses":
    filtered = filtered[filtered["ID"].map(lambda x: progress[x]["status"]) == status_filter]
if effective_hide:
    filtered = filtered[filtered["ID"].map(lambda x: progress[x]["status"]) != "Completed"]
if search.strip():
    q = search.strip().lower()
    searchable = ["Control / Topic", "Audit Question", "Standard & Control", "Section",
                  "Justification", "Associated Action Items"]
    mask = filtered[searchable].astype(str).apply(
        lambda col: col.str.lower().str.contains(re.escape(q), na=False)
    ).any(axis=1)
    filtered = filtered[mask]

sig = (selected_section, selected_risk, selected_urgency, status_filter,
       search.strip().lower(), hide_completed, view_mode)
if st.session_state.filter_sig != sig:
    st.session_state.filter_sig = sig
    st.session_state.nav = {}

left, right = st.columns([2.2, 1])
with left:
    st.subheader("Interactive checklist")
    st.caption(f"Showing {len(filtered)} of {len(df)} controls across "
               f"{filtered['Section'].nunique()} of {len(sections_all)} domains")
with right:
    export_df = pd.DataFrame([
        {
            "Control ID": row["ID"],
            "Section": row["Section"],
            "Control / Topic": row["Control / Topic"],
            "Standard & Control": row["Standard & Control"],
            "Audit Question": row["Audit Question"],
            "Risk / Severity": row["Risk / Severity"],
            "Urgency": row["Urgency"],
            "Status": progress[row["ID"]]["status"],
            "Action Items Completed": sum(progress[row["ID"]]["actions"]),
            "Total Action Items": len(row["Action List"]),
            "Responsible Owner": progress[row["ID"]]["owner"],
            "Auditor Notes": progress[row["ID"]]["notes"],
        }
        for _, row in df.iterrows()
    ])
    st.download_button(
        "⬇ Export audit results (CSV)",
        data=export_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="cybersecurity_audit_results.csv",
        mime="text/csv",
        use_container_width=True,
    )


# --------------------------------------------------------------------------- #
# Control card
# --------------------------------------------------------------------------- #
def render_control(row, section, key_prefix=""):
    cid = row["ID"]
    record = progress[cid]
    status = record["status"]
    n_actions = len(row["Action List"])
    done_actions = sum(record["actions"])

    with st.container(border=True):
        top1, top2 = st.columns([4, 1])
        with top1:
            st.markdown(f"**{cid} · {row['Control / Topic']}**")
            st.caption(row["Section"])
        with top2:
            risk = str(row["Risk / Severity"]).strip()
            if risk.lower() == "high":
                st.error(f"{risk} risk")
            elif risk.lower() == "medium":
                st.warning(f"{risk} risk")
            else:
                st.info(f"{risk or 'Unspecified'} risk")

        st.markdown(f"**Audit question**  \n{row['Audit Question']}")
        meta1, meta2 = st.columns(2)
        meta1.caption(f"⏱ Urgency: {row['Urgency']}")
        meta2.caption(f"Status: {status}")

        p1, p2, p3 = st.columns(3)
        with p1:
            with st.popover("📚 Standard & control", use_container_width=True):
                st.markdown("**Applicable reference(s)**")
                st.write(row["Standard & Control"] or "No reference supplied.")
                st.caption("Use the cited standard and control identifier to locate the authoritative requirement.")
        with p2:
            with st.popover("❔ Why it matters", use_container_width=True):
                st.write(row["Justification"] or "No justification supplied.")
        with p3:
            with st.popover("📝 Auditor notes", use_container_width=True):
                okey, nkey = f"owner_{cid}", f"notes_{cid}"
                if okey not in st.session_state:
                    st.session_state[okey] = record.get("owner", "")
                if nkey not in st.session_state:
                    st.session_state[nkey] = record.get("notes", "")
                st.text_input("Responsible team / owner", key=okey,
                              on_change=cb_text, args=(cid, "owner", okey))
                st.text_area("Findings / evidence / follow-up notes", key=nkey, height=100,
                             on_change=cb_text, args=(cid, "notes", nkey))

        # Action items: ONE step is shown at a time. Checking it reveals the next.
        st.markdown(f"**Action items** · {done_actions}/{n_actions} checked")
        if n_actions:
            st.progress(done_actions / n_actions)
            ticks = record["actions"]
            next_idx = ticks.index(False) if False in ticks else n_actions

            if done_actions > 0:
                c_done, c_undo = st.columns([3, 1])
                with c_done:
                    with st.popover(f"✅ Completed steps ({done_actions})", use_container_width=True):
                        for j in range(done_actions):
                            st.markdown(f"**{j + 1}.** {row['Action List'][j]}")
                with c_undo:
                    st.button("↩ Undo last step", key=f"{key_prefix}undo_{cid}",
                              use_container_width=True, on_click=cb_undo, args=(cid,))

            if next_idx < n_actions:
                st.caption(f"Step {next_idx + 1} of {n_actions}")
                akey = f"action_{cid}_{next_idx}"
                st.session_state[akey] = False  # always starts unchecked
                st.checkbox(f"{next_idx + 1}. {row['Action List'][next_idx]}", key=akey,
                            on_change=cb_action, args=(cid, next_idx, akey))
            else:
                st.success("All action items checked.")
        else:
            st.caption("No action items were provided in the source checklist.")

        # Audit decision (always mirrors the saved status)
        skey = f"status_{cid}"
        st.session_state[skey] = status
        status_col, help_col = st.columns([1.3, 2.7])
        with status_col:
            st.selectbox("Audit decision", STATUSES, key=skey,
                         on_change=cb_status, args=(cid, skey))
        with help_col:
            current = progress[cid]["status"]
            if n_actions and done_actions == n_actions and current != "Completed":
                st.info("All action items are checked. Confirm the decision when the audit discussion agrees.")
            elif current == "Completed":
                st.success("Control marked as completed.")
            elif current == "In Progress":
                st.info("Control is being reviewed or remediated.")
            else:
                st.caption("Mark as completed only after the audit discussion confirms the requirement is satisfied.")
        if view_mode == "Step-by-step" and current != "Completed":
            st.button("✅ Mark completed & next", key=f"{key_prefix}done_{cid}", type="primary",
                      on_click=cb_set_status,
                      args=(cid, "Completed", section, not effective_hide))


# --------------------------------------------------------------------------- #
# Domain tabs: every domain always has its own tab
# --------------------------------------------------------------------------- #
def tab_label(section):
    total = int((df["Section"] == section).sum())
    shown = int((filtered["Section"] == section).sum())
    return f"{section} ({shown}/{total})"


tabs = st.tabs([tab_label(s) for s in sections_all])

for tab, section in zip(tabs, sections_all):
    with tab:
        group = filtered[filtered["Section"] == section]
        section_rows = df[df["Section"] == section]
        section_done = sum(progress[i]["status"] == "Completed" for i in section_rows["ID"])
        section_total = len(section_rows)

        h1, h2 = st.columns([3, 1])
        h1.subheader(section)
        h2.markdown(
            f"<div class='muted' style='text-align:right;padding-top:.9rem'>"
            f"{section_done}/{section_total} completed · {len(group)} shown</div>",
            unsafe_allow_html=True,
        )
        st.progress(section_done / section_total if section_total else 0)

        if group.empty:
            st.info("No controls in this domain match the selected filters.")
            continue

        ids = group["ID"].tolist()
        if view_mode == "Step-by-step":
            idx = max(0, min(st.session_state.nav.get(section, 0), len(ids) - 1))
            st.session_state.nav[section] = idx

            n1, n2, n3, n4 = st.columns([1, 1, 2, 3])
            n1.button("◀ Previous", key=f"prev_{section}", use_container_width=True,
                      disabled=idx == 0, on_click=cb_move, args=(section, -1))
            n2.button("Next ▶", key=f"next_{section}", use_container_width=True,
                      disabled=idx >= len(ids) - 1, on_click=cb_move, args=(section, 1))
            n3.markdown(f"<div class='nav-pos'>Control {idx + 1} of {len(ids)}</div>",
                        unsafe_allow_html=True)
            jkey = f"jump_{section}"
            st.session_state[jkey] = ids[idx]
            n4.selectbox("Jump to control", ids, key=jkey, label_visibility="collapsed",
                         format_func=lambda c: f"{c} · {df.loc[df['ID'] == c, 'Control / Topic'].iloc[0]}"[:70],
                         on_change=cb_jump, args=(section, jkey, ids))

            render_control(group.iloc[idx], section, key_prefix=f"{section}_")
        else:
            for _, row in group.iterrows():
                render_control(row, section, key_prefix=f"{section}_")

# --------------------------------------------------------------------------- #
# Summary
# --------------------------------------------------------------------------- #
st.divider()
st.subheader("Audit summary by functional domain")
summary = []
for section in sections_all:
    part = df[df["Section"] == section]
    total = len(part)
    done = sum(progress[i]["status"] == "Completed" for i in part["ID"])
    active = sum(progress[i]["status"] == "In Progress" for i in part["ID"])
    summary.append({"Functional domain": section, "Total": total, "Completed": done,
                    "In progress": active, "Open": total - done - active,
                    "Completion": f"{round(done / total * 100)}%" if total else "0%"})
st.dataframe(pd.DataFrame(summary), use_container_width=True, hide_index=True)

st.caption(
    "Source: English 'Checklist' worksheet supplied with the project. "
    "The app preserves the source checklist content; audit statuses, action-step ticks, "
    "owners, and notes are working-session data stored locally by the Streamlit app."
)