"""Zürcher Bände mit gemini-3.8-flash im Stapelbetrieb (halber Preis). Fortsetzbar.

    GEMINI_API_KEY=… python3 scripts/gemini/stapel.py <Arbeitsordner> <Budget in $> 1912 luecken      # schreibt dort out/<Jahr>_<Seite>.json, stapel.json

Auswahl: Jahre aus SEC (ganze Bände) und «luecken» (einzelne Seiten aus luecken.csv, deren qwen-Lesung ohne Schlusszeile endete).
3.12.2026: 1905, 1906, 1908, 1 845 Seiten, 23.72 $. 4.12.2026: 1912 und die Lücken. Danach verbinden.py.
Seitenbilder: data/csv/01_iiif_pages.csv (ZB, IIIF), 2000 px breit; die Bilder werden nach dem Einreichen gelöscht.
Erst eine Probe, dann nach Kostenprüfung der Rest. Hält an über MAX je Seite oder über BUDGET."""
import base64,csv,json,os,sys,time,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
KEY=os.environ.get('GEMINI_API_KEY',''); MODEL='gemini-3.8-flash'; META={}
PROMPT='''Seite aus dem Adressbuch der Stadt Zürich ({y}), Antiqua, Spalte für Spalte lesen (erst ganz links, dann nach rechts).
Gib JEDEN Eintrag als eine Zeile aus: zuerst der gedruckte Text, dann die Felder mit Kürzel, getrennt durch « ¦ ». Leere Felder weglassen. Kein Markdown. Beispiele:
☎Huber-Meier, Anna, geb. Frei, Wwe., Part., III Lagerstr. 55. ¦ f=Huber ¦ a=Meier ¦ v=Anna ¦ s=geb. Frei, Wwe. ¦ b=Part. ¦ k=III ¦ st=Lagerstr. ¦ n=55
— & Co., Buchdruckerei, IV Hönggerstr. 42. ¦ f=Huber & Co. ¦ b=Buchdruckerei ¦ k=IV ¦ st=Hönggerstr. ¦ n=42

Text: Buchstabe für Buchstabe wie gedruckt, auch Druckfehler und alte Schreibung; Abkürzungen nicht auflösen; nur Trennungen am Zeilenende zusammenziehen («Klosbach-/strasse» und «Minerva/strasse» → in einem Wort). Ein Eintrag kann über mehrere Druckzeilen laufen (eingerückt). Vor dem Namen können Zeichen stehen, sehr klein, aber wichtig; prüfe bei JEDEM Eintrag den linken Rand: eine senkrechte Zickzacklinie mit Pfeilspitzen ist das Telefon → ☎; ein Stern mit kleinem v darunter ist der Gewerbe-Verband → *; stehen beide da, beide schreiben (☎*). Auf manchen Seiten haben fast alle Einträge ein Zeichen, auf anderen fast keiner.
f Familienname; bei «—» am Anfang der Name des letzten ausgeschriebenen Eintrags (nicht eine Gruppenüberschrift wie «Frei und Frey»). Firmen («Hofmann & Surber», «Durgiai's Wwe.») ganz in f, dann kein a.
a Allianzname nach dem Bindestrich («Huber-Meier», «— -Meier»).
v Vorname(n). t Titel (Dr., Prof.). s Stand (Wwe., Frau, Frl., geb. …, gesch. …).
b Beruf wie gedruckt, vollständig, auch Zusätze wie «(en gros)».
k Kreis, römische Zahl vor der Strasse. st Strasse ohne Kreis, wie gedruckt. n Hausnummer. Bei mehreren Adressen die Wohnung, sonst die erste.
Beginnt auf der Seite eine neue Rubrik (fett, zentriert), eine Zeile «# Rubrik». Kopfzeile, Fusszeile und Inserate weglassen. Nichts erfinden, nichts auslassen. Letzte Zeile: «## » und die Anzahl Einträge.'''
# Was sich nach 1913 am Druck änderte, ersetzt die Feldbeschreibung oben
KREIS_NEU='k Kreis, die Ziffer vor der Strasse (1 bis {n}){c}. Sie ist nie die Hausnummer.'
ALLIANZ_NEU='a Allianzname: der Name in Klammern nach dem Vornamen («Huber, Rudolf (Glanzmann), …», «— Walter (Fuchs), …»); er gehört nur in a. «(gesch. …)» gehört in s.'
BSP_NEU='☎— Anna (Meier), Wwe., Part., 3 Lagerstr. 55. ¦ f=Huber ¦ a=Meier ¦ v=Anna ¦ s=Wwe. ¦ b=Part. ¦ k=3 ¦ st=Lagerstr. ¦ n=55'
def prompt(y):
    t=PROMPT.replace('{y}',y); j=int(y)
    if j<1914: return t
    kreis=KREIS_NEU.format(n=11 if j>1933 else 8,c='; oft eingekreist (③, ⑩), dann als gewöhnliche Ziffer schreiben (3, 10), auch im Text' if j>=1930 else '')
    for a,b in [('III Lagerstr. 55. ¦','3 Lagerstr. 55. ¦'),('k=III','k=3'),('IV Hönggerstr. 42. ¦','6 Hönggerstr. 42. ¦'),('k=IV','k=6'),('k Kreis, römische Zahl vor der Strasse.',kreis)]:
        assert a in t; t=t.replace(a,b)
    if j>=1925:
        z=t.splitlines(); i=next(i for i,x in enumerate(z) if x.startswith('☎Huber-Meier')); z[i]=BSP_NEU
        i=next(i for i,x in enumerate(z) if x.startswith('a Allianzname')); z[i]=ALLIANZ_NEU; t='\n'.join(z)
    return t
