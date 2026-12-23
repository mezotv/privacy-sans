"""macOS only, needs hb-shape: Apple CoreText must shape every case exactly like HarfBuzz. Fails on empty output."""
import subprocess,sys,ast
from concurrent.futures import ThreadPoolExecutor as T
sys.path.insert(0,'tests')
src=open('tests/cases.py').read().split('\nbad = 0')[0]; g={}; exec(src,g)
texts=[t for t,_ in g['YES']]+list(g['NO'])
def sh(a):
    f,s,t=a; r=subprocess.run(['hb-shape','--shaper='+s,'--no-positions','--no-glyph-names',f,'-u',','.join('%04X'%ord(c) for c in t)],capture_output=True,text=True)
    assert r.returncode==0 and r.stdout.strip(),(r.returncode,r.stderr[:300]); return r.stdout.strip()
for f in ('dist/PrivacySans-Regular.ttf','dist/PrivacySansRedacted-Regular.ttf'):
    with T(6) as p: a=list(p.map(sh,[(f,'ot',t) for t in texts])); b=list(p.map(sh,[(f,'coretext',t) for t in texts]))
    d=[(t,x,y) for t,x,y in zip(texts,a,b) if x!=y]; print(f,len(texts)-len(d),'/',len(texts),'identical'); [print(*z,sep='\n  ') for z in d[:4]]
    if d: sys.exit(1)
