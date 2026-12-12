"""Local PannaData parquet adapter. Provider data stays outside the repository."""

from pathlib import Path
import duckdb

COMPETITIONS = (
    "EPL",
    "La_Liga",
    "Serie_A",
    "Ligue_1",
    "Bundesliga",
    "UCL",
    "UEL",
    "Conference_League",
)
FIELDS = """goals ontargetScoringAtt bigChanceMissed totalOffside goalAssist bigChanceCreated
totalAttAssist wonContest successfulFinalThirdPasses accuratePass totalPass
possLostAll wasFouled totalTackle interception totalClearance outfielderBlock
aerialWon aerialLost duelWon duelLost errorLeadToGoal errorLeadToShot ownGoals
saves goalsConceded goodHighClaim penaltySave accurateCross penaltyWon attPenMiss
attPenPost redCard yellowCard fouls penaltyConceded accurateLongBalls totalLongBalls""".split()


def load(root, through):
    db = duckdb.connect(config={"threads": 3, "memory_limit": "2GB"})
    for table in ("fixtures", "player_stats", "lineups"):
        path = Path(root) / (table + ".parquet")
        if not path.exists():
            path = path.with_name("opta_" + path.name)
        db.read_parquet(str(path)).create_view(table)
    db.execute(
        f"""create temp table games as
        select row_number() over(order by match_date,match_id)-1 game,
        match_id, left(match_date,10)::date day_of_play, competition, season,
        home_team_id, away_team_id, home_team, away_team,
        home_score::int hg, away_score::int ag, coalesce(venue_neutral::boolean,false) neutral
        from fixtures where competition in {COMPETITIONS} and season >= '2014'
        and match_status='Played' and left(match_date,10)::date <= ?""",
        [through],
    )
    games = db.sql("select * from games order by game").fetchall()
    if not games or len(set(x[1] for x in games)) != len(games):
        raise ValueError("Empty or duplicate fixture set")
    if any(g[9] is None or g[10] is None or g[5] == g[6] for g in games):
        raise ValueError("Invalid score or teams")
    # Keep bench evidence separate from absent data. Only fill sparse event
    # counters on observed profiles, never on a minutes-only provider row.
    db.execute(
        f"""create temp table appearances as
        with l as (select * from lineups semi join games using(match_id)),
        s as (select * from player_stats semi join games using(match_id))
        select g.game, (l.team_id=g.away_team_id)::int side_id, l.player_id,
        coalesce(l.player_name,s.player_name,l.player_id) player_name,
        coalesce(nullif(l.position,''),s.position,'') pos,
        coalesce(nullif(l.position_side,''),s.position_side,'') flank,
        coalesce(s.sub_position,l.sub_position,'') sub,
        coalesce(s.minsPlayed,l.minutes_played)::double mins,
        (s.minsPlayed>0 and (s.touches is not null or s.totalPass is not null
           or s.goals is not null or s.saves is not null)) is_observed,
        {','.join('s.'+k+'::float '+k for k in FIELDS)}
        from l join games g using(match_id)
        left join s on s.match_id=l.match_id and s.player_id=l.player_id and s.team_id=l.team_id
        where l.team_id in (g.home_team_id,g.away_team_id) and l.player_id is not null"""
    )
    if db.sql(
        "select 1 from appearances group by game,player_id having count(*)>1 limit 1"
    ).fetchall():
        raise ValueError("Duplicate lineup identity")
    return games, db
