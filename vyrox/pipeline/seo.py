"""VYROX SEO: turn a rendered video's metadata.json into final YouTube title/description/tags.
usage: python seo.py <script.json> <output_dir>"""
import json,sys,pathlib
CH='https://www.youtube.com/@vyroxinfo'
def build(script,meta):
    kw=script.get('keyword',script['fallback_query']); short=meta['kind']=='short'
    title=meta['title']
    if short and kw.lower() not in title.lower(): title=title.replace('#shorts',f'{kw} in Urdu #shorts')
    title=title[:100]
    body=meta['description']
    hashtags=' '.join(script.get('hashtags',[])[:3]) if not short else ' '.join(['#shorts']+[h for h in script.get('hashtags',[]) if h!='#shorts'][:2])
    for h in script.get('hashtags',[]): body=body.replace(' '+h,'').replace(h,'')
    top=[body.split('\n\n')[0]]
    if script.get('roman'): top.append(script['roman'])
    top.append(f"{kw} explained in Urdu / Hindi — VYROX INFO.")
    rest='\n\n'.join(body.split('\n\n')[1:]).strip()
    desc='\n\n'.join(top)+'\n\n'+(rest+'\n\n' if rest else '')+ \
      f"🔔 مزید حیران کن سائنس اور خلا کی ویڈیوز کے لیے VYROX INFO کو سبسکرائب کریں۔\nSubscribe: {CH}?sub_confirmation=1\n\nVYROX — DISCOVER BEYOND LIMITS\n\n"+hashtags
    base=[kw,f'{kw} in urdu',f'{kw} in hindi',f'{kw} urdu']
    extra=['space facts in urdu','science in urdu','urdu documentary','space urdu','ilm','VYROX','vyrox info']
    tags=[]; 
    for t in base+meta['tags']+extra:
        t=t.strip()
        if t and t.lower() not in [x.lower() for x in tags] and len(','.join(tags+[t]))<=480: tags.append(t)
    return {**meta,'title':title,'description':desc[:4900],'tags':tags}
if __name__=='__main__':
    s=json.loads(pathlib.Path(sys.argv[1]).read_text()); d=pathlib.Path(sys.argv[2])
    raw=d/'metadata_raw.json'
    if not raw.exists(): raw.write_text((d/'metadata.json').read_text())
    m=build(s,json.loads(raw.read_text()))
    (d/'metadata.json').write_text(json.dumps(m,ensure_ascii=False,indent=1)); print(m['title'])
