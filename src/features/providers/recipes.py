"""Bounded public recipe extraction; no editorial text, images or user URLs."""
from __future__ import annotations
import asyncio
import hashlib
import html
import json
import random
import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlsplit, quote
from urllib.robotparser import RobotFileParser
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from src.features.contracts import ProviderRequest, ProviderResponse, ProviderHealth
from src.features.providers.web_reader import WebReaderProvider
from src.security.public_url import validate_public_url

SOURCES={'www.lezzet.com.tr':('Lezzet','https://www.lezzet.com.tr/yemek-tarifleri'),
         'www.ardaninmutfagi.com':("Arda'nın Mutfağı",'https://www.ardaninmutfagi.com/')}


def normalize(value):
    return ' '.join(str(value).replace('İ','i').replace('I','ı').lower().translate(str.maketrans('ıçğöşü','icgosu')).split())


def clean_text(value):
    text=BeautifulSoup(html.unescape(str(value or '')),'html.parser').get_text(' ',strip=True)
    text=re.sub(r'(?:https?://|www\.)\S+|[\w.+-]+@[\w.-]+\.[a-z]+','',text,flags=re.I)
    text=re.sub(r'(?i)\b(?:[a-z0-9-]+\.)+(?:com|org|net|tr|io|me)(?:/\S*)?|(?<!\w)@[a-z0-9_]{4,}','',text)
    return ' '.join(re.sub(r'[\x00-\x1f\x7f]',' ',text).split())


def role_for(value):
    text=normalize(value)
    if any(x in text for x in ('corba','soups')):return 'soup'
    if any(x in text for x in ('tatli','kurabiye','pasta','kek','helva','tiramisu')):return 'dessert'
    if any(x in text for x in ('salata','tarator','cacik','meze')):return 'salad'
    return 'main'


def parse_recipe(body,*,url,source):
    soup=BeautifulSoup(body,'html.parser')
    def walk(node):
        if isinstance(node,list):
            for item in node[:100]:yield from walk(item)
        elif isinstance(node,dict):
            if 'Recipe' in ([node.get('@type')] if isinstance(node.get('@type'),str) else node.get('@type',[])):yield node
            for key in ('@graph','mainEntity','itemListElement'):yield from walk(node.get(key))
    def steps(node):
        if isinstance(node,str):return [clean_text(node)]
        if isinstance(node,list):return [line for item in node for line in steps(item)]
        if isinstance(node,dict):return steps(node.get('itemListElement') or node.get('text') or '')
        return []
    data=None
    for script in soup.select('script[type="application/ld+json"]')[:20]:
        try:data=next(walk(json.loads(script.get_text())),None)
        except (ValueError,TypeError):continue
        if data:break
    if data:
        title=clean_text(data.get('name'));ingredients=[clean_text(v) for v in data.get('recipeIngredient',[]) if isinstance(v,str)]
        instructions=steps(data.get('recipeInstructions'))
        servings=clean_text(data.get('recipeYield',''));category=clean_text(data.get('recipeCategory',''))
        duration=clean_text(data.get('totalTime') or data.get('cookTime',''))
    else:
        entry=soup.select_one('.entry-content');items=entry.select_one('.mlz') if entry else None
        title_node=soup.select_one('h1.entry-title')
        if not items or not title_node:raise ValueError('RECIPE_SCHEMA_INVALID')
        title=clean_text(title_node.get_text());ingredients=[clean_text(line) for line in items.get_text('\n',strip=True).splitlines() if line.strip()]
        ingredients=[v for v in ingredients if 'malzemeler' not in normalize(v)]
        instructions=[clean_text(p.get_text(' ',strip=True)) for p in entry.select('p') if not p.find_parent(class_='mlz') and p.get_text(strip=True)]
        servings=duration='';category=url
    ingredients=[v for v in ingredients if v];instructions=[v for v in instructions if v]
    if not title or not 2<=len(ingredients)<=60 or not instructions or len(instructions)>45 or '\ufffd' in title:
        raise ValueError('RECIPE_SCHEMA_INVALID')
    if sum(map(len,ingredients+instructions))>10000:raise ValueError('RECIPE_TOO_LONG')
    return {'id':hashlib.sha256(url.encode()).hexdigest()[:24],'name':title[:150],'ingredients':ingredients,'steps':instructions,
            'servings':servings[:80],'duration':duration[:40],'category':role_for(category+' '+title+' '+url),'source':source,'source_url':url}


