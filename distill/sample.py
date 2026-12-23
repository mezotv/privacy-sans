import sys,pyarrow.parquet as pq,re,json,random
from huggingface_hub import HfFileSystem
fs=HfFileSystem(); lang,path,n=sys.argv[1],sys.argv[2],int(sys.argv[3]); random.seed(3); lines=[]
f=pq.ParquetFile(fs.open(path,block_size=2**22)); print(f.num_row_groups,f.metadata.row_group(0).num_rows)
g=0
while len(lines)<n and g<f.num_row_groups:
    for t in f.read_row_group(g,columns=['text'])['text'].to_pylist():
        ls=[x.strip() for l in t.split('\n') for x in re.split(r'(?<=[a-zäöüß][.!?])\s+(?=[A-ZÄÖÜ])',l)]; ls=[l for l in ls if 15<len(l)<260 and re.search('[A-Z]',l)]
        random.shuffle(ls); lines+=ls[:12]        # few lines per page for variety
    g+=1
lines=list(dict.fromkeys(lines)); random.shuffle(lines); json.dump(lines[:n],open(f'distill/{lang}.json','w'),ensure_ascii=False); print(lang,len(lines))
