-- Bundesliga Match Intelligence: analysis queries 1-18 (PostgreSQL)

-- Q1a. Final table of every season
WITH t AS (
    SELECT league_shortcut, season_start_year, team_id, COUNT(*) AS played,
           COUNT(*) FILTER (WHERE gf > ga) AS won,
           COUNT(*) FILTER (WHERE gf = ga) AS drawn,
           COUNT(*) FILTER (WHERE gf < ga) AS lost,
           SUM(gf) AS gf, SUM(ga) AS ga, SUM(gf - ga) AS gd,
           SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points
    FROM fact_team_match GROUP BY 1, 2, 3
)
SELECT t.league_shortcut, t.season_start_year,
       RANK() OVER (PARTITION BY t.league_shortcut, t.season_start_year
                    ORDER BY points DESC, gd DESC, t.gf DESC) AS pos,
       d.team_name, played, won, drawn, lost, t.gf, t.ga, gd, points
FROM t JOIN dim_team d USING (team_id)
ORDER BY 1, 2, 3;

-- Q1b. Champions
WITH t AS (
    SELECT league_shortcut, season_start_year, team_id,
           SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS points,
           SUM(gf - ga) AS gd, SUM(gf) AS gf
    FROM fact_team_match GROUP BY 1, 2, 3
), r AS (
    SELECT *, RANK() OVER (PARTITION BY league_shortcut, season_start_year
                           ORDER BY points DESC, gd DESC, gf DESC) AS pos
    FROM t
)
SELECT league_shortcut, season_start_year, team_name AS champion, points, gd
FROM r JOIN dim_team USING (team_id) WHERE pos = 1 ORDER BY 1, 2;

-- Q2. Home win, draw and away win % (lowest home win rate first)
SELECT league_shortcut, season_start_year, COUNT(*) AS matches,
       ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win_pct,
       ROUND(100.0 * AVG((home_goals_ft = away_goals_ft)::int), 1) AS draw_pct,
       ROUND(100.0 * AVG((home_goals_ft < away_goals_ft)::int), 1) AS away_win_pct
FROM fact_match WHERE is_finished
GROUP BY 1, 2 ORDER BY home_win_pct;

-- Q3. 2020/21 behind closed doors vs the seasons before and after
SELECT league_shortcut, season_start_year,
       CASE WHEN COALESCE(attendance, 0) = 0 THEN 'none or unknown'
            ELSE 'with fans' END AS crowd,
       COUNT(*) AS matches,
       ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win_pct
FROM fact_match
WHERE is_finished AND season_start_year BETWEEN 2018 AND 2022
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;

-- Q4a. Goals per match
SELECT league_shortcut, season_start_year,
       SUM(home_goals_ft + away_goals_ft) AS goals, COUNT(*) AS matches,
       ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match
FROM fact_match WHERE is_finished GROUP BY 1, 2 ORDER BY 1, 2;

-- Q4b. Goals by 15-minute bucket (some stoppage-time goals are recorded as minute 45 or 90)
SELECT CASE WHEN minute IS NULL THEN 'unknown'
            WHEN minute <= 15 THEN '01-15'
            WHEN minute <= 30 THEN '16-30'
            WHEN minute <= 45 THEN '31-45'
            WHEN minute <= 60 THEN '46-60'
            WHEN minute <= 75 THEN '61-75'
            WHEN minute <= 90 THEN '76-90'
            ELSE '90+' END AS bucket,
       COUNT(*) AS goals,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM fact_goal GROUP BY 1 ORDER BY 1;

-- Q5a. Behind at halftime but won
SELECT m.season_start_year, m.matchday, h.team_name AS home, a.team_name AS away,
       home_goals_ht || '-' || away_goals_ht AS halftime,
       home_goals_ft || '-' || away_goals_ft AS fulltime
FROM fact_match m
JOIN dim_team h ON h.team_id = m.home_team_id
JOIN dim_team a ON a.team_id = m.away_team_id
WHERE (home_goals_ht < away_goals_ht AND home_goals_ft > away_goals_ft)
   OR (home_goals_ht > away_goals_ht AND home_goals_ft < away_goals_ft)
ORDER BY 1, 2;

-- Q5b. Probability of winning when leading at halftime
SELECT COUNT(*) AS halftime_leads,
       COUNT(*) FILTER (WHERE (home_goals_ht > away_goals_ht AND home_goals_ft > away_goals_ft)
                           OR (home_goals_ht < away_goals_ht AND home_goals_ft < away_goals_ft)) AS won,
       ROUND(100.0 * AVG(((home_goals_ht > away_goals_ht AND home_goals_ft > away_goals_ft)
                       OR (home_goals_ht < away_goals_ht AND home_goals_ft < away_goals_ft))::int), 1) AS win_pct
FROM fact_match WHERE is_finished AND home_goals_ht <> away_goals_ht;

