import json
import pytest
import httpx
from src.features.providers.recipes import RecipeProvider, parse_recipe, clean_text
from src.services.recipe_service import render_recipe, normalize_query


def page(name='Mercimek Çorbası'):
    return '<script type="application/ld+json">'+json.dumps({'@type':'Recipe','name':name,'recipeCategory':'Çorba','recipeIngredient':['1 bardak mercimek','5 bardak su'],'recipeInstructions':[{'@type':'HowToSection','itemListElement':[{'@type':'HowToStep','text':'Mercimeği yıka.'},{'@type':'HowToStep','text':'Suyla yumuşayana kadar pişir.'}]}]},ensure_ascii=False)+'</script>'


def test_nested_recipe_and_link_free_safe_html():
    recipe=parse_recipe(page(),url='https://www.lezzet.com.tr/yemek-tarifleri/corbalar/corba-tarifleri/mercimek',source='Lezzet')
    assert recipe['ingredients']==['1 bardak mercimek','5 bardak su']
    assert len(recipe['steps'])==2
    recipe['name']='<script> https://evil.example/x @name'
    result='\n'.join(render_recipe(recipe))
    assert 'https://' not in result and '<script>' not in result and '<a ' not in result
    assert normalize_query('GÜNÜN MENÜSÜ')=='gunun menusu'


@pytest.mark.asyncio
async def test_redirect_to_private_host_rejected_and_upstream_failure_not_invented():
    calls=[]
    async def handler(request):
        calls.append(str(request.url));return httpx.Response(302,headers={'location':'http://127.0.0.1/private'})
    client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider=RecipeProvider(client=client,resolve_host=False)
    with pytest.raises(ValueError):await provider.read_url('https://www.lezzet.com.tr/yemek-tarifleri/test/test/test')
    assert len(calls)==1
    await client.aclose()


def test_non_recipe_and_oversized_text_rejected():
    with pytest.raises(ValueError):parse_recipe('<h1>Reklam</h1>',url='https://www.lezzet.com.tr/a',source='Lezzet')
    assert 'http' not in clean_text('<a href="https://x">Su</a> https://x')


def test_recipe_step_numbering_is_not_repeated():
    recipe=parse_recipe(page(),url='https://www.lezzet.com.tr/a',source='Lezzet')
    recipe['steps']=['1. Mercimeği yıka.','2) Suyla pişir.','Afiyet olsun!']
    text='\n'.join(render_recipe(recipe))
    assert '1. Mercimeği' in text and '2. Suyla' in text
    assert '1. 1.' not in text and '3. Afiyet' not in text


@pytest.mark.asyncio
async def test_menu_searches_missing_category_and_keeps_daily_selection(monkeypatch):
    provider=RecipeProvider();queries=[]
    async def pool(query=''):
        queries.append(query);return {'role':{'çorba':'soup','salata':'salad'}.get(query,'main')}
    async def pick(candidates,*,role=None,**kwargs):
        if role in ('soup','salad') and candidates['role']!=role:raise ValueError('RECIPE_NOT_FOUND')
        return {'id':role,'name':role,'category':role,'source_url':role,'ingredients':['a','b'],'steps':['hazırla']}
    monkeypatch.setattr(provider,'pool',pool);monkeypatch.setattr(provider,'pick',pick)
    from src.features.contracts import ProviderRequest
    request=ProviderRequest('cooking',{'mode':'menu','chat_id':-123})
    result=await provider.fetch(request)
    assert [r['category'] for r in result.data['recipes']]==['soup','main','salad','dessert']
    assert queries==['','çorba','salata']
    assert (await provider.fetch(request)).data==result.data
