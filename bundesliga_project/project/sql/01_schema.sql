CREATE TABLE IF NOT EXISTS dim_league (
    league_shortcut VARCHAR(10) PRIMARY KEY,
    league_name VARCHAR(100) NOT NULL,
    tier SMALLINT NOT NULL CHECK (tier IN (1, 2))
);
CREATE TABLE IF NOT EXISTS dim_team (
    team_id INT PRIMARY KEY,
    team_name VARCHAR(100) NOT NULL,
    short_name VARCHAR(50),
    icon_url VARCHAR(300)
);
CREATE TABLE IF NOT EXISTS dim_venue (
    venue_id INT PRIMARY KEY,
    city VARCHAR(100),
    stadium VARCHAR(150)
);
CREATE TABLE IF NOT EXISTS fact_match (
    match_id INT PRIMARY KEY,
    league_shortcut VARCHAR(10) NOT NULL REFERENCES dim_league,
    season_start_year SMALLINT NOT NULL,
    matchday SMALLINT NOT NULL CHECK (matchday BETWEEN 1 AND 34),
    kickoff_utc TIMESTAMPTZ NOT NULL,
    home_team_id INT NOT NULL REFERENCES dim_team,
    away_team_id INT NOT NULL REFERENCES dim_team,
    home_goals_ht SMALLINT CHECK (home_goals_ht >= 0),
    away_goals_ht SMALLINT CHECK (away_goals_ht >= 0),
    home_goals_ft SMALLINT CHECK (home_goals_ft >= 0),
    away_goals_ft SMALLINT CHECK (away_goals_ft >= 0),
    is_finished BOOLEAN NOT NULL,
    attendance INT CHECK (attendance >= 0),
    venue_id INT REFERENCES dim_venue,
    last_update_utc TIMESTAMPTZ,
    CHECK (home_team_id <> away_team_id),
    UNIQUE (league_shortcut, season_start_year, home_team_id, away_team_id)
);
CREATE TABLE IF NOT EXISTS fact_goal (
    goal_id INT PRIMARY KEY,
    match_id INT NOT NULL REFERENCES fact_match,
    minute SMALLINT,
    scorer_id INT,
    scorer_name VARCHAR(100),
    score_home_after SMALLINT NOT NULL CHECK (score_home_after >= 0),
    score_away_after SMALLINT NOT NULL CHECK (score_away_after >= 0),
    is_penalty BOOLEAN NOT NULL,
    is_own_goal BOOLEAN NOT NULL,
    is_overtime BOOLEAN NOT NULL
);
CREATE TABLE IF NOT EXISTS table_validation (
    league_shortcut VARCHAR(10),
    season_start_year SMALLINT,
    team_id INT,
    official_points INT NOT NULL,
    computed_points INT NOT NULL,
    points_diff INT NOT NULL,
    PRIMARY KEY (league_shortcut, season_start_year, team_id)
);
-- Filled by the Elo step (step 6)
CREATE TABLE IF NOT EXISTS elo_rating (
    team_id INT REFERENCES dim_team,
    match_id INT REFERENCES fact_match,
    rating_before NUMERIC(7,2) NOT NULL,
    rating_after NUMERIC(7,2) NOT NULL,
    k_factor NUMERIC(6,2) NOT NULL,
    PRIMARY KEY (team_id, match_id)
);
CREATE OR REPLACE VIEW fact_team_match AS
SELECT league_shortcut, season_start_year, match_id, home_team_id AS team_id,
       home_goals_ft AS gf, away_goals_ft AS ga, TRUE AS is_home,
       matchday, kickoff_utc
FROM fact_match WHERE is_finished
UNION ALL
SELECT league_shortcut, season_start_year, match_id, away_team_id,
       away_goals_ft, home_goals_ft, FALSE, matchday, kickoff_utc
FROM fact_match WHERE is_finished;
