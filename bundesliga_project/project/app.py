"""Bundesliga Match Intelligence. Run:  streamlit run app.py
Reads PostgreSQL if DATABASE_URL points to loaded tables; otherwise it uses
the built-in 2024/25 1. Bundesliga snapshot (in-memory SQLite)."""
import base64
import io
import json
import os
import sqlite3
import zlib

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

NAVY, TEAL, GOLD = "#0B2545", "#0F9D8A", "#E9B44C"
SNAPSHOT = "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"
TABLES = ["dim_team", "fact_match", "fact_goal"]

st.set_page_config(page_title="Bundesliga IQ", page_icon="⚽", layout="wide")
st.markdown(f"""<style>
.stApp {{background:#F2F6FA;color:{NAVY}}}
header[data-testid="stHeader"] {{background:transparent}}
h1,h2,h3,p,label {{color:{NAVY}}}
.hero {{background:linear-gradient(120deg,{NAVY},#134074 60%,#0B6E69);
 border-radius:18px;padding:48px;display:flex;gap:30px;flex-wrap:wrap}}
.hero>div {{flex:1;min-width:280px}} .hero * {{color:#EAF2FB}}
.hero h1 {{font-size:3.6rem;line-height:1.1;font-weight:800}}
.hero mark {{background:{TEAL};padding:0 8px}}
.kicker {{letter-spacing:3px;font-size:.8rem;color:{GOLD}!important}}
div[role="radiogroup"] {{background:#fff;padding:10px 16px;border-radius:12px;
 box-shadow:0 2px 10px #0b254518}}
div[data-testid="stMetric"] {{background:#fff;border-top:4px solid {TEAL};
 border-radius:10px;padding:14px}}
.stButton button {{background:{TEAL};border:0}} .stButton button p {{color:#fff}}
</style>""", unsafe_allow_html=True)


@st.cache_data(ttl=600)
def load():
    """Return tables and the data source name."""
    url = os.getenv("DATABASE_URL", "").replace("+psycopg2", "")
    if url:
        try:
            import psycopg2
            con = psycopg2.connect(url)
            cur = con.cursor()

            def q(sql):
                cur.execute(sql)
                return pd.DataFrame(cur.fetchall(),
                                    columns=[c[0] for c in cur.description])
            data = {t: q(f"SELECT * FROM {t}") for t in TABLES}
            for name in ["model_params", "calibration", "etl_run_log",
                         "dq_results", "table_validation"]:
                try:
                    data[name] = q(f"SELECT * FROM {name}")
                except psycopg2.Error:
                    con.rollback()
            con.close()
            if len(data["fact_match"]):
                return data, "PostgreSQL"
        except Exception as error:
            st.warning(f"Database not used: {error}")
    raw = json.loads(zlib.decompress(base64.b64decode(SNAPSHOT)))
    con = sqlite3.connect(":memory:")
    for name, text in raw.items():
        pd.read_csv(io.StringIO(text)).to_sql(name, con, index=False)
    data = {t: pd.read_sql(f"SELECT * FROM {t}", con) for t in raw}
    return data, "built-in 2024/25 snapshot"


DATA, SOURCE = load()
NAMES = dict(zip(DATA["dim_team"].team_id, DATA["dim_team"].team_name))
M = DATA["fact_match"]
M = M[M.is_finished.astype(bool)].dropna(
    subset=["home_goals_ft", "away_goals_ft"]).copy()
M["kickoff_utc"] = pd.to_datetime(M.kickoff_utc, utc=True, format="mixed")
M = M.sort_values(["kickoff_utc", "match_id"])
G = DATA["fact_goal"]
PARAMS = {"k": 20, "home": 60, "home_a": np.log(1.6), "home_b": 0.6,
          "away_a": np.log(1.3), "away_b": -0.6, "fitted": 0}
if len(DATA.get("model_params", [])):
    PARAMS.update(dict(DATA["model_params"][["name", "value"]].values))


def sides(m):
    """Two rows per match, one for each team."""
    cols = ["match_id", "league_shortcut", "season_start_year", "matchday",
            "kickoff_utc"]
    out = []
    for me, other, home in (("home", "away", True), ("away", "home", False)):
        x = m[cols].copy()
        x["team"], x["opp"] = m[f"{me}_team_id"], m[f"{other}_team_id"]
        x["gf"] = m[f"{me}_goals_ft"].astype(int)
        x["ga"] = m[f"{other}_goals_ft"].astype(int)
        x["home"] = home
        out.append(x)
    x = pd.concat(out)
    x["pts"] = np.select([x.gf > x.ga, x.gf == x.ga], [3, 1], 0)
    return x.sort_values(["kickoff_utc", "match_id"])


