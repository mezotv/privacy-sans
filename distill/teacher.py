"""Privacy Filter as teacher: character labels for a list of lines."""
import torch, numpy as np
from transformers import AutoModelForTokenClassification, AutoTokenizer
REV="7ffa9a043d54d1be65afb281eddf0ffbe629385b"; N="openai/privacy-filter"
tok=AutoTokenizer.from_pretrained(N,revision=REV); dev="mps" if torch.backends.mps.is_available() else "cpu"
model=AutoModelForTokenClassification.from_pretrained(N,revision=REV,dtype=torch.float32).to(dev).eval()
MAP={"private_address":"a","private_person":"p","private_email":"c","private_phone":"c","private_date":"d","account_number":"i","secret":"s","private_url":"u"}
id2=[("-" if v=="O" else MAP[v[2:]]) for _,v in sorted(model.config.id2label.items(),key=lambda x:int(x[0]))]
CL="-apcdisu"; M=torch.zeros(len(id2),len(CL),device=dev)
for i,c in enumerate(id2): M[i,CL.index(c)]=1
@torch.no_grad()
def label(lines,budget=12000):
    order=sorted(range(len(lines)),key=lambda i:len(lines[i])); out=[None]*len(lines); i=0
    while i<len(order):
        L=[]; 
        while i<len(order) and (len(L)+1)*(len(lines[order[i]])//3+8)<=budget and len(L)<256: L.append(order[i]); i+=1
        if not L: L=[order[i]]; i+=1
        e=tok([lines[j] for j in L],return_tensors="pt",padding=True,return_offsets_mapping=True); off=e.pop("offset_mapping").numpy()
        p=(model(**e.to(dev)).logits.softmax(-1)@M).float().cpu().numpy()
        for r,j in enumerate(L):
            s=lines[j]; o=["-"]*len(s); c=np.zeros(len(s))
            for (a,b),q in zip(off[r],p[r]):
                k=int(q.argmax())
                for x in range(a,min(b,len(s))): o[x]=CL[k]; c[x]=q[k]
            for x in range(len(s)):
                if s[x]==" " and (x==0 or x+1>=len(s) or o[x-1]!=o[x+1]): o[x]="-"
            out[j]="".join(o)
    return out
