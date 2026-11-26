"""Plain, link-free Telegram recipe presentation."""
from html import escape
import re
from src.features.providers.recipes import clean_text, normalize

normalize_query=normalize


def render_recipe(recipe):
    title=escape(clean_text(recipe.get('name')))
    head=f"🍲 <b>{title}</b>"
    details=[]
    if recipe.get('servings'):details.append(escape(clean_text(recipe['servings']))+' kişilik')
    duration=recipe.get('duration','')
    match=re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?',duration)
    if match:details.append(str(int(match[1] or 0)*60+int(match[2] or 0))+' dakika')
    if details:head+='\n'+' · '.join(details)
    steps=[re.sub(r'^(?:\d{1,2}[.)]\s*)+','',clean_text(x)) for x in recipe['steps']]
    steps=[x for x in steps if x and normalize(x).strip('.! ')!='afiyet olsun']
    sections=[head,'<b>Malzemeler</b>',*['• '+escape(clean_text(x)) for x in recipe['ingredients']],
              '\n<b>Yapılışı</b>',*[f'{i}. '+escape(x) for i,x in enumerate(steps,1)]]
    chunks=[];part=''
    for line in sections:
        if len(line)>3400:raise ValueError('RECIPE_STEP_TOO_LONG')
        if len(part)+len(line)+1>3700:chunks.append(part);part=''
        part+=(('\n' if part else '')+line)
    if part:chunks.append(part)
    return chunks