def table(m):
    x = sides(m)
    x["W"], x["D"], x["L"] = x.gf > x.ga, x.gf == x.ga, x.gf < x.ga
    t = x.groupby("team").agg(
        P=("pts", "size"), W=("W", "sum"), D=("D", "sum"), L=("L", "sum"),
        GF=("gf", "sum"), GA=("ga", "sum"), Pts=("pts", "sum"))
    t["GD"] = t.GF - t.GA
    t = t.sort_values(["Pts", "GD", "GF"], ascending=False)
    t.insert(0, "Team", t.index.map(NAMES))
    t.insert(0, "Pos", range(1, len(t) + 1))
    return t


@st.cache_data
def elo(m):
    """Ratings before and after; each team starts at 1500 or league average."""
    r, league, rows = {}, {}, []
    for _, group in m.groupby("kickoff_utc"):
        before = {}
        for x in group.itertuples():
            peers = [v for t, v in r.items() if league[t] == x.league_shortcut]
            for t in (x.home_team_id, x.away_team_id):
                before[t] = r.get(t, np.mean(peers) if peers else 1500.0)
        for x in group.itertuples():
            h, a = x.home_team_id, x.away_team_id
            exp = 1 / (1 + 10 ** (-(before[h] + PARAMS["home"] - before[a]) / 400))
            gd = x.home_goals_ft - x.away_goals_ft
            mult = 1 if abs(gd) <= 1 else 1.5 if abs(gd) == 2 else (11 + abs(gd)) / 8
            change = PARAMS["k"] * mult * ((np.sign(gd) + 1) / 2 - exp)
            r[h], r[a] = before[h] + change, before[a] - change
            league[h] = league[a] = x.league_shortcut
            rows += [(h, x.kickoff_utc, r[h]), (a, x.kickoff_utc, r[a])]
    return r, pd.DataFrame(rows, columns=["team", "date", "rating"])


def means(diff):
    x = (diff + PARAMS["home"]) / 400
    return (np.exp(PARAMS["home_a"] + PARAMS["home_b"] * x),
            np.exp(PARAMS["away_a"] + PARAMS["away_b"] * x))


@st.cache_data
def race(league, season, n=10000):
    games = M[(M.league_shortcut == league) & (M.season_start_year == season)]
    full = DATA["fact_match"]
    full = full[(full.league_shortcut == league)
                & (full.season_start_year == season)]
    ids = sorted(set(full.home_team_id))
    ix = {t: i for i, t in enumerate(ids)}
    rng, out = np.random.default_rng(42), []
    for day in range(1, int(games.matchday.max()) + 1):
        played = games[games.matchday <= day]
        rating = elo(M[(M.season_start_year < season)
                       | M.match_id.isin(played.match_id)])[0]
        pts, gd, gf = (np.zeros((n, len(ids))) for _ in range(3))

        def add(h, a, hg, ag):
            for t, s, c in ((h, hg, ag), (a, ag, hg)):
                pts[:, ix[t]] += 3 * (s > c) + (s == c)
                gd[:, ix[t]] += s - c
                gf[:, ix[t]] += s
        for x in played.itertuples():
            add(x.home_team_id, x.away_team_id, x.home_goals_ft, x.away_goals_ft)
        for x in full[~full.match_id.isin(played.match_id)].itertuples():
            lh, la = means(rating.get(x.home_team_id, 1500)
                           - rating.get(x.away_team_id, 1500))
            add(x.home_team_id, x.away_team_id,
                rng.poisson(lh, n), rng.poisson(la, n))
        key = pts * 1e8 + (gd + 500) * 1e4 + gf * 10 + rng.random(gd.shape)
        rank = (-key).argsort(1).argsort(1)
        for t, i in ix.items():
            out.append((day, NAMES[t], (rank[:, i] == 0).mean(),
                        (rank[:, i] < 4).mean(),
                        (rank[:, i] >= len(ids) - 3).mean()))
    return pd.DataFrame(out, columns=["matchday", "team", "title", "top4",
                                      "relegation"])


def chart(fig):
    fig.update_layout(template="plotly_white", font_color=NAVY)
    st.plotly_chart(fig, theme=None)


def show(frame):
    st.dataframe(frame, hide_index=True)