-- Q6. Comebacks from 2 or more goals down
WITH deficit AS (
    SELECT match_id,
           MAX(score_away_after - score_home_after) AS home_behind,
           MAX(score_home_after - score_away_after) AS away_behind
    FROM fact_goal GROUP BY match_id
), c AS (
    SELECT m.*, CASE WHEN home_goals_ft > away_goals_ft THEN home_behind
                     WHEN away_goals_ft > home_goals_ft THEN away_behind END AS came_back_from
    FROM fact_match m JOIN deficit USING (match_id)
)
SELECT c.season_start_year, c.matchday, h.team_name AS home, a.team_name AS away,
       home_goals_ft || '-' || away_goals_ft AS fulltime, came_back_from
FROM c
JOIN dim_team h ON h.team_id = c.home_team_id
JOIN dim_team a ON a.team_id = c.away_team_id
WHERE came_back_from >= 2
ORDER BY came_back_from DESC, 1, 2;

-- Q7. Goals after minute 85 that changed the result (win/draw/loss state)
WITH g AS (
    SELECT *,
           COALESCE(LAG(score_home_after - score_away_after) OVER (
               PARTITION BY match_id
               ORDER BY score_home_after + score_away_after), 0) AS diff_before
    FROM fact_goal
)
SELECT m.season_start_year, m.matchday, h.team_name AS home, a.team_name AS away,
       g.minute, g.scorer_name,
       g.score_home_after || '-' || g.score_away_after AS score_after
FROM g
JOIN fact_match m USING (match_id)
JOIN dim_team h ON h.team_id = m.home_team_id
JOIN dim_team a ON a.team_id = m.away_team_id
WHERE g.minute > 85
  AND SIGN(g.score_home_after - g.score_away_after) <> SIGN(g.diff_before)
ORDER BY 1, 2, g.minute;

-- Q8a. Top 10 scorers per season (own goals excluded, ties kept)
WITH s AS (
    SELECT m.league_shortcut, m.season_start_year, g.scorer_id,
           MAX(g.scorer_name) AS scorer, COUNT(*) AS goals,
           COUNT(*) FILTER (WHERE g.is_penalty) AS penalties
    FROM fact_goal g JOIN fact_match m USING (match_id)
    WHERE NOT g.is_own_goal AND g.scorer_id IS NOT NULL
    GROUP BY 1, 2, 3
), r AS (
    SELECT *, RANK() OVER (PARTITION BY league_shortcut, season_start_year
                           ORDER BY goals DESC) AS pos
    FROM s
)
SELECT league_shortcut, season_start_year, pos, scorer, goals, penalties
FROM r WHERE pos <= 10 ORDER BY 1, 2, pos, scorer;

-- Q8b. Share of penalties
SELECT m.season_start_year, COUNT(*) AS goals,
       COUNT(*) FILTER (WHERE is_penalty) AS penalties,
       ROUND(100.0 * AVG(is_penalty::int), 1) AS penalty_pct
FROM fact_goal g JOIN fact_match m USING (match_id) GROUP BY 1 ORDER BY 1;

-- Q9a. Average attendance per stadium
SELECT v.stadium, COUNT(*) AS matches, ROUND(AVG(m.attendance)) AS avg_attendance
FROM fact_match m JOIN dim_venue v USING (venue_id)
WHERE m.attendance > 0
GROUP BY v.stadium ORDER BY avg_attendance DESC;

-- Q9b. Correlation between attendance and home points
SELECT COUNT(*) AS matches_used,
       CORR(attendance, CASE WHEN home_goals_ft > away_goals_ft THEN 3
                             WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END) AS correlation
FROM fact_match WHERE is_finished AND attendance > 0;

-- Q10. Matchday with the most goals
SELECT league_shortcut, season_start_year, matchday,
       SUM(home_goals_ft + away_goals_ft) AS goals
FROM fact_match WHERE is_finished
GROUP BY 1, 2, 3 ORDER BY goals DESC
FETCH FIRST 1 ROW WITH TIES;

-- Q11. Points exceptions (document the real reason for each row)
SELECT v.league_shortcut, v.season_start_year, d.team_name,
       v.official_points, v.computed_points, v.points_diff,
       COUNT(f.match_id) AS finished_matches,
       CASE WHEN COUNT(f.match_id) < 34 THEN 'missing or unfinished matches'
            WHEN v.points_diff > 0 THEN 'check for a points deduction or wrong result'
            ELSE 'check for a wrong or changed result' END AS what_to_check
FROM table_validation v
LEFT JOIN dim_team d USING (team_id)
LEFT JOIN fact_team_match f USING (league_shortcut, season_start_year, team_id)
WHERE v.points_diff <> 0
GROUP BY v.league_shortcut, v.season_start_year, v.team_id, d.team_name,
         v.official_points, v.computed_points, v.points_diff
ORDER BY 1, 2, 3;

