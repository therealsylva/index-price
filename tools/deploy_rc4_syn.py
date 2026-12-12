#!/usr/bin/env python3
"""Stage the RC4 SYN archive for native Postgres. Requires an RC4 live catalogue."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import subprocess
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'market-history/rc4-syn'
RELEASE = ROOT / 'rc4/releases/2026-12-11'
PSQL = ['runuser', '-u', 'postgres', '--', 'psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-d', 'blackbook_production']

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def quote(s):
    return "'" + str(s).replace("'", "''") + "'"

def ms(t):
    return int(datetime.fromisoformat(t.replace('Z','+00:00')).timestamp()) * 1000

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--backup', type=Path, help='Pre-migration pg_dump custom-format archive')
    args = p.parse_args()
    manifest_bytes = (ARCHIVE / 'manifest.json').read_bytes()
    m = json.loads(manifest_bytes)
    sha = hashlib.sha256(manifest_bytes).hexdigest()
    expected = {r['symbol']: r for r in csv.DictReader((RELEASE / 'markets.csv').open())}
    require(m['methodology']=='RC4' and m['intervalSeconds']==300 and len(expected)==m['markets']==37, 'unexpected archive')
    for s, v in m['files'].items():
        path = ARCHIVE / 'prices' / (s+'.csv.gz')
        require(hashlib.sha256(path.read_bytes()).hexdigest()==v['sha256'], 'checksum mismatch: '+s)
    require(set(m['files'])=={s.replace('/','-') for s in expected}, 'roster mismatch')
    raw = subprocess.check_output(PSQL+['-Atc','SELECT public.list_active_market_publications()'], text=True)
    live = json.loads(raw)
    active = {r['symbol']:r for r in live}
    missing = sorted(set(expected)-set(active)); extra = sorted(set(active)-set(expected))
    require(not missing and not extra and len(live)==37, f'Live roster must migrate first. Missing: {missing}, extra: {extra}')
    rows = {}
    for s,r in expected.items():
        a=active[s]
        want=[int(Decimal(r[k])*1000000) for k in ('reference','lower','upper')]
        got=[int(a[k]) for k in ('referenceTicks','lowerTicks','upperTicks')]
        require(got==want and a.get('phase')!='kickoff', f'RC4 reference/bands not installed: {s}')
        rows[s]=a['entityId']
    require(len(set(rows.values()))==37, 'duplicate live entity IDs')
    print(f'Archive verified: {m["bars"]} bars, 37 matching RC4 contracts',flush=True)
    if not args.apply:
        return
    require(args.backup is not None and args.backup.is_file(), '--apply requires --backup')
    subprocess.run(['pg_restore','--list',str(args.backup)],stdout=subprocess.DEVNULL,check=True)
    # A single transaction creates a new archive, checks it, then switches the pointer.
    # Legacy daily chart overlays are removed for the migrated entities only; uploads
    # remain as audit records. Synthetic volume is retained in the CSV and excluded
    # from the imported archive, which otherwise treats it as trading turnover.
    for unit in ('blackbook-api.service','blackbook-maker.service'):
        require(subprocess.check_output(['systemctl','show',unit,'-p','ActiveState','--value'],text=True).strip()=='inactive',unit+' must be stopped')
    conn = subprocess.Popen(PSQL, stdin=subprocess.PIPE, text=True)
    w=conn.stdin
    try:
        def sql(s):
            w.write(s+'\n')
        sql('BEGIN; SET LOCAL statement_timeout=0; SET LOCAL lock_timeout=\'10s\';')
        sql('SELECT pg_advisory_xact_lock(hashtextextended(\'market-price-history\',0));')
        sql('LOCK TABLE private.current_market_publications, private.daily_price_history_bars IN SHARE ROW EXCLUSIVE MODE;')
        for s,e in rows.items():
            a=active[s]; sql("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM private.current_market_publications WHERE market_id="+quote(a['marketId'])+" AND publication->>'marketHash'="+quote(a['marketHash'])+") THEN RAISE EXCEPTION 'market fence changed'; END IF; END $$;")
        sql('DO $$ BEGIN IF EXISTS(SELECT 1 FROM private.clob_trades) OR EXISTS(SELECT 1 FROM private.position_lots) OR EXISTS(SELECT 1 FROM private.trade_settlements) THEN RAISE EXCEPTION \'Trading history exists; aborting replacement\'; END IF; END $$;')
        sql('INSERT INTO private.market_price_history_releases(manifest_hash,manifest_text,starts_at,ends_at) VALUES('+','.join([quote(sha),quote(manifest_bytes.decode()),str(ms(m['start'])),str(ms(m['endExclusive']))])+') ON CONFLICT DO NOTHING;')
        sql('CREATE TEMP TABLE rc4_import(symbol text,entity_id text,expected bigint,csv_hash text) ON COMMIT DROP;')
        for s,e in rows.items():
            v=m['files'][s.replace('/','-')]
            sql('INSERT INTO rc4_import VALUES('+','.join([quote(s),quote(e),str(v['bars']),quote(v['sha256'])])+');')
        sql('INSERT INTO private.market_price_history_instruments(manifest_hash,entity_id,symbol,csv_hash) SELECT '+quote(sha)+',entity_id,symbol,csv_hash FROM rc4_import ON CONFLICT DO NOTHING;')
        sql('DELETE FROM private.market_price_history_bars WHERE manifest_hash='+quote(sha)+';')
        for s,e in rows.items():
            path=ARCHIVE/'prices'/(s.replace('/','-')+'.csv.gz')
            sql('COPY private.market_price_history_bars(manifest_hash,entity_id,time_ms,end_ms,open_micros,high_micros,low_micros,close_micros,reference_micros,lower_micros,upper_micros) FROM STDIN WITH (FORMAT csv);')
            with gzip.open(path,'rt',newline='') as f:
                r=csv.reader(f)
                require(next(r)==['openTime','closeTime','openMicros','highMicros','lowMicros','closeMicros','referenceMicros','lowerMicros','upperMicros','nextMatchId','regime','volumeUsd'],'invalid header')
                out=csv.writer(w,lineterminator='\n')
                prior=ms(m['start']); count=0
                for row in r:
                    t,end=ms(row[0]),ms(row[1])
                    require(t==prior and end==t+300000,'invalid grid: '+s)
                    out.writerow([sha,e,t,end,*[int(x) for x in row[2:9]]])
                    prior=end; count+=1
                require(count==m['files'][s.replace('/','-')]['bars'] and prior==ms(m['endExclusive']),'incomplete series: '+s)
            sql('\\.')
            print('Staged',s,count,flush=True)
        sql('DO $$ BEGIN IF EXISTS (SELECT 1 FROM rc4_import i LEFT JOIN (SELECT entity_id,count(*) n FROM private.market_price_history_bars WHERE manifest_hash='+quote(sha)+' GROUP BY entity_id) b USING(entity_id) WHERE b.n IS DISTINCT FROM i.expected) THEN RAISE EXCEPTION \'archive count mismatch\'; END IF; END $$;')
        sql('DELETE FROM private.daily_price_history_bars d USING rc4_import i WHERE d.entity_id=i.entity_id;')
        sql('INSERT INTO private.active_market_price_history(singleton,manifest_hash) VALUES (true,'+quote(sha)+') ON CONFLICT(singleton) DO UPDATE SET manifest_hash=excluded.manifest_hash;')
        sql('COMMIT; SELECT public.market_price_history_status();')
        w.close()
        require(conn.wait()==0,'SQL failed')
    except BaseException:
        if conn.poll() is None:
            conn.kill()
        conn.wait()
        raise

if __name__=='__main__':
    main()
