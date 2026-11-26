"""Telegram surface: commands and callback rendering only, no direct I/O."""
from html import escape
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from src.services.recipe_service import render_recipe


class RecipeHandler:
    def __init__(self,executor):self.executor=executor

    async def command(self,update,context):
        message=update.effective_message
        command=str(message.text or '').split()[0].split('@')[0].lstrip('/').casefold()
        query=' '.join(context.args or [])[:100]
        mode='search' if query else 'random'
        if command in ('gununtarifi','bugununtarifi'):mode='daily'
        if command in ('gununmenusu','gunlukmenu','bugunnepisirsem'):mode='menu'
        if command in ('rastgeletarif','nepisirsem'):mode='random'
        await self.deliver(message,{'mode':mode,'query':query,'chat_id':update.effective_chat.id})

    async def callback(self,update,context):
        query=update.callback_query
        await query.answer()
        ident=str(query.data or '').removeprefix('cook:')
        await self.deliver(query.message,{'mode':'show','id':ident,'chat_id':update.effective_chat.id})

    async def deliver(self,message,params):
        result=await self.executor.execute('cooking',params)
        if not result.ok or not isinstance(result.data,dict):
            await message.reply_text('Bu tarif şu an alınamadı. Başka bir yemek adıyla /tarif yazabilir veya /rastgeletarif deneyebilirsin.',disable_web_page_preview=True)
            return
        recipes=result.data.get('recipes',[])
        if not recipes:return
        if result.data.get('mode')=='menu':
            labels={'soup':'Çorba','main':'Ana yemek','salad':'Salata / meze','dessert':'Tatlı'}
            lines=['🍽 <b>Günün menüsü</b>','']
            buttons=[]
            for recipe in recipes:
                label=labels.get(recipe['category'],'Yemek')
                lines.append(f"<b>{label}:</b> {escape(recipe['name'])}")
                buttons.append([InlineKeyboardButton(f"{label} tarifi",callback_data='cook:'+recipe['id'])])
            lines+=['','Malzemeleri ve yapılışı görmek için bir yemek seç.']
            await message.reply_text('\n'.join(lines),parse_mode='HTML',reply_markup=InlineKeyboardMarkup(buttons),disable_web_page_preview=True)
        else:
            for chunk in render_recipe(recipes[0]):
                await message.reply_text(chunk,parse_mode='HTML',disable_web_page_preview=True)
