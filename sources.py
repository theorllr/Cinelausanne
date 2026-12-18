"""Programmes publics. Ne conserver que les faits nécessaires à la séance."""
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, parse_qs
import os, re, time
import requests
from bs4 import BeautifulSoup

URL = [None,None,'https://live.cinematheque.ch/?interval=all',
       'https://www.cinemabellevaux.ch/', 'https://cityclubpully.ch/',
       'https://lecinematographe.ch/', 'https://www.zinema.ch/agenda/',
       'https://www.cinetoile.ch/']
MONTHS = 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split()

def get(url):
    res=requests.get(url,timeout=25,headers={'User-Agent':'Cinelausanne/1.0 (+https://github.com/theorllr/Cinelausanne)'})
    res.raise_for_status()
    return BeautifulSoup(res.content,'html.parser',from_encoding='utf-8')

def txt(node):
    return ' '.join(node.stripped_strings).strip()

def row(c,d,title,h,href,meta='',room=''):
    match=re.fullmatch(r'(\d{1,2})[h:](\d{2})?',h.strip())
    if not match or not title: raise ValueError('horaire ou titre')
    t=datetime.strptime(match[1]+':'+(match[2] or '00'),'%H:%M').strftime('%H:%M')
    y=re.search(r'\b(18[89]\d|19\d\d|20\d\d)\b',meta)
    m=meta.lower().replace('.','')
    vo=bool(re.search(r'\bvo\b|\bvost',m))
    lang=re.search(r'\bvo (français|anglais|italien|allemand|espagnol|sango)\b',m)
    audio='FR' if re.search(r'\bvf\b|\bvo français',m) else lang[1].capitalize() if lang else 'VO (langue inconnue)' if vo else 'Non renseignée'
    sub='FR' if re.search(r's-?t\s*fr',m) else 'Oui (langue inconnue)' if 'vost' in m or 's-t' in m else 'Non renseignés'
    source=urljoin(URL[c],href)
    if urlparse(source).netloc!=urlparse(URL[c]).netloc or not source.startswith('https://'):source=URL[c]
    return dict(c=c,date=str(d),name=title,t=t,room=room,source=source,year=int(y[1]) if y else None,
                audio=audio,subs=sub,original=vo,l=meta if c==7 else '')

def capitole(days):
    dates={f'{n} {MONTHS[d.month-1]}':d for d in days for n in (str(d.day),f'{d.day:02d}')}
    url=URL[2]
    for _ in range(40):
        s=get(url)
        if not s.select('main h3.italic'):raise ValueError('programme')
        for h in s.select('main h3.italic'):
            block=h.parent.parent
            for tr in block.select('tr'):
                cells=[txt(x) for x in tr.select('td')]
                if not cells:continue
                d=dates.get(' '.join(cells[0].split()[1:]))
                if d and cells[2].startswith('CAP ') and cells[0].split()[0].lower().rstrip('.')=='lu ma me je ve sa di'.split()[d.weekday()]:
                    yield row(2,d,txt(h),cells[1],h.a['href'],txt(h.parent),cells[2])
        link=next((a['href'] for a in s.select('main a[href]') if txt(a)=='Suivant'),None)
        if not link:return
        if not link.startswith('https://live.cinematheque.ch?interval=all&page='):raise ValueError('pagination')
        url=link
        time.sleep(1)
    raise ValueError('pagination')

def bellevaux(days):
    for block in get(URL[3]).select('.block-default:has(h3)'):
        href=block.h3.parent['href']
        week=re.search(r'/(\d\d)-(\d\d)-(\d\d)-(\d\d)-(\d{4})/',href)
        if not week:raise ValueError('semaine')
        end=datetime.strptime('-'.join(week.groups()[2:]),'%d-%m-%Y').date()
        times=txt(block.select_one('.block-default-overtitle'))
        if times.startswith('Prochaines dates') and ':' not in times:continue
        for part in times.split('|'):
            match=re.match(r'(Lu|Ma|Me|Je|Ve|Sa|Di) à (\d\d:\d\d)',part.strip())
            if not match or len(re.findall(r'\d+:\d+',part))!=1:raise ValueError('jour')
            for d in days:
                if 0<=(end-d).days<7 and 'Lu Ma Me Je Ve Sa Di'.split()[d.weekday()]==match[1]:
                    yield row(3,d,txt(block.h3),match[2],href,txt(block.select_one('.visible-xs')))