def pick():
    a, b = st.columns(2)
    league = a.selectbox("League", sorted(M.league_shortcut.unique()))
    years = sorted(M[M.league_shortcut == league].season_start_year.unique())
    season = int(b.selectbox("Season (start year)", years[::-1]))
    return league, season, M[(M.league_shortcut == league)
                             & (M.season_start_year == season)]


def go(page):
    st.session_state.page = page


def home():
    pitch = f"""<svg viewBox="0 0 400 300" width="100%">
<rect width="400" height="300" rx="14" fill="#0B6E4F"/>
<g fill="none" stroke="#DDF5EA" stroke-width="2"><rect x="20" y="20" width="360" height="260"/>
<path d="M200 20V280M20 85H80V215H20M380 85H320V215H380"/><circle cx="200" cy="150" r="42"/></g>
<circle cx="200" cy="150" r="5" fill="{GOLD}"/></svg>"""
    st.markdown(f"""<div class="hero"><div>
<p class="kicker">FOOTBALL INTELLIGENCE / GERMANY / {M.season_start_year.max()}</p>
<h1>Know the <mark>game</mark>,<br>beyond the score.</h1>
<p><b>Every match tells a story. Every result leaves a pattern.</b></p>
<p>Tables, Elo ratings, simulations and home advantage from OpenLigaDB data.</p></div>
<div>{pitch.replace(chr(10), '')}</div></div>""", unsafe_allow_html=True)
    st.write("")
    goals = int((M.home_goals_ft + M.away_goals_ft).sum())
    c = st.columns(4)
    c[0].metric("Matches", f"{len(M):,}")
    c[1].metric("Goals", f"{goals:,}")
    c[2].metric("Goals per match", f"{goals / len(M):.2f}")
    c[3].metric("Home win rate",
                f"{(M.home_goals_ft > M.away_goals_ft).mean():.1%}")
    st.button("Analyse a match ↗", on_click=go, args=("Predictor",))


def time_machine():
    _, _, m = pick()
    day = st.slider("Matchday", 1, int(m.matchday.max()), int(m.matchday.max()))
    show(table(m[m.matchday <= day]))
    st.caption("Points come from results only; league deductions are not applied.")


def teams():
    ids = sorted(NAMES, key=NAMES.get)
    t = st.selectbox("Team", ids, format_func=NAMES.get)
    history = elo(M)[1]
    chart(px.line(history[history.team == t], x="date", y="rating",
                  title="Elo rating", color_discrete_sequence=[TEAL]))
    x = sides(M)
    x = x[x.team == t]
    split = x.groupby("home").agg(played=("pts", "size"), points=("pts", "sum"),
                                  scored=("gf", "sum"), conceded=("ga", "sum"))
    split.index = split.index.map({True: "Home", False: "Away"})
    st.subheader("Home and away")
    st.dataframe(split)
    st.subheader("Last 10 results")
    last = x.tail(10).iloc[::-1]
    show(pd.DataFrame({
        "Date": last.kickoff_utc.dt.date, "Opponent": last.opp.map(NAMES),
        "Venue": np.where(last.home, "Home", "Away"),
        "Score": last.gf.astype(str) + "-" + last.ga.astype(str)}))


def predictor():
    ids = sorted(NAMES, key=NAMES.get)
    a, b = st.columns(2)
    h = a.selectbox("Home team", ids, format_func=NAMES.get)
    w = b.selectbox("Away team", [i for i in ids if i != h],
                    format_func=NAMES.get)
    rating = elo(M)[0]
    goals = np.arange(11)
    fact = np.cumprod(np.r_[1, goals[1:]])
    lh, la = means(rating.get(h, 1500) - rating.get(w, 1500))
    p = np.outer(lh ** goals / fact * np.exp(-lh),
                 la ** goals / fact * np.exp(-la))
    p /= p.sum()
    for col, label, v in zip(st.columns(3), ["Home win", "Draw", "Away win"],
                             [np.tril(p, -1).sum(), np.trace(p),
                              np.triu(p, 1).sum()]):
        col.metric(label, f"{v:.1%}")
    chart(px.imshow(p[:6, :6], text_auto=".1%", color_continuous_scale="Teal",
                    labels={"x": "Away goals", "y": "Home goals"}))


def title_race():
    league, season, _ = pick()
    with st.spinner("Running 10,000 simulations per matchday..."):
        r = race(league, season)
    day = st.slider("After matchday", 1, int(r.matchday.max()),
                    min(24, int(r.matchday.max())))
    now = r[r.matchday == day].sort_values("title", ascending=False)
    st.dataframe(now.drop(columns="matchday").style.format(
        {c: "{:.1%}" for c in ["title", "top4", "relegation"]}),
        hide_index=True)
    for col in ["title", "top4", "relegation"]:
        chart(px.line(r, x="matchday", y=col, color="team",
                      title=f"Probability: {col}"))


