"""Mongo-only durable conversation recall, isolated by configured group."""
from datetime import datetime, timezone
import hashlib
from src.services.persistent_group_memory import memory_terms, safe_memory_text
import re


class PersistentGroupMemoryRepository:
    def __init__(self,collection):self.collection=collection

    async def ensure_indexes(self):
        await self.collection.create_index([('chat_id',1),('user_id',1),('created_at',-1)])
        await self.collection.create_index([('chat_id',1),('terms',1),('created_at',-1)])

    async def remember(self,chat_id,user_id,speaker,content,role='user',*,turn_id=None):
        text=safe_memory_text(content)
        if not text or role not in ('user','assistant'):return
        now=datetime.now(timezone.utc)
        # Telegram redelivery and repeat writes in the same turn are idempotent.
        identity=turn_id or f'{now.date()}:{text}'
        key=hashlib.sha256(f'{chat_id}:{user_id}:{role}:{identity}'.encode()).hexdigest()
        await self.collection.update_one({'_id':key},{'$setOnInsert':{'chat_id':int(chat_id),'user_id':int(user_id or 0),
            'speaker':str(speaker or 'Bir üye')[:70],'role':role,'content':text,'terms':memory_terms(text),'created_at':now,
            'profile_hint':role=='user' and bool(re.search(r'(?i)\b(adım|ismim|hobim|hedefim|en sevdiğim|seviyorum|okuyorum|yaşıyorum)\b',text))}},upsert=True)

    async def recall(self,chat_id,user_id,query):
        base={'chat_id':int(chat_id)}
        # First recall this speaker's conversational thread; group traffic cannot evict it.
        own=await self.collection.find({**base,'user_id':int(user_id or 0)}).sort('created_at',-1).limit(16).to_list(length=16)
        hints=await self.collection.find({**base,'user_id':int(user_id or 0),'profile_hint':True}).sort('created_at',-1).limit(6).to_list(length=6)
        terms=memory_terms(query)
        relevant=[]
        if terms:
            relevant=await self.collection.find({**base,'terms':{'$in':terms}}).sort('created_at',-1).limit(20).to_list(length=20)
        recent=await self.collection.find(base).sort('created_at',-1).limit(10).to_list(length=10)
        seen=set();rows=[]
        for row in [*hints,*relevant,*own,*recent]:
            if row['_id'] not in seen:seen.add(row['_id']);rows.append(row)
        return rows

    async def clear(self,chat_id,user_id=None):
        query={'chat_id':int(chat_id)}
        if user_id is not None:query['user_id']=int(user_id)
        return (await self.collection.delete_many(query)).deleted_count
