
import pandas as pd
import streamlit as st
from datetime import datetime, timedelta

st.set_page_config(page_title="🏆 Leaderboard Pro", layout="wide")

st.title("🏆 Leaderboard Pro")
st.caption("Upload a CSV, tune scoring, and share rankings. Columns required: Name, Team, Points, Wins, Losses, LastActivity")

# ---------- Helpers ----------
REQUIRED_COLS = ["Name", "Team", "Points", "Wins", "Losses", "LastActivity"]

@st.cache_data
def load_demo():
    return pd.read_csv("sample_leaderboard.csv", parse_dates=["LastActivity"])

def validate_and_load(file):
    try:
        df = pd.read_csv(file)
    except Exception as e:
        st.error(f"Could not read CSV: {e}")
        return None

    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        st.error(f"Missing required columns: {', '.join(missing)}")
        return None
    # parse date
    try:
        df["LastActivity"] = pd.to_datetime(df["LastActivity"], errors="coerce")
    except Exception as e:
        st.error(f"Could not parse LastActivity as date: {e}")
        return None

    # coerce numeric cols
    for c in ["Points","Wins","Losses"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # drop invalid rows
    df = df.dropna(subset=["Name","Team","Points","Wins","Losses","LastActivity"])
    return df

# ---------- Data Load ----------
uploaded = st.file_uploader("Upload CSV", type=["csv"])
if uploaded:
    df = validate_and_load(uploaded)
    if df is None:
        st.stop()
else:
    st.info("No file uploaded — using demo data (sample_leaderboard.csv).")
    df = load_demo()

# ---------- Sidebar: Filters & Scoring ----------
st.sidebar.header("Filters")
teams = ["All"] + sorted(df["Team"].dropna().unique().tolist())
team_pick = st.sidebar.selectbox("Team", teams, index=0)

name_search = st.sidebar.text_input("Search name (optional)")
days_recent = st.sidebar.slider("Active within last N days (0 = all)", 0, 60, 0)

if team_pick != "All":
    df = df[df["Team"] == team_pick]

if name_search:
    df = df[df["Name"].str.contains(name_search, case=False, na=False)]

if days_recent > 0:
    cutoff = pd.Timestamp(datetime.now() - timedelta(days=days_recent)).normalize()
    df = df[df["LastActivity"] >= cutoff]

st.sidebar.header("Scoring Weights")
w_points = st.sidebar.number_input("Points weight", min_value=0.0, value=1.0, step=0.1)
w_wins   = st.sidebar.number_input("Wins weight",   min_value=0.0, value=0.5, step=0.1)
w_losses = st.sidebar.number_input("Losses weight (negative)", min_value=0.0, value=0.2, step=0.1)

# Composite score
df["Score"] = w_points*df["Points"] + w_wins*df["Wins"] - w_losses*df["Losses"]

# ---------- Sorting & Rank ----------
left, right = st.columns([2,1])
with left:
    sort_key = st.selectbox("Sort by", ["Score","Points","Wins","Losses","LastActivity"], index=0)
with right:
    ascending = st.checkbox("Ascending", value=False)

if sort_key == "LastActivity":
    df = df.sort_values([sort_key, "Score", "Wins", "Name"], ascending=[ascending, ascending, not ascending, True])
else:
    df = df.sort_values([sort_key, "Wins", "Name"], ascending=[ascending, not ascending, True])

# Dense rank
df["Rank"] = df[sort_key].rank(method="dense", ascending=ascending).astype(int)

# ---------- Top N & View Options ----------
st.sidebar.header("Display")
top_n = st.sidebar.slider("Show Top N (0 = all)", 0, max(10, len(df)), 0)
per_team_tabs = st.sidebar.checkbox("Show per-team tabs", value=True)
show_download = st.sidebar.checkbox("Show CSV download", value=True)

view_df = df.copy()
if top_n > 0:
    view_df = view_df.nsmallest(top_n, "Rank") if ascending else view_df.nlargest(top_n, "Rank")

# ---------- KPIs ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Players", len(df))
c2.metric("Avg Points", round(df["Points"].mean(), 1))
c3.metric("Top Points", int(df["Points"].max()))
c4.metric("Last Updated", datetime.now().strftime("%Y-%m-%d %H:%M"))

# ---------- Hall of Fame ----------
st.subheader("Hall of Fame (Top 3)")
hof = df.nsmallest(3, "Rank") if ascending else df.nsmallest(3, "Rank")
h1, h2, h3 = st.columns(3)
cols = [h1, h2, h3]
medals = ["🥇", "🥈", "🥉"]
for i, (_, row) in enumerate(hof.iterrows()):
    with cols[i]:
        st.markdown(f"### {medals[i]} {row['Name']}")
        st.caption(f"Team {row['Team']} • Score {row['Score']:.1f} • Points {int(row['Points'])} • Wins {int(row['Wins'])}")

# ---------- Main Table ----------
st.subheader("Leaderboard")
if per_team_tabs:
    tab_names = ["All"] + sorted(df["Team"].unique().tolist())
    tabs = st.tabs(tab_names)
    for i, t in enumerate(tabs):
        with t:
            if tab_names[i] == "All":
                st.dataframe(view_df[["Rank","Name","Team","Score","Points","Wins","Losses","LastActivity"]], use_container_width=True)
            else:
                sub = view_df[view_df["Team"] == tab_names[i]]
                st.dataframe(sub[["Rank","Name","Team","Score","Points","Wins","Losses","LastActivity"]], use_container_width=True)
else:
    st.dataframe(view_df[["Rank","Name","Team","Score","Points","Wins","Losses","LastActivity"]], use_container_width=True)

# ---------- Download ----------
if show_download:
    csv = view_df.to_csv(index=False).encode("utf-8")
    st.download_button("Download current view as CSV", data=csv, file_name="leaderboard_view.csv", mime="text/csv")

# ---------- Tips ----------
with st.expander("Tips & Notes"):
    st.markdown(
        "- **Weights** let you tune business logic (e.g., reward Wins more, penalize Losses).\n"
        "- Use **Active within N days** to focus on recent contributors.\n"
        "- **Per-team tabs** help share targeted rankings to each squad.\n"
        "- Keep your CSV headers exactly: `Name, Team, Points, Wins, Losses, LastActivity`.\n"
    )
