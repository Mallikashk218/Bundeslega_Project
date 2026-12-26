CREATE INDEX IF NOT EXISTS ix_goal_match ON fact_goal (match_id);
CREATE INDEX IF NOT EXISTS ix_match_season
    ON fact_match (league_shortcut, season_start_year, matchday);
CREATE INDEX IF NOT EXISTS ix_elo_match ON elo_rating (match_id);
