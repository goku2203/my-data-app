import re
import io
import asyncio
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from database.ia_filterdb import media_collection
from info import ADMINS, LOG_CHANNEL

# Temp memory to store IDs waiting for confirmation
TEMP_DELETE_DATA = {}

def clean_movie_title(filename):
    """Clean usernames, websites, tags and unwanted filename junk."""
    cleaned = filename.replace("\xa0", " ")
    cleaned = re.sub(r'(?i)@[\w_]+', '', cleaned)
    # Remove website names and extra domains
    cleaned = re.sub(r'(?i)\b(?:www\.)?[\w-]+\.(?:com|net|org|in|me|io|co|cafe|xyz|site|link|pw|fun|tk|club)\b', '', cleaned)
    cleaned = re.sub(r'(?i)\b(stark|goku\s*stark)\b', '', cleaned)
    
    # NEW: Remove annoying release tags that cause split/duplicate entries
    cleaned = re.sub(r'(?i)\b(www|1tamilmv|tamilmv|tamilblasters|hdt|cam|hd|hq|mkv|mp4|avi)\b', '', cleaned)
    
    cleaned = re.sub(r'^\s*\[[^\]]*\]\s*', '', cleaned)
    cleaned = cleaned.replace('_', ' ').replace('.', ' ')
    cleaned = re.sub(r'\s+', ' ', cleaned)
    cleaned = re.sub(r'^[\s\-_ |]+|[\s\-_ |]+$', '', cleaned)
    
    # Extract Title and Year
    match = re.search(r'(.*?)\b((?:19|20)\d{2})\b', cleaned)
    if match:
        title = match.group(1).strip()
        year = match.group(2)
        title = re.sub(r'[\(\[\-\s]+$', '', title).strip()
        display_name = f"{title.title()} ({year})"
        unique_key = f"{title.lower()}_{year}"
        return display_name, unique_key
    else:
        title = cleaned.split('-')[0].split('[')[0].strip().title()
        return title, title.lower()

def check_quality(check_text):
    """Determines if a file is an early print (CAM) or HD by checking text."""
    text_lower = check_text.lower()
    # NEW: Used word boundaries (\b) so it only matches exact words, preventing 'scr' from matching inside 'subscribe'
    cam_pattern = r'\b(cam|hdcam|hq\s*cam|hdts|hdtc|tsrip|predvd|pre-dvd|predvdrip|theater|theatre|scr|dvdscr|pdvd|predvbd|camrip|hqcam|hcrip)\b'
    if re.search(cam_pattern, text_lower):
        return "CAM"
    return "HD"


