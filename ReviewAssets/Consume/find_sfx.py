import sys,time; sys.path.insert(0,"."); import fetch_audio as F
Q={"eat_tear":("tearing raw meat",0.2,8),"eat_chew":("chewing meat mouth",0.3,20),"swallow":("swallow gulp throat",0.1,4),
   "water_scoop":("hands scoop water",0.3,10),"drink_sip":("slurp water drinking",0.3,8),"water_drip":("water drips into pond",0.3,10)}
for k,(q,lo,hi) in Q.items():
    r=[x for x in F.search(q) if lo<=x["dur"]<=hi and not F.BAD.search(x["title"])]
    print(k,"|"," ; ".join(f"{x['id']} {x['title'][:50]} ({x['dur']:.1f}s)" for x in r[:8])); time.sleep(3)
