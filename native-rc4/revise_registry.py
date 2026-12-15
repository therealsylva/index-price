#!/usr/bin/env python3
"""RC4 native registry migration: preserve retained IDs; bootstrap new pairs."""
import argparse,csv,hashlib,json,os,re,subprocess,time,urllib.request,urllib.error,urllib.parse
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BACKEND=Path('/opt/blackbook/index-backend')
CONFIG=Path('/etc/blackbook/native.json')
ENV=CONFIG.with_name('native.env')
RETIRED=BACKEND/'apps/api/src/retired-markets.js'
PSQL=['runuser','-u','postgres','--','psql','-X','-q','-v','ON_ERROR_STOP=1','-d','blackbook_production']
OLD_PAIRS={frozenset(s.split('/')) for s in ('BAR/RMD','MUN/MCI','INT/ACM','BAY/BVB','ARS/CHE','MBP/HLD','MBP/LMY','VJR/RAPH')}
MARKER="const ids=new Set([`football:usd:${hash}`,`football:${hash}`]);"
PATCH=MARKER+"\nfor(const id of JSON.parse(process.env.BLACKBOOK_RETIRED_MARKET_IDS_JSON??'[]'))ids.add(id);"
def check(x,msg):
    if not x:raise RuntimeError(msg)
def db(query):
    return subprocess.check_output(PSQL+['-Atc',query],text=True).strip()
def run(*args):
    subprocess.run(args,check=True)
def quoted(s):return "'"+s.replace("'","''")+"'"
def ticks(row):return tuple(str(int(Decimal(row[k])*1000000)) for k in ('reference','lower','upper'))
def live_ticks(row):return tuple(str(row[k]) for k in ('referenceTicks','lowerTicks','upperTicks'))
def make_plan(config,live,target):
    old=json.loads(config['BLACKBOOK_MARKETS_JSON'])
    by={m['symbol']:m for m in old}
    pubs={m['symbol']:m for m in live}
    check(len(by)==len(old)==len(live)==len(pubs) and set(by)==set(pubs),'configuration and database differ')
    check(all(by[s]['marketId']==pubs[s]['marketId'] and by[s]['entityId']==pubs[s]['entityId'] for s in by),'identity mismatch')
    base={s for s in target if '/' not in s}
    check(base<=by.keys() and not (set(by)-base-{'OSI'}-{s for s in by if '/' in s}),'unexpected base roster')
    check(all(frozenset(s.split('/')) in OLD_PAIRS or s in target for s in by if '/' in s),'unexpected pair')
    result=[];new=[];retired=[pubs[s] for s in sorted(set(by)-set(target))]
    template=next(m for m in old if '/' in m['symbol'])
    existing_ids={m['marketId'] for m in old}
    for s,row in target.items():
        if s in by:
            check(live_ticks(pubs[s])==ticks(row),'RC4 bands are not installed: '+s)
            result.append(by[s]);continue
        check('/' in s,'missing base '+s)
        a,b=s.split('/')
        entity='pair:'+s.lower().replace('/','-')
        market='football:usd:'+hashlib.sha256(entity.encode()).hexdigest()[:24]
        check(market not in existing_ids,'new market ID collision')
        item={k:template[k] for k in ('initialMarginPpm','maintenanceMarginPpm','quoteMinorPerIndexUnitPerLot') if k in template}
        item.update(symbol=s,entityId=entity,marketId=market,numeratorEntityId=by[a]['entityId'],denominatorEntityId=by[b]['entityId'])
        result.append(item);new.append(item)
    check(len(result)==37 and len({m['marketId'] for m in result})==37,'invalid target')
    return result,retired,new

def write_atomic(path,content):
    stat=path.stat()
    tmp=path.with_name(path.name+'.rc4-tmp')
    with tmp.open('wb') as f:f.write(content)
    os.chmod(tmp,stat.st_mode & 0o777)
    os.chown(tmp,stat.st_uid,stat.st_gid)
    os.replace(tmp,path)

def snapshot(c,market):
    req=urllib.request.Request(c['TRADING_RUNTIME_URL'].rstrip('/')+'/v1/markets/'+market+'/snapshot',headers={'Authorization':'Bearer '+c['TRADING_RUNTIME_TOKEN']})
    try:
        with urllib.request.urlopen(req,timeout=10) as f:return json.load(f)
    except urllib.error.HTTPError as e:
        if e.code==404:return None
        raise