H=Path(sys.argv[1] if len(sys.argv)>1 else '.'); OUT=H/'out'; IMG=H/'img'; ST=H/'stapel.json'; W=2000
SEC={'1905':[(35,493),(503,636)],'1906':[(35,492),(501,640)],'1908':[(37,540),(549,698)],'1912':[(33,638),(649,828)]}
LUECKEN=[f"{r['volume']}_{r['page']}" for r in csv.DictReader(open(Path(__file__).with_name('luecken.csv'),encoding='utf-8'))]
PIN,POUT=.375e-6,1.875e-6; MAX=.0175; BUDGET=float(sys.argv[2]) if len(sys.argv)>2 else 0; B='https://generativelanguage.googleapis.com'
def log(*a): print(time.strftime('%d.%m %H:%M'),*a,flush=True)
def api(url,data=None,hdr={},method=None,raw=False,timeout=600):
    for i in range(8):
        try:
            r=urllib.request.Request(url,data=data,headers={'x-goog-api-key':KEY,**hdr},method=method)
            with urllib.request.urlopen(r,timeout=timeout) as x: return x if raw=='head' and False else (x.read(),dict(x.headers))
        except urllib.error.HTTPError as e:
            m=e.read()[:400].decode(errors='replace')
            if e.code!=429 and e.code<500: raise RuntimeError(f'HTTP {e.code} {m}')
            log('HTTP',e.code,m[:120])
        except OSError as e: log('Netz',repr(e)[:100])
        time.sleep(min(600,30*2**i))
    raise RuntimeError('Dienst nicht erreichbar')
def load(): return json.loads(ST.read_text()) if ST.exists() else {'stapel':[]}
def save(s): t=ST.with_suffix('.tmp'); t.write_text(json.dumps(s,indent=1)); t.rename(ST)
for r in csv.DictReader(open(Path(__file__).resolve().parents[2]/'data/csv/01_iiif_pages.csv',encoding='utf-8')):
    META[r['volume'],int(r['page'])]=r['iiif_image']
def img(y,p):
    f=IMG/f'{y}_{p}_{W}.jpg'
    if not f.exists():
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(f"{META[y,p]}/full/{W},/0/default.jpg",headers={'User-Agent':'adressbuecher-zuerich'}),timeout=120).read())
    return f.read_bytes()
def get(k):
    y,p=k.split('_')
    for i in range(6):
        try: return img(y,int(p))
        except Exception as e: log('Bild',k,repr(e)[:80]); time.sleep(20*(i+1))
    raise RuntimeError('Bild '+k)
def req(k):
    y,p=k.split('_')
    return {'key':k,'request':{'contents':[{'role':'user','parts':[{'inline_data':{'mime_type':'image/jpeg','data':base64.b64encode(get(k)).decode()}},{'text':prompt(y)}]}],
        'generation_config':{'temperature':0,'max_output_tokens':40000,'thinking_config':{'thinking_level':'low'},'media_resolution':'MEDIA_RESOLUTION_HIGH'}}}
