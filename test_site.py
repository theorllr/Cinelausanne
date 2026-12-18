"""Essais sur les horaires collectés, sans données inventées."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import json,os,sys
from playwright.sync_api import sync_playwright
from update import merge,ROOT,collect
from unittest.mock import patch
from requests import ConnectionError

def check():
    data=json.loads((ROOT/'data.json').read_text(encoding='utf8'))['days']
    from datetime import date,timedelta
    start=date.fromisoformat(next(iter(data)))
    assert list(data)==[str(start+timedelta(days=i)) for i in range(28)]
    rows=[r for d in data.values() for r in d['rows']]
    assert rows and all(r['date']==k and r['source'].startswith('https://') for k,d in data.items() for r in d['rows'])
    assert all(x['stale'] for d in merge(data,data,[],'').values() for x in d['rows'])
    real=[r for r in rows if r['c']==3]
    with patch('update.time.sleep') as pause, patch('update.bellevaux',side_effect=[ConnectionError(),real]) as source:
        assert collect(3,list(data))==real and source.call_count==2
        pause.assert_called_once_with(15)
    with patch('update.city',side_effect=ValueError()) as source:
        try:collect(4,list(data))
        except ValueError:pass
        else:raise AssertionError('Format invalide accepté')
        assert source.call_count==1
    first=rows[0]['c']
    partial=merge(data,data,[x for x in rows if x['c']!=first],rows[0]['updated'])
    assert all(r['stale']==(r['c']==first) for d in partial.values() for r in d['rows'])
    print('Sauvegarde et dates OK')
    return data

def ui(data):
    server=ThreadingHTTPServer(('127.0.0.1',0),SimpleHTTPRequestHandler)
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        b=p.chromium.launch(channel='msedge' if os.name=='nt' else None)
        for width in [360,1280]:
            page=b.new_page(viewport={'width':width,'height':800},timezone_id='America/New_York')
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto('http://127.0.0.1:'+str(server.server_port))
            page.wait_for_selector('#dates button')
            assert page.locator('#dates button').count()==7
            assert page.locator('#week option').count()==4
            assert page.is_disabled('#previous')
            page.click('#next')
            assert page.input_value('#week')=='1'
            page.click('#previous')
            assert page.input_value('#week')=='0'
            for i,d in enumerate(data.values()):
                if i%7==0:page.select_option('#week',str(i//7))
                page.locator('#dates button').nth(i%7).click()
                assert page.locator('article').count()==len(d['rows'])
                missing={0,1,5}-{r['c'] for r in d['rows']}
                links=page.locator('#external a')
                assert links.count()==len(missing)
                for a in links.all():
                    assert a.get_attribute('href').endswith('/'+list(data)[i]+'/#date')
                for a in page.locator('.meta a[href*="themoviedb.org"]').all():
                    assert a.get_attribute('href').split('/')[-1].isdigit()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.is_disabled('#next')
            i=max(range(28),key=lambda j:len(list(data.values())[j]['rows']))
            rows=list(data.values())[i]['rows']
            page.select_option('#week',str(i//7))
            page.locator('#dates button').nth(i%7).click()
            if not page.locator('#filters').evaluate('e=>e.open'):page.click('#filters summary')
            page.click('#none')
            assert not page.locator('article').count()
            assert page.locator('#external').is_hidden()
            page.check('#cinemas input[value="0"]')
            if not any(r['c']==0 for r in rows):
                assert page.locator('#external a').count()==1
                assert 'PatheFlon' in page.locator('#external a').get_attribute('href')
            page.click('#all')
            for field,key in [('lang','audio'),('subs','subs'),('year','year')]:
                val=next((x[key] for x in rows if x[key]),None)
                if not val:continue
                page.select_option('#'+field,str(val))
                assert page.locator('article').count()==sum(x[key]==val for x in rows)
                page.select_option('#'+field,'all')
            page.check('#original')
            assert page.locator('article').count()==sum(bool(x['original']) for x in rows)
            page.uncheck('#original')
            page.fill('#from','17:00')
            page.fill('#to','20:00')
            assert page.locator('article').count()==sum('17:00'<=x['t']<='20:00' for x in rows)
            page.fill('#from','00:00')
            page.fill('#to','23:59')
            page.select_option('#sort','desc')
            assert page.locator('.time').all_text_contents()==sorted([x['t'] for x in rows],reverse=True)
            page.select_option('#sort','title')
            assert page.evaluate("Array.from(document.querySelectorAll('.film'),e=>e.textContent).every((v,i,a)=>!i||a[i-1].localeCompare(v,'fr',{sensitivity:'base'})<=0)")
            page.fill('#search',rows[0]['name'])
            assert page.locator('article').count()
            page.fill('#search','')
            page.select_option('#mode','film')
            assert page.locator('.group-times a').count()==len(rows)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors
            print(width,'OK')
        b.close()
    server.shutdown()

if __name__=='__main__':
    data=check()
    if '--ui' in sys.argv:ui(data)