def advantage():
    x = M.assign(
        home_win=M.home_goals_ft > M.away_goals_ft,
        draw=M.home_goals_ft == M.away_goals_ft,
        away_win=M.home_goals_ft < M.away_goals_ft)
    t = x.groupby(["league_shortcut", "season_start_year"])[
        ["home_win", "draw", "away_win"]].mean().reset_index()
    chart(px.bar(t, x="season_start_year", barmode="group",
                 y=["home_win", "draw", "away_win"],
                 facet_row="league_shortcut",
                 color_discrete_sequence=[TEAL, GOLD, NAVY]))
    if 2020 not in set(t.season_start_year):
        st.info("2020/21 (closed doors) is not loaded, so no comparison is shown.")


def insights():
    _, _, m = pick()
    goals = G[G.match_id.isin(m.match_id)].copy()
    lead = m[m.home_goals_ht != m.away_goals_ht].dropna(
        subset=["home_goals_ht", "away_goals_ht"])
    held = (np.sign(lead.home_goals_ht - lead.away_goals_ht)
            == np.sign(lead.home_goals_ft - lead.away_goals_ft))
    by_day = (m.home_goals_ft + m.away_goals_ft).groupby(m.matchday).sum()
    c = st.columns(3)
    c[0].metric("Halftime leader wins", f"{held.mean():.1%}",
                f"{held.sum()} of {len(held)}", delta_color="off")
    c[1].metric("Top matchday", f"MD {by_day.idxmax()}",
                f"{int(by_day.max())} goals", delta_color="off")
    c[2].metric("Penalty share", f"{goals.is_penalty.astype(bool).mean():.1%}")
    st.subheader("Goals by minute")
    bucket = pd.cut(goals.minute, [-1, 15, 30, 45, 60, 75, 90, 200],
                    labels=["0-15", "16-30", "31-45", "46-60", "61-75",
                            "76-90", "90+"])
    counts = bucket.value_counts(sort=False)
    chart(px.bar(x=counts.index.astype(str), y=counts.values,
                 color_discrete_sequence=[TEAL]))
    st.caption(f"{int(goals.minute.isna().sum())} goals have no minute.")
    st.subheader("Top scorers (own goals excluded)")
    s = goals[~goals.is_own_goal.astype(bool)].dropna(subset=["scorer_id"])
    s = s.groupby("scorer_id").agg(Player=("scorer_name", "max"),
                                   Goals=("goal_id", "size"),
                                   Penalties=("is_penalty", "sum"))
    show(s.nlargest(10, "Goals", keep="all"))
    st.caption("Volunteer-entered scorer data can differ from official totals.")


def report():
    if "brier_model" not in PARAMS:
        st.info("No backtest yet. Load seasons 2010-2025 into PostgreSQL and run "
                "the pipeline. No Brier score is shown without that test.")
        return
    a, b = st.columns(2)
    a.metric("Brier: model", f"{PARAMS['brier_model']:.4f}")
    b.metric("Brier: baseline", f"{PARAMS['brier_baseline']:.4f}")
    if len(DATA.get("calibration", [])):
        chart(px.line(DATA["calibration"].sort_values("bucket"),
                      x="predicted", y="actual", markers=True))


def health():
    st.write(f"Data source: **{SOURCE}**")
    full = DATA["fact_match"]
    show(full.groupby(["league_shortcut", "season_start_year"]).agg(
        matches=("match_id", "size"), finished=("is_finished", "sum"),
        attendance_values=("attendance", "count")).reset_index())
    for name in ["table_validation", "dq_results", "etl_run_log"]:
        if name in DATA:
            st.subheader(name)
            show(DATA[name])


PAGES = {"Home": home, "Table": time_machine, "Teams": teams,
         "Predictor": predictor, "Title Race": title_race,
         "Home Advantage": advantage, "Insights": insights,
         "Model Report": report, "Data Health": health}
page = st.radio("Menu", list(PAGES), horizontal=True, key="page",
                label_visibility="collapsed")
if page != "Home":
    st.title(page)
if page in ("Teams", "Predictor", "Title Race") and not PARAMS["fitted"]:
    st.warning("Illustrative only: Elo and goal settings are untuned defaults "
               "until the 2010-2018 training seasons are loaded.")
PAGES[page]()
st.caption(f"Source: OpenLigaDB · {SOURCE}")