@Client.on_message(filters.command(["cleandb", "c"]) & filters.user(ADMINS))
async def clean_db(client, message):
    msg = await message.reply("⏳ **Scanning Database for PreDVD & HD prints... Please wait!**")
    
    movies_data = {}
    
    # Database scan
    cursor = media_collection.find({})
    async for file in cursor:
        file_name = file.get("file_name", "")
        caption = file.get("caption", "")
        
        if not file_name: continue
        _id = file.get("_id")
        
        # Display name-kku filename mattum use pandrom
        display_name, movie_key = clean_movie_title(file_name)
        
        # Quality check panna filename + caption rendaiyum use pandrom (FIXED)
        check_text = f"{file_name} {caption if caption else ''}"
        quality = check_quality(check_text)
        
        if movie_key not in movies_data:
            movies_data[movie_key] = {
                "display_name": display_name,
                "predvd_ids": [],
                "hd_count": 0  
            }
        
        if quality == "CAM":
            movies_data[movie_key]["predvd_ids"].append(_id)
        else:
            movies_data[movie_key]["hd_count"] += 1 
            
    # Filter the scanned results
    delete_list = []
    only_predvd_list = []
    delete_ids = []
    
    for key, data in movies_data.items():
        predvd_count = len(data["predvd_ids"])
        hd_count = data["hd_count"]
        
        if predvd_count > 0: 
            formatted_name = f"`{data['display_name']}` \n<blockquote><b>[PreDVD: {predvd_count} | HD: {hd_count}]</b></blockquote>"
            
            if hd_count > 0:
                delete_list.append(formatted_name)
                delete_ids.extend(data["predvd_ids"])
            else:
                only_predvd_list.append(formatted_name)
                
    if not delete_list and not only_predvd_list:
        return await msg.edit("✨ **Database is clean!** No PreDVD or CAM prints found.")

    # Text Report Building
    report = "<blockquote>📊 <b>Database PreDVD Scan Report</b></blockquote>\n\n"
    
    if delete_list:
        report += f"<blockquote>🗑️ <b>Replaceable Early Prints (HD Available):</b></blockquote>\n"
        report += "(Safe to delete these PreDVD files)\n\n"
        for i, name in enumerate(delete_list[:30], 1): 
            report += f"{i}. {name}\n"
        if len(delete_list) > 30:
            report += f"... and {len(delete_list) - 30} more movies.\n"
        report += f"\n*Total PreDVD files waiting for deletion: {len(delete_ids)}*\n\n"
    else:
        report += "<blockquote>🗑️ <b>No replaceable PreDVD files found.</b></blockquote>\n\n"
        
    if only_predvd_list:
        report += f"<blockquote>⚠️ <b>Pending Upgrades (Only PreDVD Available):</b></blockquote>\n"
        report += "(Waiting for HD releases)\n\n"
        for i, name in enumerate(only_predvd_list[:30], 1):
            report += f"{i}. {name}\n"
        if len(only_predvd_list) > 30:
            report += f"... and {len(only_predvd_list) - 30} more movies.\n"

    # Export to .txt if the report is too long 
    full_report = "📊 DATABASE PREDVD SCAN REPORT\n=================================\n\n"
    if delete_list:
        full_report += f"🗑️ REPLACEABLE EARLY PRINTS (HD Available) - [{len(delete_ids)} Files]\n"
        full_report += "(Safe to delete these PreDVD files)\n---------------------------------\n"
        for i, name in enumerate(delete_list, 1):
            full_report += f"{i}. {name.replace('`', '')}\n"
        full_report += "\n"
    if only_predvd_list:
        full_report += f"⚠️ PENDING UPGRADES (Only PreDVD Available) - [{len(only_predvd_list)} Movies]\n"
        full_report += "(Waiting for HD releases)\n---------------------------------\n"
        for i, name in enumerate(only_predvd_list, 1):
            full_report += f"{i}. {name.replace('`', '')}\n"

    # Add Interactive Buttons
    buttons = []
    if delete_ids:
        TEMP_DELETE_DATA[message.from_user.id] = delete_ids
        buttons.append([InlineKeyboardButton("✅ Confirm & Delete PreDVDs", callback_data="confirm_delete_predvd")])
    buttons.append([InlineKeyboardButton("❌ Cancel", callback_data="cancel_delete")])
    
    reply_markup = InlineKeyboardMarkup(buttons)

    if len(report) > 4000 or len(delete_list) > 30 or len(only_predvd_list) > 30:
        chunk_size = 4000
        total_chunks = (len(full_report) // chunk_size) + 1
        for i in range(total_chunks):
            chunk = full_report[i * chunk_size : (i + 1) * chunk_size]
            if chunk.strip():
                await client.send_message(LOG_CHANNEL, f"**PreDVD Scan Report Part {i + 1}:**\n\n{chunk}")
        
        summary = "  **Database Scan Complete!**\n\nFull detailed list has been sent to your **Log Channel**.\n\nPlease check the logs and use the buttons below to take action."
        await msg.edit(summary, reply_markup=reply_markup)
    else:
        await msg.edit(report, reply_markup=reply_markup)


@Client.on_callback_query(filters.regex(r"^(confirm_delete_predvd|cancel_delete)$") & filters.user(ADMINS))
async def confirm_delete_cb(client, query):
    if query.data == "cancel_delete":
        if query.from_user.id in TEMP_DELETE_DATA:
            del TEMP_DELETE_DATA[query.from_user.id]
        
        try:
            await query.message.delete()
            if query.message.reply_to_message:
                await query.message.reply_to_message.delete()
        except:
            pass
            
        # FIX: Changed show_alert to False to remove the popup issue on mobile
        return await query.answer("❌ Deletion Cancelled!", show_alert=False)
        
    if query.data == "confirm_delete_predvd":
        delete_ids = TEMP_DELETE_DATA.get(query.from_user.id)
        if not delete_ids:
            try:
                await query.message.delete()
                if query.message.reply_to_message:
                    await query.message.reply_to_message.delete()
            except:
                pass
            return await query.answer("Session expired! Please run /cleandb again.", show_alert=True)
        
        # Fast & Safe Bulk Deletion
        try:
            result = await media_collection.delete_many({"_id": {"$in": delete_ids}})
            deleted_count = result.deleted_count
            success_text = f"**✅ Cleanup Success!**\n\nTotally **{deleted_count}** replaceable PreDVD files safely deleted from the database.\n*(Pending upgrades were kept safe)*"
            
            try:
                await query.message.delete()
                if query.message.reply_to_message:
                    await query.message.reply_to_message.delete()
            except:
                pass
                
            await client.send_message(query.message.chat.id, success_text)
            
        except Exception as e:
            try:
                await query.message.delete()
            except:
                pass
            await client.send_message(query.message.chat.id, f"**❌ Error during deletion:** `{e}`")
        finally:
            if query.from_user.id in TEMP_DELETE_DATA:
                del TEMP_DELETE_DATA[query.from_user.id]
