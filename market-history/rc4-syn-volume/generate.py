import csv,gzip,io,random,math,datetime as dt
symbols=["ACM/INT","ACM","ARS/CHE","ARS","ATM","BAR/RMD","BAR","BAY/BVB","BAY","BJL","BRUNO","BVB","CHE","DEM","HLD/MBP","HLD","INT","JUV","KANE","LIV","LMY/RAPH","LMY","MBP/VJR","MBP","MCI/MUN","MCI","MUN","MUS","OLI","PAL","PSG","RAPH","RMD","ROD","SAKA","TOT","VJR"]
rand=random.Random(20261212)
start=dt.datetime(2026,12,12,tzinfo=dt.timezone.utc)
base=[rand.uniform(50,450) * (.45 if '/' in x else 1) for x in symbols]
state=[1.0]*37
for week in range(3):
    dest=f'SYN-volume-{(start+dt.timedelta(days=week*7)).date()}.csv.gz'
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['openTimeUTC',*symbols])
    for i in range(2016):
        t=start+dt.timedelta(minutes=(week*2016+i)*5)
        if i%288==0:
            peak=[rand.randrange(14*12,22*12) if rand.random()<.32 else -500 for x in symbols]
        row=[t.strftime('%Y-%m-%dT%H:%M:%SZ')]
        for j,x in enumerate(symbols):
            state[j]=state[j]*.84+.16*rand.lognormvariate(-.15,.55)
            activity=.25+1.25*math.exp(-((t.hour+t.minute/60-18)/5.8)**2)+3*math.exp(-((i%288-peak[j])/14)**2)
            row.append(round(base[j]*state[j]*activity*rand.lognormvariate(-.12,.49)))
        w.writerow(row)
    open(dest,'wb').write(gzip.compress(out.getvalue().encode(),mtime=0))
    rows=list(csv.reader(gzip.open(dest,'rt')))
    assert len(rows)==2017 and all(len(x)==38 for x in rows)
    print(dest,rows[1][0],rows[-1][0])