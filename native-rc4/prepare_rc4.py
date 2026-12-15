"""Convert the approved compact RC4 release into the native public-price wire format."""
import math, csv, gzip, hashlib, json, sys
from decimal import Decimal
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
DAY='2026-12-14'
ASOF='2026-12-15T00:00:00.000Z'
HORIZON='2026-12-18T00:00:00.000Z'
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
    release=rc4/'releases'/DAY
    pointer=json.loads((rc4/'current.json').read_text())
    assert pointer['methodology']=='RC4' and pointer['asOf']==DAY
    for n,h in pointer['sha256'].items():
        assert digest((release/n).read_bytes())==h,n
    metadata=Path(__file__).with_name('metadata.csv.gz')
    assert digest(metadata.read_bytes())==META_SHA
    with gzip.open(metadata,'rt') as f:
        meta={r['entity_id']:r for r in csv.DictReader(f)}
    with gzip.open(release/'prices.csv.gz','rt') as f:
        prices=list(csv.DictReader(f))
    assert pointer['games']==29667 and pointer['sha256']['prices.csv.gz']=='3e6cd0a4e613a19a37df3619db23db5f9e6404c9b84c5e9aa8ca64257e0b741a'
    assert len(prices)==len({r['entity_id'] for r in prices})==24684
    # Carry the verified catalogue forward one published snapshot at a time.
    prior={}
    for day in ['2026-12-11','2026-12-12',DAY]:
        with gzip.open(rc4/'releases'/day/'prices.csv.gz','rt') as f:
            current={r['entity_id']:r for r in csv.DictReader(f)}
        assert set(prior)<=set(current) and set(meta)<=set(current)
        for key,row in current.items():
            if day=='2026-12-11': continue
            old=prior.get(key)
            if old==row: continue
            r=micros(row,'reference')
            m=meta.get(key)
            prev=micros(old,'reference') if old else None
            meta[key]=dict(name=m['name'] if m else key,matches=int(m['matches'])+1 if m else 1,
                           date=row['last_played'],previous_micros=prev,
                           delta_log_ppm=round(math.log(r/prev)*1000000) if prev else None)
        prior=current
    snapshots=[];moves=[]
    for row in sorted(prices,key=lambda r:r['entity_id']):
        key=row['entity_id'];m=meta[key]
        r,lo,hi=(micros(row,k) for k in ('reference','lower','upper'))
        assert 0<lo<r<hi and m['date']==row['last_played']
        version=int(m['matches']);at=m['date']+'T23:59:59Z'
        snapshots.append(commit(dict(entityId=key,displayName=m['name'],kind='CLUB' if key.startswith('club:') else 'PLAYER',status='AVAILABLE',referenceMicros=r,lowerMicros=lo,upperMicros=hi,densityPpm=1000000,version=version,asOf=ASOF,bandAsOf=ASOF,bandHorizonEnd=HORIZON,lastSportingEventAt=at)))
        if m['previous_micros'] is None: continue
        moves.append(commit(dict(entityId=key,asOf=at,version=version,previousReferenceMicros=int(m['previous_micros']),newReferenceMicros=r,logReturnPpm=int(m['delta_log_ppm']))))
    dest=out/'football'/DAY
    dest.mkdir(parents=True,exist_ok=False)
    files=[]
    for kind,rows in [('SNAPSHOT',snapshots),('MOVEMENTS',moves)]:
        for n in range(0,len(rows),1000):
            name=f'{kind.lower()}-{n//1000:03d}.json'
            shard=rows[n:n+1000]
            h=write(dest/name,dict(schema='blackbook.index.price-publication.v1',kind=kind,rows=shard))
            files.append(dict(name=name,kind=kind,rows=len(shard),sha256=h))
    m=dict(schema='blackbook.index.price-manifest.v1',status='CANONICAL_PRICE_PUBLICATION',methodologyVersion='RC4',bandPolicyVersion='blackbook-football-band-v3',asOf=ASOF,bandHorizonHours=72,bandHorizonEnd=HORIZON,automaticReferenceMovement=False,friendliesIncluded=False,snapshotRows=len(snapshots),movementRows=len(moves),changedEntities=len(snapshots),snapshotId='rc4-2026-12-14',source='Approved RC4 replay; latest release-to-release movements',files=files)
    h=write(dest/'manifest.json',m)
    write(out/'football/current.json',dict(schema='blackbook.index.price-pointer.v1',publication=DAY,asOf=ASOF,manifest=f'football/{DAY}/manifest.json',manifestSha256=h))
    print(h, len(snapshots),len(moves))

if __name__=='__main__':
    main()
