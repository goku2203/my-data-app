class script(object):

    # ==========================================
    # 🟢 MAIN BOT COMMANDS TEXTS
    # ==========================================

    START_TXT = """<blockquote><b>⚡ Hᴇʏ {}!</b></blockquote>
    
<blockquote><b>⚔️ I am Mikasa, your loyal File Store Bot! 🧣❤️ Store unlimited files and keep them safe, always by your side. No files left behind! 🔥</b></blockquote>

<blockquote><b>🧣 Eʀᴇɴ... I'ʟʟ ᴘʀᴏᴛᴇᴄᴛ ʏᴏᴜʀ ғɪʟᴇs. Nᴏ ᴍᴀᴛᴛᴇʀ ᴡʜᴀᴛ... ❤️‍🔥</b></blockquote>"""

    HELP_TXT = """<b>👋 Welcome to the Help Menu!</b>

<i>Here is how you can easily find and download your favorite files:</i>

<blockquote><b>🔍 How to Search:</b>
Just type the <b>Movie or Series name</b> directly in the chat or group. <i>Make sure to check the spelling on Google first!</i></blockquote>

<blockquote><b>⚡ Extra Features:</b>
• <b>Latest Uploads:</b> Send /movies or /series in bot PM to see recently added lists.
• <b>Premium Access:</b> Use /plan to check <i>fast download</i> and <i>ad-free</i> options.</blockquote>

<i>Still facing an issue? Contact the admin for support!</i>"""

    MAINT_TXT = (
        "<b>⚠️ Bot is Under Maintenance! 🛠️</b>\n\n<i>5 to 10 minutes wait pannunga. Work nadanthutu irukku!</i>"
    )

    ABOUT_TXT = """<blockquote><b>🤖 ʙᴏᴛ ᴘʀᴏꜰɪʟᴇ</b></blockquote>

╭─❖ <b>sʏsᴛᴇᴍ ɪɴꜰᴏ</b>
├ 👤 <b>ᴍʏ ɴᴀᴍᴇ:</b> ᴍɪᴋᴀꜱᴀ ᴀᴄᴋᴇʀᴍᴀɴ
├ 🤖 <b>ʙᴏᴛ :</b> {}
├ 👑 <b>ᴄʀᴇᴀᴛᴏʀ :</b> <a href="https://t.me/Goku_Stark">Goku Stark</a>
├ 💻 <b>ʟᴀɴɢᴜᴀɢᴇ :</b> Python 3
├ 💾 <b>ᴅᴀᴛᴀʙᴀsᴇ :</b> MongoDB
╰ ☁️ <b>sᴇʀᴠᴇʀ :</b> Koyeb

<blockquote><b><i>❤️ I’ʟʟ Aʟᴡᴀʏs Bᴇ Hᴇʀᴇ Wʜᴇɴ Yᴏᴜ Nᴇᴇᴅ Mᴇ...</i></b></blockquote>"""




    # ==========================================
    # 🔴 ADMIN & SYSTEM LOG TEXTS
    # ==========================================
    LOG_TEXT_G = """<b>✨ ɴᴇᴡ ɢʀᴏᴜᴘ ᴄᴏɴɴᴇᴄᴛᴇᴅ</b>

╭─❖ <b>ɢʀᴏᴜᴘ ᴅᴇᴛᴀɪʟs</b>
├ 📌 <b>sᴛᴀᴛᴜs :</b> Active
├ 👥 <b>ɢʀᴏᴜᴘ :</b> {}
├ 🆔 <b>ɢʀᴏᴜᴘ ɪᴅ :</b> <code>{}</code>
├ 👤 <b>ᴍᴇᴍʙᴇʀs :</b> {}
╰ ➕ <b>ᴀᴅᴅᴇᴅ ʙʏ :</b> {}

<blockquote>⚙️ Waiting for admin setup...</blockquote>"""

    LOG_TEXT_P = """<b>✨ Nᴇᴡ Usᴇʀ</b>

<blockquote>👤 <b>Usᴇʀ :</b> {1}
🆔 <b>Usᴇʀ ID :</b> <code>{0}</code></blockquote>"""


    MISSING_LOG_TXT = """<b>✖️ Mɪssɪɴɢ Fɪʟᴇ</b>

<b>📁 Nᴀᴍᴇ ▼</b>
<blockquote><code>{2}</code></blockquote>

<blockquote>👤 <b>Usᴇʀ :</b> {0}
🆔 <b>Usᴇʀ ID :</b> <code>{1}</code>
🌐 <b>Sᴏᴜʀᴄᴇ :</b> {3}</blockquote>"""

    # ==========================================
    #   VERIFICATION LOG TEXT
    # ==========================================
    VERIFY_LOG_TXT = """<b>✅ Nᴇᴡ Usᴇʀ Vᴇʀɪғɪᴇᴅ!</b>\n
👤 <b>Usᴇʀ:</b> {mention}
🆔 <b>ɪᴅ:</b> <code>{id}</code>
⏳ <b>Mᴏᴅᴇ:</b> {mode}"""