-- Q12. Goal rows versus final score
WITH c AS (
    SELECT m.match_id, m.home_goals_ft + m.away_goals_ft AS score_goals,
           COUNT(g.goal_id) AS goal_rows
    FROM fact_match m LEFT JOIN fact_goal g USING (match_id)
    WHERE m.is_finished GROUP BY m.match_id
)
SELECT COUNT(*) AS matches,
       COUNT(*) FILTER (WHERE goal_rows IS DISTINCT FROM score_goals) AS mismatched,
       ROUND(100.0 * COUNT(*) FILTER (WHERE goal_rows IS DISTINCT FROM score_goals)
             / NULLIF(COUNT(*), 0), 2) AS mismatch_pct
FROM c;

-- Q13. Longest unbeaten streak per team (gaps and islands)
WITH x AS (
    SELECT team_id, kickoff_utc, gf >= ga AS unbeaten,
           ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY kickoff_utc, match_id)
         - ROW_NUMBER() OVER (PARTITION BY team_id, gf >= ga
                              ORDER BY kickoff_utc, match_id) AS island
    FROM fact_team_match
), s AS (
    SELECT team_id, COUNT(*) AS streak,
           MIN(kickoff_utc)::date AS from_date, MAX(kickoff_utc)::date AS to_date
    FROM x WHERE unbeaten GROUP BY team_id, island
)
SELECT * FROM (
    SELECT DISTINCT ON (team_id) d.team_name, streak, from_date, to_date
    FROM s JOIN dim_team d USING (team_id)
    ORDER BY team_id, streak DESC, from_date
) best ORDER BY streak DESC, team_name;

-- Q14. Rolling form: points in the last 5 matches
SELECT league_shortcut, season_start_year, team_id, matchday, kickoff_utc,
       SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) OVER (
           PARTITION BY team_id, league_shortcut, season_start_year
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS last5_points
FROM fact_team_match
ORDER BY league_shortcut, season_start_year, team_id, kickoff_utc;

-- Q15. Promoted teams: first bl1 season points vs Elo before promotion
-- (empty until elo_rating is filled and both seasons are loaded)
WITH last_bl2 AS (
    SELECT DISTINCT ON (f.team_id, f.season_start_year)
           f.team_id, f.season_start_year, e.rating_after
    FROM fact_team_match f JOIN elo_rating e USING (team_id, match_id)
    WHERE f.league_shortcut = 'bl2'
    ORDER BY f.team_id, f.season_start_year, f.kickoff_utc DESC
)
SELECT d.team_name, f.season_start_year AS bl1_season, l.rating_after AS elo_before,
       SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) AS bl1_points
FROM fact_team_match f
JOIN last_bl2 l ON l.team_id = f.team_id
               AND l.season_start_year = f.season_start_year - 1
JOIN dim_team d ON d.team_id = f.team_id
WHERE f.league_shortcut = 'bl1'
GROUP BY d.team_name, f.season_start_year, l.rating_after
ORDER BY 2, 1;

-- Q16. Top 10 Elo ratings ever (empty until elo_rating is filled)
SELECT d.team_name, e.rating_after, m.kickoff_utc::date AS match_date
FROM elo_rating e
JOIN dim_team d USING (team_id)
JOIN fact_match m USING (match_id)
ORDER BY e.rating_after DESC LIMIT 10;

-- Q17. Share of test-season matches won by the Elo favourite
-- Replace 0 with your fitted home bonus. Draws count as "favourite did not win".
WITH params AS (SELECT 0::numeric AS home_bonus),
x AS (
    SELECT m.home_goals_ft AS hg, m.away_goals_ft AS ag,
           h.rating_before + p.home_bonus - a.rating_before AS diff
    FROM fact_match m
    JOIN elo_rating h ON h.match_id = m.match_id AND h.team_id = m.home_team_id
    JOIN elo_rating a ON a.match_id = m.match_id AND a.team_id = m.away_team_id
    CROSS JOIN params p
    WHERE m.is_finished AND m.season_start_year BETWEEN 2019 AND 2025
)
SELECT COUNT(*) AS matches,
       ROUND(100.0 * AVG(((diff > 0 AND hg > ag) OR (diff < 0 AND ag > hg))::int), 1)
           AS favourite_win_pct
FROM x WHERE diff <> 0;

-- Q18. EXPLAIN ANALYZE query 14, before and after an index
DROP INDEX IF EXISTS ix_match_team_kickoff_home, ix_match_team_kickoff_away;
EXPLAIN ANALYZE
SELECT team_id, match_id,
       SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) OVER (
           PARTITION BY team_id, league_shortcut, season_start_year
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS last5_points
FROM fact_team_match;

CREATE INDEX ix_match_team_kickoff_home ON fact_match
    (home_team_id, league_shortcut, season_start_year, kickoff_utc) WHERE is_finished;
CREATE INDEX ix_match_team_kickoff_away ON fact_match
    (away_team_id, league_shortcut, season_start_year, kickoff_utc) WHERE is_finished;
ANALYZE fact_match;

EXPLAIN ANALYZE
SELECT team_id, match_id,
       SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END) OVER (
           PARTITION BY team_id, league_shortcut, season_start_year
           ORDER BY kickoff_utc, match_id
           ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS last5_points
FROM fact_team_match;
