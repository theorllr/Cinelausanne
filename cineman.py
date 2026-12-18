from bs4 import BeautifulSoup
from urllib.parse import urljoin,parse_qs,urlparse
import re
URL='https://www.cineman.ch/fr/seances/lausanne/'
NAMES=['Pathé Flon','Pathé Les Galeries','Capitole','Bellevaux','Cinéma CityClub Pully','Le Cinématographe','Zinéma','Cinétoile Malley Lumière']
def parse(html,day):
 s=BeautifulSoup(html,'html.parser'); active=s.select_one('.nav-tabs li.active a[href*="date="]')
 if not active or parse_qs(urlparse(active['href']).query).get('date')!=[day]: raise ValueError('Date source non confirmée')
 rows=[]; unknown=[]
 for block in s.select('div.showtimes'):
  h=block.find_previous('h2'); name=h.a.get_text(strip=True) if h and h.a else ''
  if name in NAMES: c=NAMES.index(name)
  elif 'Capitole' in name or name=='Cinémathèque suisse': c=2
  else: unknown.append(name); continue
  for m in block.select('.showtimes-movie'):
   a=m.select_one('h4 a') or m.select_one('h4')
   if not a: raise ValueError('Titre absent')
   y=re.search(r'/film/(\d{4})/',a.get('href',''))
   for item in m.select('.showtimes-list-item'):
    ps=item.select('.col-xs-7 p'); t=ps[0].get_text(strip=True) if ps else ''
    times=[x.strip() for x in t.split(',')]
    if not all(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',x) for x in times) or len(ps)<2: raise ValueError('Horaire ou salle illisible')
    l=ps[1].select_one('a[href*="spoken="]'); code=l.get_text(strip=True) if l else ''
    room=ps[1].get_text(' ',strip=True).split('–')[0].strip()
    for t in times: rows.append(dict(c=c,t=t,l=code,name=a.get_text(strip=True),year=int(y[1]) if y else None,room=room,audio='FR' if code=='VF' else 'Originale (langue inconnue)' if code in ('VO','VOST') else 'Non renseignée',subs='Sous-titrée (langue inconnue)' if code=='VOST' else 'Non renseignés',original=True if code in ('VO','VOST') else None,source=urljoin(URL,a.get('href',''))))
 if not rows: raise ValueError('Aucune séance reconnue : vérifier la source')
 return list({(r['c'],r['t'],r['name'],r['room'],r['l']):r for r in rows}.values()),unknown