def submit(keys,name):
    f=H/f'{name}.jsonl'
    with ThreadPoolExecutor(4) as ex: list(ex.map(get,keys))
    with f.open('w') as o:
        for k in keys: o.write(json.dumps(req(k),ensure_ascii=False)+'\n')
    n=f.stat().st_size
    _,h=api(f'{B}/upload/v1beta/files',json.dumps({'file':{'display_name':name}}).encode(),{'X-Goog-Upload-Protocol':'resumable','X-Goog-Upload-Command':'start','X-Goog-Upload-Header-Content-Length':str(n),'X-Goog-Upload-Header-Content-Type':'application/jsonl','Content-Type':'application/json'})
    u=next(v for k,v in h.items() if k.lower()=='x-goog-upload-url')
    d,_=api(u,f.read_bytes(),{'X-Goog-Upload-Offset':'0','X-Goog-Upload-Command':'upload, finalize'},timeout=3600)
    fn=json.loads(d)['file']['name']
    d,_=api(f'{B}/v1beta/models/{MODEL}:batchGenerateContent',json.dumps({'batch':{'display_name':name,'input_config':{'file_name':fn}}}).encode(),{'Content-Type':'application/json'})
    f.unlink(); [(IMG/f'{k}_{W}.jpg').unlink(missing_ok=True) for k in keys]; log(name,len(keys),'Seiten eingereicht,',n//10**6,'MB'); return json.loads(d)['name']
def cost(u): return u.get('promptTokenCount',0)*PIN+(u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0))*POUT
def collect(b):
    """True, wenn der Stapel abgeschlossen ist."""
    d=json.loads(api(f"{B}/v1beta/{b['id']}")[0]); m=d.get('metadata',d); s=m.get('state') or d.get('state')
    b['state']=s
    if 'SUCCEEDED' not in str(s): return any(x in str(s) for x in('FAILED','CANCELLED','EXPIRED'))
    r=d.get('response') or m.get('output') or {}; fn=r.get('responsesFile') or r.get('responses_file') or (m.get('output') or {}).get('responsesFile')
    t,_=api(f'{B}/download/v1beta/{fn}:download?alt=media',timeout=3600)
    n=0
    for l in t.decode().splitlines():
        x=json.loads(l); k=x['key']; q=x.get('response')
        if not q: log(k,str(x.get('error'))[:150]); continue
        c=(q.get('candidates') or [{}])[0]
        (OUT/f'{k}.json').write_text(json.dumps({'key':k,'model':q.get('modelVersion'),'fin':c.get('finishReason'),'u':q.get('usageMetadata',{}),'text':''.join(z.get('text','') for z in c.get('content',{}).get('parts',[]) if not z.get('thought'))},ensure_ascii=False)); n+=1
        b['usd']=b.get('usd',0)+cost(q.get('usageMetadata',{}))
    b['seiten']=n; log(b['name'],'fertig:',n,'Seiten,',round(b['usd'],2),'$'); return True
def good(k):
    f=OUT/f'{k}.json'
    if not f.exists(): return False
    d=json.loads(f.read_text()); return d['fin']=='STOP' and '##' in d['text'][-40:]
def main():
    if not KEY: sys.exit('GEMINI_API_KEY fehlt')
    OUT.mkdir(parents=True,exist_ok=True); IMG.mkdir(exist_ok=True)
    S=load(); ALL=[f'{y}_{p}' for y in sys.argv[3:] if y in SEC for a,b in SEC[y] for p in range(a,b+1)]+(LUECKEN if 'luecken' in sys.argv else [])
    probe=ALL[7::25]
    while True:
        for b in S['stapel']:
            if not b.get('zu'):
                b['zu']=collect(b); save(S)
        offen=[b for b in S['stapel'] if not b.get('zu')]
        usd=sum(b.get('usd',0) for b in S['stapel']); seiten=sum(b.get('seiten',0) for b in S['stapel'])
        if offen: time.sleep(300); continue
        tries={}
        for b in S['stapel']:
            for k in b['keys']: tries[k]=tries.get(k,0)+1
        rest=[k for k in ALL if not good(k) and tries.get(k,0)<2]
        if not rest: log('FERTIG',sum(map(good,ALL)),'von',len(ALL),'Seiten,',round(usd,2),'$; ohne sauberes Ende:',[k for k in ALL if not good(k)]); return
        if S['stapel']:
            if not seiten: log('ANGEHALTEN: Stapel ohne Ergebnis',[b.get('state') for b in S['stapel']]); return
            m=usd/seiten; log('bisher',seiten,'Seiten',round(usd,2),'$,',round(m,4),'je Seite; offen',len(rest))
            if m>MAX or usd+m*len(rest)>BUDGET: log('ANGEHALTEN: Kosten',round(usd+m*len(rest),2)); return
            chunks=[rest[i:i+150] for i in range(0,len(rest),150)]
        else: chunks=[probe]
        for c in chunks:
            name=f"zh{len(S['stapel'])+1:02d}"; S['stapel'].append({'name':name,'id':submit(c,name),'keys':c}); save(S)
if __name__=='__main__': main()
