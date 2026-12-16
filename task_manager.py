import json
from datetime import date, datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

# ---------- Config ----------
DATA_FILE = Path("tasks.json")
SORT_OPTIONS = [
    "Due date (earliest first)",
    "Newest first",
    "Oldest first",
    "Name (A–Z)",
    "Status (pending first)",
]

st.set_page_config(page_title="Task Manager", page_icon="✅", layout="centered")



def load_tasks():
    if not DATA_FILE.exists():
        return []
    try:
        tasks = json.loads(DATA_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return []
    
    for t in tasks:
        if "pinned" not in t:
            t["pinned"] = t.get("priority") == "High"
        t.pop("priority", None)
    return tasks


def save_tasks():
    try:
        DATA_FILE.write_text(json.dumps(st.session_state.tasks, indent=2))
    except OSError:
        st.warning("Could not save tasks to disk.")


if "tasks" not in st.session_state:
    st.session_state.tasks = load_tasks()



def add_task(title, pinned, due):
    tasks = st.session_state.tasks
    next_id = max((t["id"] for t in tasks), default=0) + 1
    tasks.append(
        {
            "id": next_id,
            "title": title.strip(),
            "pinned": pinned,
            "due": due.isoformat() if due else None,
            "done": False,
            "created": datetime.now().isoformat(timespec="seconds"),
        }
    )
    save_tasks()


def toggle_done(task_id):
    for t in st.session_state.tasks:
        if t["id"] == task_id:
            t["done"] = not t["done"]
            break
    save_tasks()


def toggle_pin(task_id):
    for t in st.session_state.tasks:
        if t["id"] == task_id:
            t["pinned"] = not t["pinned"]
            break
    save_tasks()


def delete_task(task_id):
    st.session_state.tasks = [t for t in st.session_state.tasks if t["id"] != task_id]
    save_tasks()


def clear_completed():
    st.session_state.tasks = [t for t in st.session_state.tasks if not t["done"]]
    save_tasks()



def sort_tasks(tasks, option):
    if option == "Due date (earliest first)":
        return sorted(tasks, key=lambda t: (t["due"] or "9999-12-31", t["created"]))
    if option == "Newest first":
        return sorted(tasks, key=lambda t: t["created"], reverse=True)
    if option == "Oldest first":
        return sorted(tasks, key=lambda t: t["created"])
    if option == "Name (A–Z)":
        return sorted(tasks, key=lambda t: t["title"].lower())
    if option == "Status (pending first)":
        return sorted(tasks, key=lambda t: (t["done"], t["created"]))
    return tasks



def render_task(t):
    with st.container(border=True):
        left, c_done, c_pin, c_del = st.columns([5, 2, 2, 2])

        prefix = "📌 " if t["pinned"] else ""
        left.markdown(f"{prefix}~~{t['title']}~~" if t["done"] else f"{prefix}**{t['title']}**")

        if t["due"]:
            overdue = (not t["done"]) and t["due"] < date.today().isoformat()
            left.caption(f"Due: {t['due']}" + (" ⚠️ overdue" if overdue else ""))

        c_done.button(
            "↩️ Undo" if t["done"] else "✔️ Done",
            key=f"done_{t['id']}",
            on_click=toggle_done,
            args=(t["id"],),
            use_container_width=True,
        )
        c_pin.button(
            "📍 Unpin" if t["pinned"] else "📌 Pin",
            key=f"pin_{t['id']}",
            on_click=toggle_pin,
            args=(t["id"],),
            use_container_width=True,
        )
        c_del.button(
            "🗑️ Delete",
            key=f"del_{t['id']}",
            on_click=delete_task,
            args=(t["id"],),
            use_container_width=True,
        )



st.title("✅ Task Manager")


with st.form("add_task_form", clear_on_submit=True):
    title = st.text_input("New task", placeholder="What needs to be done?")
    col1, col2 = st.columns(2)
    pinned = col1.checkbox("📌 Priority (pin to top)")
    has_due = col2.checkbox("Set a due date")
    due = col2.date_input("Due date", value=date.today()) if has_due else None
    submitted = st.form_submit_button("➕ Add task", use_container_width=True)
    if submitted:
        if title.strip():
            add_task(title, pinned, due)
            st.rerun()
        else:
            st.warning("Please enter a task name.")

tasks = st.session_state.tasks


st.subheader("📊 Progress")
total = len(tasks)
done_count = sum(t["done"] for t in tasks)
current_count = total - done_count
pct = done_count / total if total else 0

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total tasks", total)
m2.metric("Current tasks", current_count)
m3.metric("Completed", done_count)
m4.metric("Done %", f"{pct:.0%}")

if total:
    pie_df = pd.DataFrame(
        {
            "Status": ["Current", "Completed"],
            "Tasks": [current_count, done_count],
        }
    )
    base = alt.Chart(pie_df).encode(
        theta=alt.Theta("Tasks:Q", stack=True),
        color=alt.Color(
            "Status:N",
            scale=alt.Scale(domain=["Current", "Completed"], range=["#f59e0b", "#22c55e"]),
            legend=alt.Legend(title=None, orient="bottom"),
        ),
        tooltip=["Status", "Tasks"],
    )
    pie = base.mark_arc(outerRadius=110)
    labels = (
        base.transform_filter(alt.datum.Tasks > 0)
        .mark_text(radius=70, size=18, fontWeight="bold", color="white")
        .encode(text="Tasks:Q")
    )
    st.altair_chart((pie + labels).properties(height=280), use_container_width=True)
else:
    st.info("Add a task to see your progress chart.")


st.subheader("📝 Your tasks")
c1, c2 = st.columns(2)
sort_by = c1.selectbox("Sort by", SORT_OPTIONS)
status_filter = c2.selectbox("Show", ["All", "Current", "Completed"])

visible = tasks
if status_filter == "Current":
    visible = [t for t in visible if not t["done"]]
elif status_filter == "Completed":
    visible = [t for t in visible if t["done"]]
visible = sort_tasks(visible, sort_by)

pinned_tasks = [t for t in visible if t["pinned"]]
other_tasks = [t for t in visible if not t["pinned"]]

if not visible:
    st.write("No tasks to show.")

if pinned_tasks:
    st.markdown("##### 📌 Priority tasks")
    for t in pinned_tasks:
        render_task(t)

if other_tasks:
    if pinned_tasks:
        st.markdown("##### Other tasks")
    for t in other_tasks:
        render_task(t)

if done_count:
    st.button("🧹 Clear all completed", on_click=clear_completed)