def empty_books(config,retired,new):
    for m in retired:
        s=snapshot(config,m['marketId'])
        check(s is not None and s.get('status')=='RUNNING' and s.get('marketHash')==m['marketHash'] and s.get('marketVersion')==m['marketVersion'],'runtime fence mismatch '+m['symbol'])
        check(s.get('bids')==[] and s.get('asks')==[],'cancel resting orders first: '+m['symbol'])
    for m in new:check(snapshot(config,m['marketId']) is None,'new market already exists: '+m['symbol'])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--backup',type=Path)
    args=parser.parse_args()
    config=json.loads(CONFIG.read_text())
    database=urllib.parse.urlparse(config['DATABASE_URL'])
    runtime=urllib.parse.urlparse(config['TRADING_RUNTIME_URL'])
    check(config.get('BLACKBOOK_MODE')=='production' and database.hostname=='127.0.0.1' and database.path=='/blackbook_production' and runtime.hostname in ('127.0.0.1','localhost','::1'),'unexpected native environment')
    archive=ROOT/'rc4/releases/2026-12-11/markets.csv'
    target={r['symbol']:r for r in csv.DictReader(archive.open())}
    check(len(target)==37,'bad RC4 roster')
    methodology=db("select r.manifest_text::jsonb->>'methodologyVersion' from private.active_index_price_release a join private.index_price_releases r using(manifest_hash)")
    check(methodology=='RC4','apply reference migration first')
    live=json.loads(db('SELECT public.list_active_market_publications()'))
    plan,retired,new=make_plan(config,live,target)
    print(json.dumps({'retire':[m['symbol'] for m in retired],'create':[m['symbol'] for m in new],'retain':len(plan)-len(new),'total':len(plan)},indent=2),flush=True)
    guard="""DO $$ BEGIN
    IF EXISTS(SELECT 1 FROM private.clob_trades) OR EXISTS(SELECT 1 FROM private.position_lots) OR EXISTS(SELECT 1 FROM private.trade_settlements)
      THEN RAISE EXCEPTION 'trade or position history exists'; END IF;
    IF EXISTS(SELECT 1 FROM private.trading_commands WHERE state IN ('waiting','queued','executing'))
      OR EXISTS(SELECT 1 FROM private.market_publication_jobs WHERE state<>'complete')
      THEN RAISE EXCEPTION 'pending commands or publications'; END IF;
    END $$;"""
    db(guard)
    empty_books(config,retired,new)
    check(subprocess.check_output(['systemctl','show','blackbook-maker.service','-p','ActiveState','--value'],text=True).strip()=='inactive','stop maker first')
    if not args.apply:return
    if not retired and not new:
        print('Already migrated');return
    check(args.backup and args.backup.is_file(),'database backup required')
    subprocess.run(['pg_restore','--list',str(args.backup)],stdout=subprocess.DEVNULL,check=True)
    original={p:p.read_bytes() for p in (CONFIG,ENV,RETIRED)}
    code=original[RETIRED].decode()
    check(PATCH in code or (code.count(MARKER)==1 and 'BLACKBOOK_RETIRED_MARKET_IDS_JSON' not in code),'installed retirement guard differs; abort')
    updated=dict(config)
    updated['BLACKBOOK_MARKETS_JSON']=json.dumps(plan,separators=(',',':'))
    previously=json.loads(config.get('BLACKBOOK_RETIRED_MARKET_IDS_JSON','[]'))
    updated['BLACKBOOK_RETIRED_MARKET_IDS_JSON']=json.dumps(sorted(set(previously+[m['marketId'] for m in retired])),separators=(',',':'))
    if 'MAKER_MARKETS_JSON' in config and config.get('MAKER_ALL_MARKETS')!='1':
        ids=json.loads(config['MAKER_MARKETS_JSON'])
        check(isinstance(ids,list) and all(isinstance(i,str) for i in ids),'unexpected maker configuration')
        retired_ids={m['marketId'] for m in retired}
        updated['MAKER_MARKETS_JSON']=json.dumps([i for i in ids if i not in retired_ids]+[m['marketId'] for m in new])
    if config.get('BLACKBOOK_CSV_PRICING_MARKETS') and config['BLACKBOOK_CSV_PRICING_MARKETS']!='*':
        updated['BLACKBOOK_CSV_PRICING_MARKETS']=','.join(target)
    env=original[ENV].decode()
    for k,v in updated.items():
        if config.get(k)==v:continue
        check('\n' not in str(v),'invalid environment value')
        line=k+'="'+str(v).replace('\\','\\\\').replace('"','\\"')+'"'
        pattern=r'^'+re.escape(k)+r'=.*$'
        env=re.sub(pattern,lambda _:line,env,flags=re.M) if re.search(pattern,env,re.M) else env.rstrip()+'\n'+line+'\n'
    backup_dir=args.backup.parent/'registry-original'
    backup_dir.mkdir(mode=0o700,exist_ok=False)
    for p,b in original.items():(backup_dir/p.name).write_bytes(b)
    run('systemctl','stop','blackbook-api.service')
    try:
        check(json.loads(db('SELECT public.list_active_market_publications()'))==live,'registry changed after stopping API')
        empty_books(config,retired,new)
        write_atomic(RETIRED,(code if PATCH in code else code.replace(MARKER,PATCH)).encode())
        write_atomic(CONFIG,(json.dumps(updated)+'\n').encode())
        write_atomic(ENV,env.encode())
        ids=','.join(quoted(m['marketId']) for m in retired)
        statement="BEGIN; LOCK TABLE private.current_market_publications,private.market_publication_jobs,private.trading_commands,private.clob_trades,private.position_lots,private.trade_settlements IN ACCESS EXCLUSIVE MODE; "+guard+" DELETE FROM private.current_market_publications WHERE market_id IN ("+ids+"); COMMIT;"
        if retired:db(statement)
    except BaseException:
        # Restore only if the database proves that the old registry is intact.
        try: unchanged=json.loads(db('SELECT public.list_active_market_publications()'))==live
        except Exception: unchanged=False
        if unchanged:
            for p,b in original.items():write_atomic(p,b)
        raise
    run('systemctl','start','blackbook-api.service')
    for _ in range(90):
        try:
            with urllib.request.urlopen('http://127.0.0.1:3000/ready',timeout=5) as f:ready=json.load(f)
            if len(ready.get('markets',[]))==37 and all(x['status']=='ready' for x in ready['markets']):break
        except Exception:pass
        time.sleep(2)
    else:raise RuntimeError('API market bootstrap incomplete; keep maker paused')
    final=json.loads(db('SELECT public.list_active_market_publications()'))
    check(len(final)==37 and {m['symbol']:live_ticks(m) for m in final}=={s:ticks(r) for s,r in target.items()},'new catalogue verification failed')
    print('37/37 RC4 markets verified. Maker remains stopped.')
if __name__=='__main__':main()
