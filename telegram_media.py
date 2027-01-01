"""Fall back only when Telegram explicitly rejects a photo or its caption."""

from pyrogram.errors import (
    ExternalUrlInvalid,
    ImageProcessFailed,
    MediaCaptionTooLong,
    MediaEmpty,
    PhotoContentTypeInvalid,
    PhotoInvalid,
    PhotoInvalidDimensions,
    WebpageCurlFailed,
    WebpageMediaEmpty,
    WebpageNotFound,
    WebpageUrlInvalid,
)

PHOTO_ERRORS = (
    ExternalUrlInvalid,
    ImageProcessFailed,
    MediaCaptionTooLong,
    MediaEmpty,
    PhotoContentTypeInvalid,
    PhotoInvalid,
    PhotoInvalidDimensions,
    WebpageCurlFailed,
    WebpageMediaEmpty,
    WebpageNotFound,
    WebpageUrlInvalid,
)


async def edit_menu(query, photo, caption, markup):
    from pyrogram import enums
    from pyrogram.errors import MessageIdInvalid, MessageNotModified, QueryIdInvalid
    from pyrogram.types import InputMediaPhoto

    try:
        await query.answer()
    except QueryIdInvalid:
        return
    if not query.message:
        return
    options = dict(reply_markup=markup, parse_mode=enums.ParseMode.HTML)
    try:
        if not query.message.photo:
            return await query.message.edit_text(caption, **options)
        if photo:
            try:
                return await query.message.edit_media(
                    media=InputMediaPhoto(media=photo, caption=caption, parse_mode=enums.ParseMode.HTML),
                    reply_markup=markup,
                )
            except PHOTO_ERRORS:
                pass
        return await query.message.edit_caption(caption, **options)
    except (MessageNotModified, MessageIdInvalid):
        return