def bellevaux_upcoming(days):
    for block in get(URL[3]+'prochainement').select('.block-default:has(h3)'):
        times=txt(block.select_one('.block-default-overtitle'))
        if ':' not in times:continue
        for part in times.split('|'):
            match=re.fullmatch(r'(Lu|Ma|Me|Je|Ve|Sa|Di) (\d\d)\.(\d\d) à (\d\d:\d\d)',part.strip())
            if not match:raise ValueError('date future')
            for d in days:
                if (d.day,d.month)==(int(match[2]),int(match[3])) and 'Lu Ma Me Je Ve Sa Di'.split()[d.weekday()]==match[1]:
                    yield row(3,d,txt(block.h3),match[4],block.h3.parent['href'],txt(block.select_one('.visible-xs')))

def city(days):
    s=get(URL[4])
    for a in s.select('article.film .sf-jour'):
        film=a.find_parent('article')
        for d in days:
            if re.search(rf'(?<![0-9])0?{d.day}\.0?{d.month}(?![0-9])',txt(a)) and s.select_one(f'[data-jour="{d}"]'):
                yield row(4,d,txt(film.h3),txt(a.parent.select_one('.sf-heure')),a.parent['href'],
                          txt(film.select_one('.meta') or film.h3))

def interactive(c,days):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge' if os.name=='nt' else None)
        page=browser.new_page(locale='fr-CH',timezone_id='Europe/Zurich')
        page.set_default_timeout(12000)
        page.goto(URL[c],wait_until='domcontentloaded',timeout=40000)
        selector={5:'.date-day-number',6:'button[data-date]',7:'a.day[data-datecomplete]'}[c]
        page.wait_for_selector(selector,state='attached')
        for d in days:
            if c==5:
                button=page.locator(selector).filter(has_text=re.compile(f'^{d.day:02d}$|^{d.day}$')).first
                if not button.count():continue
                button.click()
                label=f'{d.day} {MONTHS[d.month-1]} {d.year}'
                page.locator('.v-app-calendar__film-list__title').filter(has_text=label).first.wait_for()
            elif c==6:
                button=page.locator(f'button[data-date="{d}"]').first
                if not button.count():continue
                button.click()
                page.wait_for_selector(f'.is-active[data-date="{d}"]')
            else:
                button=page.locator(f'a.day[data-datecomplete="{d}"]').first
                if not button.count():continue
                button.click(force=True)
                page.wait_for_selector(f'a.active[data-datecomplete="{d}"]',state='attached')
            page.wait_for_timeout(950)
            s=BeautifulSoup(page.content(),'html.parser')
            if c==5:
                for a in s.select('.v-app-calendar-list-item__text'):
                    yield row(c,d,txt(a.h3),txt(a.p),a['href'])
            elif c==6:
                for a in s.select('a.m-seance'):
                    yield row(c,d,txt(a.select_one('.m-seance__titre')),txt(a.select_one('.m-seance__heure')),
                              a['href'],room=txt(a.select_one('.m-seance__salle-nom')))
            else:
                for a in s.select('.scheduleTile a[href*="idHoraire"]'):
                    stamp=parse_qs(urlparse(a['href']).query)['timestamp'][0]
                    if datetime.fromtimestamp(int(stamp),timezone.utc).date()!=d:raise ValueError('date billet')
                    title=txt(a.find_parent(class_='content').h3)
                    yield row(c,d,title,txt(a.p),a['href'],txt(a.select('p')[1]))
        browser.close()
