from struct import pack
import re
import base64
from pyrogram.file_id import FileId
from pymongo.errors import DuplicateKeyError
from dataclasses import dataclass
from database.connection import database
from info import COLLECTION_NAME, USE_CAPTION_FILTER
from collections import defaultdict

media_collection = database[COLLECTION_NAME]


@dataclass(slots=True)
class Media:
    file_id: str
    file_name: str
    file_size: int
    file_ref: str | None = None
    file_type: str | None = None
    mime_type: str | None = None
    caption: str | None = None

    @classmethod
    def from_doc(cls, doc):
        return cls(doc['_id'], doc.get('file_name') or 'Unknown File',
                   doc.get('file_size') or 0, doc.get('file_ref'), doc.get('file_type'),
                   doc.get('mime_type'), doc.get('caption'))


async def save_file(media):
    """Preserve the existing Mongo document layout and indexing result codes."""
    file_id, file_ref = unpack_new_file_id(media.file_id)
    caption = getattr(media, "caption", None)
    if caption:
        caption = getattr(caption, 'html', str(caption))
    filename = media.file_name or caption or "Unknown File"
    if media.file_size is None:
        return False, 2
    doc = {
        '_id': file_id, 'file_ref': file_ref,
        'file_name': re.sub(r"[_+.-]", " ", filename),
        'file_size': int(media.file_size), 'file_type': media.file_type,
        'mime_type': getattr(media, 'mime_type', None), 'caption': caption,
    }
    try:
        await media_collection.insert_one(doc)
    except DuplicateKeyError:
        changes = {key: doc[key] for key in ('caption', 'file_ref') if doc[key]}
        if changes:
            await media_collection.update_one({'_id': file_id}, {'$set': changes})
        return False, 0
    return True, 1


async def get_search_results(query, file_type=None, max_results=10, offset=0, filter=False):
    """Try keywords, then fuzzy spelling, then spelling without the year."""
    query = query.strip()
    if not query or offset < 0 or max_results < 1:
        return [], '', 0
    junk_words = r"\b(movie|movies|download|tamil|telugu|malayalam|hindi|english|dubbed|hd|hq|1080p|720p|480p|4k|print|full|file|link|send|give|please|plz|bro|pro|sir|update)\b"
    clean_query = re.sub(junk_words, "", query, flags=re.IGNORECASE).strip()
    
    # FIX: Remove brackets () [] from query so that Year searches match accurately
    clean_query = re.sub(r'[\[\]\(\)\{\}]', ' ', clean_query).strip()
    clean_query = re.sub(r'\s+', ' ', clean_query).strip()
    
    if not clean_query:
        clean_query = query

    keywords = clean_query.split()

    def fuzzy(word):
        word = re.sub(r'(.)\1+', r'\1', word)
        return re.sub('[aeiouAEIOU]', '.', re.escape(word))

    patterns = [[re.escape(word) for word in keywords], [fuzzy(word) for word in keywords]]
    no_year = [fuzzy(word) for word in keywords if not re.fullmatch(r'\d{4}', word)]
    if no_year:
        patterns.append(no_year)

    for words in dict.fromkeys(map(tuple, patterns)):
        # Anchor the lookaheads so Mongo does not repeat them at every position.
        regex = re.compile('^' + ''.join(f'(?=.*{word})' for word in words), re.I | re.S)
        criteria = {'file_name': regex}
        if USE_CAPTION_FILTER:
            criteria = {'$or': [criteria, {'caption': regex}]}
        if file_type:
            criteria['file_type'] = file_type
        total = await media_collection.count_documents(criteria)
        if total:
            break
    else:
        return [], '', 0

    cursor = media_collection.find(criteria).sort([('file_size', 1), ('_id', 1)])
    docs = await cursor.skip(offset).limit(max_results).to_list(length=max_results)
    following = offset + max_results
    return [Media.from_doc(doc) for doc in docs], following if following < total else '', total


def extract_lookup_candidates(query: str):
    candidates = []
    
    def add(val):
        if not val or not isinstance(val, str):
            return
        val = val.strip()
        if val and val not in candidates:
            candidates.append(val)

    add(query)
    if re.match(r"^filep?\d*_", query):
        add(query.split("_", 1)[1])

    for sep in ['#', '-']:
        if sep in query:
            for p in reversed(query.split(sep)):
                add(p)

    if '_' in query:
        parts = query.split('_')
        for p in reversed(parts):
            add(p)
        for i in range(1, len(parts)):
            add('_'.join(parts[i:]))

    try:
        b64_pad = query + '=' * (-len(query) % 4)
        dec = base64.urlsafe_b64decode(b64_pad).decode('utf-8', errors='ignore').strip()
        if dec and dec.isprintable() and dec != query:
            add(dec)
            if re.match(r"^filep?\d*_", dec):
                add(dec.split("_", 1)[1])
            if '_' in dec:
                for p in reversed(dec.split('_')):
                    add(p)
    except Exception:
        pass

    valid = []
    for c in candidates:
        if re.match(r'^[A-Za-z0-9_-]+$', c) and len(c) >= 5:
            valid.append(c)
    if query not in valid:
        valid.insert(0, query)
    return valid

async def get_file_details(query):
    candidates = extract_lookup_candidates(str(query))
    # Keep the original priority while avoiding repeated scans for legacy references.
    for field in ('_id', 'file_ref'):
        docs = media_collection.find({field: {'$in': candidates}})
        found = {}
        async for doc in docs:
            found.setdefault(doc[field], doc)
            if doc[field] == candidates[0]:
                break
        for key in candidates:
            if key in found:
                return [Media.from_doc(found[key])]
    return []


def encode_file_id(s: bytes) -> str:
    r = b""
    n = 0
    for i in s + bytes([22]) + bytes([4]):
        if i == 0:
            n += 1
        else:
            if n:
                r += b"\x00" + bytes([n])
                n = 0
            r += bytes([i])
    return base64.urlsafe_b64encode(r).decode().rstrip("=")

def encode_file_ref(file_ref: bytes) -> str:
    return base64.urlsafe_b64encode(file_ref).decode().rstrip("=")

def unpack_new_file_id(new_file_id):
    """Return file_id, file_ref"""
    decoded = FileId.decode(new_file_id)
    file_id = encode_file_id(
        pack(
            "<iiqq",
            int(decoded.file_type),
            decoded.dc_id,
            decoded.media_id,
            decoded.access_hash
        )
    )
    file_ref = encode_file_ref(decoded.file_reference)
    return file_id, file_ref

async def get_movie_list(limit=20):
    cursor = media_collection.find({}, {"file_name": 1}).sort("$natural", -1).limit(100)
    files = await cursor.to_list(length=100)
    results = []
    for file in files:
        name = file.get("file_name") or ""
        if not re.search(r"(s\d{1,2}|season\s*\d+).*?(e\d{1,2}|episode\s*\d+)", name, re.I):
            results.append(name)
        if len(results) >= limit:
            break
    return results

async def get_series_grouped(limit=30):
    cursor = media_collection.find({}, {"file_name": 1}).sort("$natural", -1).limit(150)
    files = await cursor.to_list(length=150)
    grouped = defaultdict(list)
    for file in files:
        name = file.get("file_name") or ""
        match = re.search(r"(.*?)(?:S\d{1,2}|Season\s*\d+).*?(?:E|Ep|Episode)?(\d{1,2})", name, re.I)
        if match:
            title = match.group(1).strip().title()
            episode = int(match.group(2))
            grouped[title].append(episode)

    return {
        title: sorted(set(eps))[:10]
        for title, eps in grouped.items() if eps
    }
