# 10 NEW questions (#26-35), kept apart from golden_dataset_generator.py on purpose.
#
# The schema notes and prompt rules were written after seeing mistakes on #1-25,
# so those questions can no longer show how the model does on something new.
# Do not tune the prompt on these 10, or they stop being a fair check.
#
# ordered=True  : the question asks for a fixed row order
# any_row=True  : tied; the reference lists every tied row and any of them is accepted

NEW_QUESTIONS = [
 dict(id=26, diff="hard",
   q="Which bowler bowled the most dot balls? A dot ball is a delivery that is not a wide or a no-ball and on which no runs of any kind were scored. Give the bowler and the number of dot balls.",
   sql="""SELECT bowler, COUNT(*) AS dots FROM deliveries
          WHERE (extras_type IS NULL OR extras_type NOT IN ('wides','noballs')) AND total_runs = 0
          GROUP BY bowler ORDER BY dots DESC LIMIT 1"""),

 dict(id=27, diff="hard",
   q="Which team conceded the most extra runs while bowling in the 2022 season? Give the team and the number of extra runs.",
   sql="""SELECT d.bowling_team, SUM(d.extra_runs) AS extras
          FROM deliveries d JOIN matches m ON d.match_id = m.id
          WHERE m.season = '2022'
          GROUP BY d.bowling_team ORDER BY extras DESC LIMIT 1"""),

 dict(id=28, diff="hard",
   q="Of all deliveries that were not wides, what percentage were hit for six runs by the batter? Give a single percentage.",
   sql="""SELECT 100.0 * SUM(CASE WHEN batsman_runs = 6 THEN 1 ELSE 0 END) / COUNT(*) AS pct
          FROM deliveries WHERE extras_type IS NULL OR extras_type != 'wides'"""),

 dict(id=29, diff="hard",
   q="How many times did a team score 200 or more total runs in a single innings (innings 1 and 2 only)? Give a single number.",
   sql="""SELECT COUNT(*) FROM (
             SELECT match_id, inning FROM deliveries WHERE inning IN (1, 2)
             GROUP BY match_id, inning HAVING SUM(total_runs) >= 200) t"""),

 dict(id=30, diff="hard",
   q="How many bowlers took at least 50 wickets across all matches? Wickets exclude run outs, retired hurt, retired out, and obstructing the field. Give a single number.",
   sql="""SELECT COUNT(*) FROM (
             SELECT bowler FROM deliveries
             WHERE is_wicket = 1 AND dismissal_kind NOT IN
                   ('run out','retired hurt','retired out','obstructing the field')
             GROUP BY bowler HAVING COUNT(*) >= 50) t"""),

 dict(id=31, diff="brutal",
   q="Which batter made the most scores of 50 or more runs off the bat in a single match (scores of 100 or more also count)? Give the batter and how many such scores.",
   sql="""WITH scores AS (
             SELECT batter, match_id FROM deliveries
             GROUP BY batter, match_id HAVING SUM(batsman_runs) >= 50),
          counts AS (SELECT batter, COUNT(*) AS n FROM scores GROUP BY batter)
          SELECT batter, n FROM counts ORDER BY n DESC LIMIT 1"""),

 dict(id=32, diff="brutal",
   q="What is the most runs conceded by a bowler in a single match? Runs conceded include wides and no-balls but exclude byes and leg-byes. Give the bowler and the runs.",
   sql="""SELECT bowler, SUM(CASE WHEN extras_type IN ('byes','legbyes')
                                  THEN total_runs - extra_runs ELSE total_runs END) AS runs
          FROM deliveries GROUP BY match_id, bowler ORDER BY runs DESC LIMIT 1"""),

 dict(id=33, diff="brutal",
   q="For each season, how many matches were won by the team that batted first (the batting team in inning 1)? Leave out matches that ended in a tie or had no result. Give the season and the number of wins, one row per season, ordered by season.",
   ordered=True,
   sql="""SELECT m.season, COUNT(*) AS wins FROM matches m
          WHERE m.result NOT IN ('tie','no result')
            AND m.winner = (SELECT DISTINCT d.batting_team FROM deliveries d
                            WHERE d.match_id = m.id AND d.inning = 1)
          GROUP BY m.season ORDER BY m.season"""),

 dict(id=34, diff="brutal",
   q="Among bowlers who bowled at least 300 legal balls in the powerplay (overs 0 to 5 inclusive), who has the highest percentage of dot balls there? Legal balls exclude wides and no-balls. A dot ball is a legal ball on which no runs of any kind were scored. Give the bowler and the percentage of their legal powerplay balls that were dots.",
   sql="""SELECT bowler, 100.0 * SUM(CASE WHEN total_runs = 0 THEN 1 ELSE 0 END) / COUNT(*) AS dot_pct
          FROM deliveries
          WHERE over BETWEEN 0 AND 5
            AND (extras_type IS NULL OR extras_type NOT IN ('wides','noballs'))
          GROUP BY bowler HAVING COUNT(*) >= 300 ORDER BY dot_pct DESC LIMIT 1"""),

 dict(id=35, diff="brutal",
   q="Among batters who faced at least 200 balls in the death overs (overs 15 to 19 inclusive), who has the highest strike rate in those overs? Strike rate = runs off the bat / balls faced * 100, where balls faced exclude wides but include no-balls. Give the batter and the strike rate.",
   sql="""SELECT batter, 100.0 * SUM(batsman_runs) /
                 SUM(CASE WHEN extras_type IS NULL OR extras_type != 'wides' THEN 1 ELSE 0 END) AS sr
          FROM deliveries WHERE over BETWEEN 15 AND 19
          GROUP BY batter
          HAVING SUM(CASE WHEN extras_type IS NULL OR extras_type != 'wides' THEN 1 ELSE 0 END) >= 200
          ORDER BY sr DESC LIMIT 1"""),
]
