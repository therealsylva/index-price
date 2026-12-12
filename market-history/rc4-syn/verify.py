"""Check the compressed RC4 SYN candles and reproduce the release inventory."""

import csv, hashlib, json
from decimal import Decimal
from pathlib import Path
import duckdb


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    db = duckdb.connect(config={"threads": 2, "memory_limit": "700MB"})
    target = {
        r["symbol"].replace("/", "-"): r
        for r in csv.DictReader(open("../../rc4/releases/2026-12-11/markets.csv"))
    }
    paths = sorted(Path("prices").glob("*.csv.gz"))
    require({p.name.split(".")[0] for p in paths} == set(target), "wrong roster")
    info = {}
    forced, discontinuities = {}, {}
    bands, windows = {}, {}
    for line in Path("tape.txt").read_text().splitlines():
        words = line.split()
        if words[0] == "base":
            _, sym, *v = words
            bands[sym] = tuple(map(int, v))
            windows[sym] = [(1754006400, *bands[sym])]
        elif words[0] == "game":
            sym = words[3]
            t = int(words[1])
            r = bands[sym][0]
            windows[sym].append((t, r, r * 88 // 100, (r * 112 + 99) // 100))
            if int(words[5]):
                bands[sym] = tuple(map(int, words[5:8]))
            windows[sym].append((t + 7800, *bands[sym]))
    db.sql("SET TimeZone='UTC'")
    for p in paths:
        name = p.name.split(".")[0]
        db.execute(
            f"""create or replace temp table c as select epoch(openTime)::bigint t,epoch(closeTime)::bigint e,openMicros o,highMicros h,lowMicros l,closeMicros c,referenceMicros r,lowerMicros lo,upperMicros hi,volumeUsd vol from read_csv('{p}',header=true)"""
        )
        n, start, end, distinct, bad = db.sql("""
            select count(*),min(t),max(e),count(distinct t),
            count(*) filter(where (t%300=0 and e=t+300 and lo>0 and lo<r and r<hi
            and lo<=l and l<=least(o,c) and greatest(o,c)<=h and h<=hi and vol>0
            and c is not null and o is not null) is not true) from c""").fetchall()[0]
        require(
            (n, start, end, distinct, bad)
            == (143424, 1754006400, 1797033600, 143424, 0),
            name + " invalid OHLCV or grid",
        )
        breaks = db.sql(
            """select t,prior_c not between lo and hi from
             (select *,lag(c) over(order by t) prior_c from c) where prior_c!=o"""
        ).fetchall()
        discontinuities[name] = {t for t, _ in breaks}
        forced[name] = {t for t, invalid in breaks if invalid}
        gaps = len(breaks)
        if name in windows:
            changes = db.sql("""select t,r,lo,hi from c
                  window w as (order by t) qualify row_number() over w=1 or lo!=lag(lo) over w or hi!=lag(hi) over w or r!=lag(r) over w
                  order by t""").fetchall()
            require(changes == windows[name], name + " timeline mismatch")
        expected = tuple(
            int(Decimal(target[name][k]) * 1000000)
            for k in ["reference", "lower", "upper"]
        )
        require(
            db.sql("select r,lo,hi from c order by t desc limit 1").fetchall()[0]
            == expected,
            name + " final RC4 mismatch",
        )
        if "-" in name:
            x, y = name.split("-")
            query = f"""with legs as (
    select a.openTime, a.openMicros::hugeint ax,b.openMicros::hugeint bx,a.closeMicros::hugeint ac,b.closeMicros::hugeint bc,
    a.referenceMicros::hugeint ar,b.referenceMicros::hugeint br,
    a.lowerMicros::hugeint al,b.lowerMicros::hugeint bl,a.upperMicros::hugeint au,b.upperMicros::hugeint bu
    from 'prices/{x}.csv.gz' a join 'prices/{y}.csv.gz' b using(openTime))
    select count(*) from legs join c on epoch(openTime)=t
    where o=1000000000*ax//bx and c=1000000000*ac//bc and r=1000000000*ar//br
    and lo=least(1000000000*al//br,1000000000*ar*bl//(br*br))
    and hi=greatest((1000000000*au+br-1)//br,(1000000000*ar*bu+br*br-1)//(br*br))"""
            require(db.sql(query).fetchall()[0][0] == n, name + " ratio or band")
        info[name] = {
            "bars": n,
            "boundaryGaps": gaps,
            "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        print(name, gaps, flush=True)
    # A joint projection can move either leg when a related constraint binds.
    for name, times in discontinuities.items():
        component = set(name.split("-"))
        for _ in target:
            for market in target:
                legs = set(market.split("-"))
                if component & legs:
                    component.update(legs)
        allowed = set().union(
            *(v for k, v in forced.items() if component.intersection(k.split("-")))
        )
        require(times <= allowed, name + " gap without a binding constraint")
    result = dict(
        label="SYN",
        methodology="RC4",
        intervalSeconds=300,
        start="2025-08-01T00:00:00Z",
        endExclusive="2026-12-12T00:00:00Z",
        markets=len(info),
        bars=sum(x["bars"] for x in info.values()),
        files=info,
    )
    path = Path("manifest.json")
    if path.exists():
        require(result == json.loads(path.read_text()), "manifest mismatch")
    else:
        path.write_text(json.dumps(result, indent=2) + "\n")
    print(result["bars"], "verified")


if __name__ == "__main__":
    main()
