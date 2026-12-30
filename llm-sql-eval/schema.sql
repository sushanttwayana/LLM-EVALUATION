-- Schema for Text-to-SQL generation prompt
-- Source DB: ipl_2021_2024.db

CREATE TABLE "matches" (
"id" INTEGER,
  "season" TEXT,
  "city" TEXT,
  "date" TIMESTAMP,
  "match_type" TEXT,
  "player_of_match" TEXT,
  "venue" TEXT,
  "team1" TEXT,
  "team2" TEXT,
  "toss_winner" TEXT,
  "toss_decision" TEXT,
  "winner" TEXT,
  "result" TEXT,
  "result_margin" REAL,
  "target_runs" REAL,
  "target_overs" REAL,
  "super_over" TEXT,
  "method" TEXT,
  "umpire1" TEXT,
  "umpire2" TEXT
);

CREATE TABLE "deliveries" (
"match_id" INTEGER,
  "inning" INTEGER,
  "batting_team" TEXT,
  "bowling_team" TEXT,
  "over" INTEGER,
  "ball" INTEGER,
  "batter" TEXT,
  "bowler" TEXT,
  "non_striker" TEXT,
  "batsman_runs" INTEGER,
  "extra_runs" INTEGER,
  "total_runs" INTEGER,
  "extras_type" TEXT,
  "is_wicket" INTEGER,
  "player_dismissed" TEXT,
  "dismissal_kind" TEXT,
  "fielder" TEXT
);

-- Values stored in the columns (text is case-sensitive, use the exact spelling)
--
-- matches.season: '2021', '2022', '2023', '2024'
-- matches.match_type: 'League', 'Eliminator', 'Qualifier 1', 'Qualifier 2', 'Final'
-- matches.toss_decision: 'bat', 'field'
-- matches.result: 'runs', 'wickets', 'tie', 'no result'
-- matches.winner: team name, or NULL when the match had no result
-- matches.super_over: 'Y', 'N'
-- matches.method: 'D/L', or NULL for a normal match
--
-- deliveries.match_id: refers to matches.id
-- deliveries.inning: 1, 2 (3 and 4 are super over innings)
-- deliveries.over: 0 to 19
-- deliveries.extras_type: 'wides', 'noballs', 'byes', 'legbyes', or NULL when the ball had no extras
-- deliveries.is_wicket: 1 if a wicket fell on the ball, otherwise 0
-- deliveries.player_dismissed: player name, or NULL when no wicket fell
-- deliveries.dismissal_kind: 'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket', 'run out', 'retired hurt', 'retired out', 'obstructing the field', or NULL when no wicket fell