# ==========================================
    # MISSING LOG - Number List
# ==========================================

# {0} = User Name
# {1} = User ID
# {2} = Query (Search)
# {3} = Source

    # ==========================================
    #   DELETED / MISSING FILE ALERT
    # ==========================================
    
    DELETED_FILE_TXT = """<b> 🗑️ File Not Found! (Deleted)</b>\n
<blockquote><b>Eng: </b><i>Sorry! This file was deleted because the HD version is available. Please search the channel or bot to get the HD file.
</i></blockquote>\n<blockquote><b>Tan: </b><i>Sorry! HD version vanthathunala intha file delete panniyachu. HD file-ku channel or bot-la search pannunga.</i></blockquote>"""

    # ==========================================
    # 🎬 MOVIE SEARCH & RESULTS TEXTS
    # ==========================================

    RESULT_TXT = (
    "<blockquote><b>⚡ Found something for you!</b></blockquote>\n"
    "[ ⌛ Only 1 minute left! Hurry! ]\n\n"
    "<i>Check the results below:</i>"
    )
    
    CUSTOM_FILE_CAPTION = """<b>📂 Filename:</b> <b><i>{file_caption}</i></b>\n
<b>💾 Size:</b> <b>{file_size}</b>\n
<blockquote><b>📢 Join Our Channels : 👇</b>\n
    <b>➠ <a href='https://t.me/+cuus3LKv3OwxYjJl'>Anime Single File</a></b>
    <b>➠ <a href='https://t.me/+LxPgPQsF7tExZmFl'>Naruto Channel</a></b>
    <b>➠ <a href='https://t.me/Anime_single'>Anime Lover's</a></b></blockquote>
━━━━━━━━━━━━━━━━━━
<b>⚠️ COPYRIGHT WARNING ⚠️</b>\n
<blockquote><i>This message will</i> <b>AUTO-DELETE</b> <i>in</i> <b>10 Minute</b> <i>to prevent copyright strikes! ⏳</i>\n
<b><i>Please forward or save this file immediately!</i></b></blockquote>"""

    SPOLL_NOT_FND = """<b>🎬 Movie Not Found! 😕</b>

🔍 <b>Eng:</b> I couldn't find your movie.
🔍 <b>Tan:</b> Nee thedina movie kidaikala bro.

💡 <b>Quick Fix / Try this:</b>
<blockquote>• 🔤 Check spelling / Spelling check pannunga.
• 🎯 Type movie name only / Name mattum type pannunga.
• 📂 Not in DB / Namma DB-la illama irukkalam.</blockquote>

🌐 <b>Still missing? Search on Google 👇</b>"""


    # ==========================================
    # 🔄 SYSTEM ALERTS & NOTIFICATIONS
    # ==========================================

    CHK_MOV_ALRT = """<b>♻️ Checking Database... Please Wait! ♻️</b>"""

    OLD_MES = """<b>  Request Expired!</b>
     <i>You are clicking an old message. Please request the file again.</i>"""
    
    MOV_NT_FND = """<b>  Movie Not Found!</b>

<i>This movie is not yet released or not added to my database.</i>

<i>Contact Admin to request this movie.</i>"""

    
    RESTART_GC_TXT = """<b>🔄 System Restarted!</b>

📅 <b>Date:</b> <code>{}</code>
⏰ <b>Time:</b> <code>{}</code>
🌐 <b>Zone:</b> <code>Asia/Kolkata</code>
⚙️ <b>Version:</b> <code>v2.0 [Stable]</code>"""
