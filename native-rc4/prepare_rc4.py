"""Convert the approved compact RC4 release into the native public-price wire format."""
import math, csv, gzip, hashlib, json, sys
from decimal import Decimal
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'tools'))
from update import verify
from datetime import date, timedelta

# metadata.csv.gz describes this initial snapshot only.
BASELINE = '2026-12-11'
META_SHA='74c650a8a17468402d0f937889e6e3288e49bcda0b1dee299a84affba026b0d8'

def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',', ':'),ensure_ascii=False)+'\n'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write(path,obj):
    data=encode(obj).encode()
    path.write_bytes(data)
    return digest(data)

def commit(r):
    return {**r,'priceHash':digest(encode(r).encode())}

def micros(r,k):
    return int(Decimal(r[k])*1000000)

def main():
    out=Path(sys.argv[1])
    rc4=BASE/'rc4'
    pointer = verify()
    day = date.fromisoformat(pointer['asOf'])
    if day.isoformat() != pointer['asOf'] or day.isoformat() < BASELINE:
        raise ValueError('Invalid publication day')
    asof = (day + timedelta(days=1)).isoformat() + 'T00:00:00.000Z'
    horizon = (day + timedelta(days=4)).isoformat() + 'T00:00:00.000Z'
    releases = rc4 / 'releases'
    release = releases / day.isoformat()
    summary = json.loads((release / 'summary.json').read_text())
    if summary['games'] != pointer['games'] or summary['last'] != pointer['asOf']:
        raise ValueError('Release summary disagrees with current.json')
    metadata=Path(__file__).with_name('metadata.csv.gz')
    if digest(metadata.read_bytes()) != META_SHA:
        raise ValueError('Invalid baseline metadata')
    with gzip.open(metadata,'rt') as f:
        meta={r['entity_id']:r for r in csv.DictReader(f)}
    # Preserve versions for entities unchanged since an intermediate release.
    prior = {}
    folders = sorted(d for d in releases.glob('????-??-??')
                     if d.is_dir() and BASELINE <= d.name <= release.name)
    if not folders or folders[0].name != BASELINE:
        raise ValueError('Missing metadata baseline')
    for folder in folders:
        with gzip.open(folder / 'prices.csv.gz', 'rt') as f:
            rows = list(csv.DictReader(f))
        current = {r['entity_id']:r for r in rows}
        if len(rows) != len(current) or not prior.keys() <= current.keys():
            raise ValueError(f'Duplicate or missing entities in {folder.name}')
        if folder.name == BASELINE:
            if meta.keys() != current.keys():
                raise ValueError('Baseline catalogue mismatch')
            prior = current
            continue
        for key,row in current.items():
            old=prior.get(key)
            if old==row: continue
            r=micros(row,'reference')
            m=meta.get(key)
            prev=micros(old,'reference') if old else None
            meta[key]=dict(name=m['name'] if m else key,matches=int(m['matches'])+1 if m else 1,
                           date=row['last_played'],previous_micros=prev,
                           delta_log_ppm=round(math.log(r/prev)*1000000) if prev else None)
        prior=current
    prices = prior.values()
    for kind in ('club', 'player'):
        if sum(k.startswith(kind + ':') for k in prior) != summary[kind + 's']:
            raise ValueError(f'Incorrect {kind} count')
    if len(prior) != summary['clubs'] + summary['players']:
        raise ValueError('Unknown entity type')
    snapshots=[];moves=[]
    for row in sorted(prices,key=lambda r:r['entity_id']):
        key=row['entity_id'];m=meta[key]
        r,lo,hi=(micros(row,k) for k in ('reference','lower','upper'))
        if not 0 < lo < r < hi or m['date'] != row['last_played'] or date.fromisoformat(m['date']) > day:
            raise ValueError(f'Invalid band or event date for {key}')
        version=int(m['matches']);at=m['date']+'T23:59:59Z'
        snapshots.append(commit(dict(entityId=key,displayName=m['name'],kind='CLUB' if key.startswith('club:') else 'PLAYER',status='AVAILABLE',referenceMicros=r,lowerMicros=lo,upperMicros=hi,densityPpm=1000000,version=version,asOf=asof,bandAsOf=asof,bandHorizonEnd=horizon,lastSportingEventAt=at)))
        if m['previous_micros'] is None: continue
        moves.append(commit(dict(entityId=key,asOf=at,version=version,previousReferenceMicros=int(m['previous_micros']),newReferenceMicros=r,logReturnPpm=int(m['delta_log_ppm']))))
    dest=out/'football'/day.isoformat()
    dest.mkdir(parents=True,exist_ok=False)
    files=[]
    for kind,rows in [('SNAPSHOT',snapshots),('MOVEMENTS',moves)]:
        for n in range(0,len(rows),1000):
            name=f'{kind.lower()}-{n//1000:03d}.json'
            shard=rows[n:n+1000]
            h=write(dest/name,dict(schema='blackbook.index.price-publication.v1',kind=kind,rows=shard))
            files.append(dict(name=name,kind=kind,rows=len(shard),sha256=h))
    m=dict(schema='blackbook.index.price-manifest.v1',status='CANONICAL_PRICE_PUBLICATION',methodologyVersion='RC4',bandPolicyVersion='blackbook-football-band-v3',asOf=asof,bandHorizonHours=72,bandHorizonEnd=horizon,automaticReferenceMovement=False,friendliesIncluded=False,snapshotRows=len(snapshots),movementRows=len(moves),changedEntities=len(snapshots),snapshotId=f'rc4-{day}',sourcePricesSha256=pointer['sha256']['prices.csv.gz'],source='Approved RC4 replay; latest release-to-release movements',files=files)
    h=write(dest/'manifest.json',m)
    write(out/'football/current.json',dict(schema='blackbook.index.price-pointer.v1',publication=day.isoformat(),asOf=asof,manifest=f'football/{day.isoformat()}/manifest.json',manifestSha256=h))
    print(h, len(snapshots),len(moves))

if __name__=='__main__':
    main()
