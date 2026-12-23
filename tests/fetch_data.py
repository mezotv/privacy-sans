"""Downloads test data into tests/data: OpenStreetMap addresses (ODbL) and treebank prose (CC BY-SA)."""
import urllib.request,urllib.parse,json,time,pathlib
DATA=pathlib.Path(__file__).parent/'data'; DATA.mkdir(exist_ok=True)
get=lambda u: urllib.request.urlopen(u).read().decode()
for s in ('dev','test'): (DATA/f'ewt-{s}.iob2').write_text(get(f'https://raw.githubusercontent.com/UniversalNER/UNER_English-EWT/master/en_ewt-ud-{s}.iob2'))
(DATA/'de-prose.txt').write_text('\n'.join(l for l in get('https://raw.githubusercontent.com/UniversalDependencies/UD_German-GSD/master/de_gsd-ud-dev.conllu').splitlines() if l.startswith('# text = ')))
# bbox s,w,n,e ; dev and heldout split by city
B={'dev':{'us':[(39.76,-89.68,39.82,-89.62),(30.25,-97.76,30.29,-97.72)],'uk':[(51.50,-0.16,51.53,-0.10),(53.47,-2.26,53.49,-2.22)],'de':[(52.50,13.36,52.53,13.42),(48.13,11.55,48.15,11.59)],'at':[(48.20,16.35,48.22,16.38)],'fr':[(48.85,2.32,48.87,2.36)],'nl':[(52.36,4.87,52.38,4.90)],'es':[(40.41,-3.71,40.43,-3.69)],'it':[(45.46,9.17,45.48,9.20)]},
'held':{'us':[(47.60,-122.35,47.64,-122.30),(42.34,-71.10,42.37,-71.05),(33.44,-112.09,33.48,-112.03)],'uk':[(55.94,-3.22,55.96,-3.17),(51.44,-2.62,51.47,-2.57),(52.19,0.10,52.22,0.15)],'de':[(53.54,9.97,53.57,10.02),(51.33,12.35,51.35,12.40),(48.77,9.16,48.79,9.20),(50.93,6.93,50.95,6.97)],'at':[(47.06,15.42,47.08,15.45)],'ch':[(47.36,8.52,47.39,8.56)],'fr':[(45.75,4.82,45.77,4.86)],'nl':[(52.08,5.10,52.10,5.13)],'es':[(41.38,2.15,41.40,2.18)],'it':[(41.89,12.47,41.91,12.50)]}}
B|={'final':{'us':[(39.94,-75.18,39.96,-75.14),(45.51,-122.69,45.53,-122.65),(29.94,-90.08,29.97,-90.05)],'uk':[(53.79,-1.56,53.81,-1.52),(55.85,-4.28,55.87,-4.24),(50.71,-1.90,50.73,-1.86)],'de':[(51.04,13.72,51.06,13.76),(49.44,11.06,49.46,11.09),(52.26,10.51,52.27,10.54)],'at':[(47.79,13.03,47.81,13.06)],'fr':[(43.60,1.43,43.61,1.45)],'nl':[(51.91,4.46,51.93,4.49)],'es':[(37.38,-6.00,37.40,-5.98)],'it':[(45.06,7.67,45.08,7.69)]}}
for sp,cs in B.items():
  for c,bs in cs.items():
    out=set()
    for b in bs:
      q=f'[out:json][timeout:60];nwr["addr:housenumber"]["addr:street"]({",".join(map(str,b))});out tags 6000;'
      for ep in ['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter']*3:
        try:
          r=json.load(urllib.request.urlopen(urllib.request.Request(ep,urllib.parse.urlencode({'data':q}).encode(),{'User-Agent':'font-test/1.0'}),timeout=90)); break
        except Exception as e: r=None; time.sleep(4)
      if not r: print('fail',c,b); continue
      for e in r['elements']:
        t=e['tags']; out.add((t['addr:housenumber'],t['addr:street'],t.get('addr:postcode',''),t.get('addr:city',''),t.get('addr:state','')))
    if (DATA/f'{sp}-{c}.json').exists() and not out: continue
    json.dump(sorted(out),open(DATA/f'{sp}-{c}.json','w'),ensure_ascii=False)
    print(sp,c,len(out),len({o[1] for o in out}),flush=True); time.sleep(1)
