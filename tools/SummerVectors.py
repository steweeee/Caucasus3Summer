"""Векторная основа двух карт. Храним только геометрию, класс и подписи."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
draft=root/'Version012'
draft.mkdir(exist_ok=True)
stage=draft/'Prepared'
prev=draft/'Previous'
import requests,time
def osmquery(query):
 r=requests.get('https://overpass-api.de/api/interpreter',params={'data':'[out:json][timeout:85];'+query},headers={'User-Agent':'Caucasus3Summer/0.12 (local landscape editor; https://github.com/steweeee/Caucasus3Summer)'},timeout=110)
 r.raise_for_status()
 return r.json()['elements']

def download():
    box='(41.41,39.39,44.72,48.76)'
    for name1,expr in [('places','node[place~"^(city|town|village)$"]'),('major','way[highway~"^(motorway|trunk|primary)$"]'),('minor','way[highway=secondary]'),('rivers','way[waterway=river]'),('rails','way[railway=rail][!service]'),('lake','way[natural=water][name][water~"^(lake|reservoir)$"]')]:
        path=draft/(name1+'.json')
        if path.exists():continue
        for n in range(3):
            try:
                raw=osmquery(expr+box+(';out tags center qt;' if name1=='places' else ';out geom qt;'))
                assert len(raw)>1
                break
            except Exception as e:
                print(name1,type(e).__name__,flush=True)
                if n==2:raise
                time.sleep(7+n*8)
        data=[]
        for item in raw:
            tag=item.get('tags',{})
            if name1=='places':
                label=tag.get('name:ru',tag.get('name',''))
                if label and len(label)<44 and 'lat' in item:data.append([item['lat'],item['lon'],tag['place'],label])
            else:
                pts=[[x['lat'],x['lon']] for x in item.get('geometry',[]) if x]
                if len(pts)>1:data.append([tag.get('highway',name1),pts])
        path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),'utf8')
        print(name1,len(data),path.stat().st_size,flush=True)
        time.sleep(3)
if __name__=='__main__':download()
