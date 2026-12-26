import sys,time; sys.path.insert(0,"."); import fetch_audio as F
for q in ["meat rip","flesh tear","bite apple crunch","chewing","eating food mouth","hand water splash small","water cupped hands","water drops","dripping water"]:
    r=[x for x in F.search(q) if 0.2<=x["dur"]<=30 and not F.BAD.search(x["title"])]
    print(q,"|"," ; ".join(f"{x['id']} {x['title'][:45]} ({x['dur']:.1f}s)" for x in r[:8])); time.sleep(3)
