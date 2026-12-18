"""Construction atomique de la semaine lausannoise."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import os,json,re,time,requests
from sources import capitole,bellevaux,bellevaux_upcoming,city,interactive

ROOT=Path(__file__).resolve().parent
ZONE=ZoneInfo('Europe/Zurich')

def merge(days,old,fresh,now):
    data={}
    for d in map(str,days):
        previous=old.get(d,{})
        rows=[]
        for c in range(8):
            found=[x.copy() for x in fresh if x['c']==c and x['date']==d]
            if found:
                for r in found:
                    r.update(updated=now,stale=False)
            else:
                found=[dict(x,stale=True) for x in previous.get('rows',[]) if x['c']==c]
            rows.extend(found)
        unique={}
        for r in rows:
            key=(r['c'],r['t'],r['room'])
            if r['c']!=2:key+=(r['name'],r['l'],r['source'])
            if key in unique and unique[key]['name']!=r['name']:
                a=unique[key]
                a.update(name=a['name']+' + '+r['name'],year=None,source='https://live.cinematheque.ch/',audio='Selon le film',subs='Selon le film',original=False)
            else:unique[key]=r
        data[d]={'rows':list(unique.values()),'updated':max((x['updated'] for x in rows),default=None)}
    return data

def metadata(data,old,token):
    cache={(x['name'],x['year']):x['tmdb'] for day in old.values() for x in day['rows'] if x.get('tmdb')}
    for day in data.values():
        for x in day['rows']:
            key=x['name'],x['year']
            if not key[1]:continue
            if not token and key not in cache:continue
            if key not in cache:
                try:
                    res=requests.get('https://api.themoviedb.org/3/search/movie',
                        params={'query':key[0],'primary_release_year':key[1],'language':'fr-FR'},
                        headers={'Authorization':'Bearer '+token},timeout=10)
                    res.raise_for_status()
                    matches=[m for m in res.json()['results'] if any(key[0].casefold()==(m.get(k) or '').casefold()
                             for k in ('title','original_title')) and str(m.get('release_date',''))[:4]==str(key[1])]
                    cache[key]=None
                    if len(matches)==1:
                        m=matches[0]
                        cache[key]={k:m.get(k) for k in ('id','original_title','poster_path','overview')}
                    time.sleep(.2)
                except Exception:
                    print('::warning::TMDB indisponible')
                    token=None
            if cache.get(key):x['tmdb']=cache[key]

def collect(c,days):
    fn={2:capitole,3:bellevaux,4:city}.get(c)
    for attempt in range(2):
        try:
            return list(fn(days) if fn else interactive(c,days))
        except Exception as error:
            temporary=isinstance(error,(requests.ConnectionError,requests.Timeout)) or type(error).__name__=='TimeoutError'
            if isinstance(error,requests.HTTPError) and error.response is not None:
                temporary=error.response.status_code in (502,503,504) and 'Retry-After' not in error.response.headers
            if attempt or not temporary:raise
            print(f'Salle {c} : deuxième tentative dans 15 secondes',flush=True)
            time.sleep(15)


def main():
    token=os.environ.pop('TMDB_TOKEN',None)
    now=datetime.now(ZONE)
    days=[now.date()+timedelta(days=i) for i in range(28)]
    path=ROOT/'data.json'
    old=json.loads(path.read_text(encoding='utf8'))['days'] if path.exists() else {}
    fresh=[]
    for c in [2,3,4,6,7,5]:
        if c==5 and os.getenv('CINEMATOGRAPHE_ALLOWED')!='true':continue
        try:
            results=collect(c,days)
            if not results:raise ValueError('programme vide')
            print('Salle',c,len(results),flush=True)
            fresh.extend(results)
        except Exception as e:
            print(f'::warning::Salle {c} indisponible ({type(e).__name__})')
    # La page « Prochainement » donne parfois des horaires au-delà du mardi.
    # Attendre au moins dix secondes entre deux requêtes au Bellevaux.
    time.sleep(10)
    try:
        current={r['date'] for r in fresh if r['c']==3}
        upcoming=[r for r in bellevaux_upcoming(days) if r['date'] not in current]
        fresh.extend(upcoming)
        print('Bellevaux à venir',len(upcoming))
    except Exception as error:
        print(f'::warning::Bellevaux à venir indisponible ({type(error).__name__})')
    if os.getenv('CINEMAN_ALLOWED')=='true':
        from cineman import parse,URL
        for d in days[:7]:
            try:
                time.sleep(3)
                res=requests.get(URL,params={'date':str(d)},timeout=25)
                res.raise_for_status()
                rows,_=parse(res.content,str(d))
                seen={x['c'] for x in fresh if x['date']==str(d)}
                for r in rows:
                    if r['c'] in seen:continue
                    r.pop('poster',None)
                    r.update(date=str(d))
                    fresh.append(r)
            except Exception:print(f'::warning::Cineman indisponible le {d}')
    if not fresh:raise SystemExit('Aucune réponse valide, publication annulée')
    data=merge(days,old,fresh,now.isoformat())
    metadata(data,old,token)
    films={x['tmdb']['id'] for day in data.values() for x in day['rows'] if x.get('tmdb')}
    print('Films identifiés sur TMDB',len(films))
    for d,day in data.items():print(d,len(day['rows']))
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps({'days':data},ensure_ascii=False),encoding='utf8')
    if token and token in tmp.read_text(encoding='utf8'):
        raise SystemExit('Publication refusée')
    tmp.replace(path)

if __name__=='__main__':main()
