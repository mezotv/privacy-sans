import sys,json; import teacher as T
en,de=json.load(open('distill/en.json')),json.load(open('distill/de.json')); f=open('distill/labels.jsonl','a')
for k in range(0,40):
    for lang,L,n in (('en',en,2000),('de',de,700)):
        L=L[k*n:(k+1)*n]
        for s,t in zip(L,T.label(L,24000)): f.write(json.dumps([lang,s,t],ensure_ascii=False)+'\n')
    f.flush(); print(k,flush=True)
