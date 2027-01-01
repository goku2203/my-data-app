from database.connection import database

channel_col = database['auto_index_channels']

async def is_index_channel(chat_id):
    return await channel_col.find_one({'chat_id': int(chat_id)}, {'_id': 1}) is not None

async def add_index_channel(chat_id):
    await channel_col.update_one({'chat_id': int(chat_id)}, {'$setOnInsert': {'chat_id': int(chat_id)}}, upsert=True)

async def del_index_channel(chat_id):
    # Database la irunthu channel id remove pandrathu
    await channel_col.delete_one({'chat_id': int(chat_id)})

async def get_all_index_channels():
    # Database la irukkura ella channel ids-um edukkurathu
    channels = await channel_col.find({}).to_list(length=None)
    return [doc['chat_id'] for doc in channels]