class RecipeProvider(WebReaderProvider):
    name='recipe_scraper'
    capabilities={'cooking','recipes','public_web'}
    timeout_seconds=8.0

    def __init__(self,client=None,*,repository=None,resolve_host=True):
        super().__init__(client,resolve_host=resolve_host,max_body_bytes=900000)
        self.repository=repository;self._robots={};self._pool=[];self._pool_at=0;self._cache={};self._gate=asyncio.Semaphore(2);self._refresh=asyncio.Lock()

    async def _http(self,url):
        client=await self._get_client()
        async with self._gate:
            for _ in range(4):
                parsed=urlsplit(url)
                if parsed.scheme!='https' or parsed.hostname not in SOURCES or parsed.username or parsed.password:raise ValueError('RECIPE_URL_REJECTED')
                url=await validate_public_url(url,resolve_host=self.resolve_host)
                async with client.stream('GET',url,timeout=8) as response:
                    if response.status_code in (301,302,303,307,308):url=urljoin(url,response.headers.get('location',''));continue
                    response.raise_for_status()
                    return (await self._read_body(response)).decode('utf-8','replace')
            raise ValueError('RECIPE_REDIRECT_LIMIT')

    async def read_url(self,url):
        host=urlsplit(url).hostname
        if host not in SOURCES:raise ValueError('RECIPE_URL_REJECTED')
        rules=self._robots.get(host)
        if not rules or rules[0]<time.monotonic()-86400:
            robots=RobotFileParser();robots.parse((await self._http('https://'+host+'/robots.txt')).splitlines());rules=(time.monotonic(),robots);self._robots[host]=rules
        if not rules[1].can_fetch('Arelbot',url):raise ValueError('RECIPE_ROBOTS_DENIED')
        return await self._http(url)

    @staticmethod
    def links(body,base):
        soup=BeautifulSoup(body,'html.parser');result={}
        for a in soup.select('a[href]'):
            url=urljoin(base,a.get('href','')).split('#')[0].split('?')[0];parts=urlsplit(url)
            if parts.hostname in SOURCES and parts.path.startswith('/yemek-tarifleri/') and len(parts.path.strip('/').split('/'))>=3:
                result[url]=clean_text(a.get_text(' ',strip=True)) or parts.path.rsplit('/',1)[-1]
        return result

    async def pool(self,query=''):
        if query:
            url='https://www.ardaninmutfagi.com/?s='+quote(query[:100])
            return self.links(await self.read_url(url),url)
        if self._pool_at>time.monotonic()-3600 and self._pool:return dict(self._pool)
        async with self._refresh:
            if self._pool_at>time.monotonic()-3600 and self._pool:return dict(self._pool)
            urls=[v[1] for v in SOURCES.values()]
            results=await asyncio.gather(*(self.read_url(url) for url in urls),return_exceptions=True)
            links={}
            for url,body in zip(urls,results):
                if isinstance(body,str):links.update(self.links(body,url))
            if not links:raise ValueError('RECIPE_SOURCES_UNAVAILABLE')
            self._pool=list(sorted(links.items()))[:160];self._pool_at=time.monotonic();return dict(self._pool)

    async def get_cached(self,key):
        if self.repository:
            value=await self.repository.get_cooking_cache(key)
            if value:return value
        return self._cache.get(key)

    async def cache(self,key,value,seconds=86400):
        if len(self._cache)>300:self._cache.clear()
        self._cache[key]=value
        if self.repository:await self.repository.set_cooking_cache(key,value,seconds)

    async def recipe(self,url):
        key='recipe:'+hashlib.sha256(url.encode()).hexdigest()[:24];cached=await self.get_cached(key)
        if cached:return cached
        recipe=parse_recipe(await self.read_url(url),url=url,source=SOURCES[urlsplit(url).hostname][0])
        await self.cache(key,recipe,7*86400);return recipe

    async def pick(self,pool,*,role=None,seed=None,excluded=()):
        urls=[url for url,title in pool.items() if url not in excluded and (not role or role_for(url+' '+title)==role)]
        if seed:urls.sort(key=lambda u:hashlib.sha256((seed+u).encode()).hexdigest())
        else:random.SystemRandom().shuffle(urls)
        for url in urls[:5]:
            try:return await self.recipe(url)
            except Exception:
                # Fail over to another public recipe; never fabricate missing steps.
                continue
        raise ValueError('RECIPE_NOT_FOUND')

    async def fetch(self,request:ProviderRequest):
        mode=str(request.params.get('mode','random'));query=str(request.params.get('query',''))[:100]
        day=datetime.now(ZoneInfo('Europe/Istanbul')).date().isoformat()
        key=f"daily:{day}:{request.params.get('chat_id',0)}:{mode}"
        cached=await self.get_cached(key) if mode in ('daily','menu') else None
        if cached:return ProviderResponse(cached,source='Tarif arşivi',source_url=None,cache_hit=True)
        if mode=='show':
            ident=str(request.params.get('id',''))
            if not re.fullmatch('[a-f0-9]{24}',ident):raise ValueError('RECIPE_ID_INVALID')
            recipe=await self.get_cached('recipe:'+ident)
            if not recipe:raise ValueError('RECIPE_NOT_FOUND')
            data={'recipes':[recipe],'mode':'show'}
        else:
            pool=await self.pool(query if mode=='search' else '')
            if mode=='search':
                words=normalize(query).split();pool={u:t for u,t in pool.items() if all(w in normalize(u+' '+t) for w in words)}
            if mode=='menu':
                recipes=[]
                for role in ('soup','main','salad','dessert'):
                    excluded=[r['source_url'] for r in recipes]
                    try:recipe=await self.pick(pool,role=role,seed=key+role,excluded=excluded)
                    except ValueError:
                        # A source homepage may omit a category or be unavailable
                        # from this network. Use the existing public search form.
                        term={'soup':'çorba','main':'yemek','salad':'salata','dessert':'tatlı'}[role]
                        candidates=await self.pool(term)
                        recipe=await self.pick(candidates,role=role,seed=key+role,excluded=excluded)
                    recipes.append(recipe)
                data={'recipes':recipes,'mode':mode,'date':day}
            else:data={'recipes':[await self.pick(pool,seed=key if mode=='daily' else None)],'mode':mode,'date':day}
            if mode in ('daily','menu'):await self.cache(key,data,3*86400)
        return ProviderResponse(data,source='Tarif siteleri',source_url=None,metadata={'links_in_delivery':False})

    async def health_check(self):return ProviderHealth(name=self.name,healthy=True,detail='lazy_public_recipe_probe')
