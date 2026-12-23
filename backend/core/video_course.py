"""Build course modules from YouTube videos: one video = one module, text and quiz written by Gemini from the video itself."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .tasks import youtube_search

MAX_VIDEOS = 8
MAX_VIDEO_MINUTES = 60
GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
# Tried in order when a model is overloaded (429/5xx); Gemini models are frequently at capacity.
FALLBACK_MODELS = ['gemini-2.5-flash', 'gemini-flash-latest', 'gemini-2.5-flash-lite']
_ID = re.compile(r'(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})')


def youtube_id(value):
    value = str(value or '').strip()
    if re.fullmatch(r'[A-Za-z0-9_-]{11}', value):
        return value
    m = _ID.search(value)
    return m.group(1) if m else None


def watch_url(vid):
    return f'https://www.youtube.com/watch?v={vid}'


def _iso_seconds(iso):
    m = re.fullmatch(r'P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', iso or '')
    if not m:
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def _clock(seconds):
    if seconds is None:
        return ''
    h, rem = divmod(seconds, 3600)
    return f'{h}:{rem // 60:02d}:{rem % 60:02d}' if h else f'{rem // 60}:{rem % 60:02d}'


def youtube_details(api_key, ids):
    """{video_id: {'title','channel','seconds','thumbnail'}} for public videos (unknown ids are absent)."""
    if not ids:
        return {}
    params = urllib.parse.urlencode({'part': 'snippet,contentDetails', 'id': ','.join(ids), 'key': api_key})
    try:
        with urllib.request.urlopen('https://www.googleapis.com/youtube/v3/videos?' + params, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except (urllib.error.URLError, ValueError) as e:
        raise RuntimeError(f'Gagal membaca detail video YouTube: {getattr(e, "reason", e)}')
    out = {}
    for it in data.get('items') or []:
        sn = it.get('snippet') or {}
        out[it['id']] = {
            'title': sn.get('title', ''),
            'channel': sn.get('channelTitle', ''),
            'seconds': _iso_seconds((it.get('contentDetails') or {}).get('duration')),
            'thumbnail': ((sn.get('thumbnails') or {}).get('medium') or {}).get('url', ''),
        }
    return out


def youtube_search_details(api_key, query):
    hits = youtube_search(api_key, query, max_results=8) or youtube_search(api_key, query, max_results=8, duration=None)
    info = youtube_details(api_key, [vid for vid, _ in hits])
    rows = []
    for vid, title in hits:
        d = info.get(vid, {})
        rows.append({'id': vid, 'url': watch_url(vid), 'title': d.get('title') or title, 'channel': d.get('channel', ''),
                     'thumbnail': d.get('thumbnail', ''), 'seconds': d.get('seconds'), 'duration': _clock(d.get('seconds'))})
    return rows


def _prompt(n_questions, instructions, topic):
    return (
        'Tonton video ini lalu susun SATU modul pelatihan untuk teknisi fasilitas gedung, dalam Bahasa Indonesia.\n'
        'Semua isi HARUS berasal dari apa yang diucapkan atau diperlihatkan di video. Jangan menambah angka, standar, '
        'atau prosedur yang tidak ada di video.\n'
        + (f'Topik kelas: {topic}\n' if topic else '')
        + (f'Instruksi tambahan dari pengelola: {instructions}\n' if instructions else '')
        + 'Balas HANYA JSON valid berbentuk:\n'
        '{"relevant":true,"title":"judul modul","body":"isi bacaan 3-6 paragraf dipisah baris kosong: penjelasan, '
        'langkah kerja berurutan (boleh daftar bernomor), poin keselamatan; sebut menit penting dalam format (mm:ss)",'
        f'"quiz":[{{"question":"pertanyaan","options":["A","B","C","D"],"answer":0}}],"note":"catatan singkat"}}\n'
        f'Buat tepat {n_questions} soal pilihan ganda dari isi video (4 pilihan, satu benar, "answer" = indeks 0-3, '
        'posisi jawaban benar bervariasi).\n'
        '"relevant" = false bila video bukan materi teknis yang layak untuk pelatihan'
        + (' atau tidak membahas topik kelas' if topic else '')
        + '; jelaskan alasannya di "note".'
    )


def _gemini_call(api_key, model, video_url, prompt):
    body = {'contents': [{'parts': [{'file_data': {'file_uri': video_url}}, {'text': prompt}]}],
            'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.2}}
    req = urllib.request.Request(GEMINI_URL.format(model=urllib.parse.quote(model)), data=json.dumps(body).encode('utf-8'),
                                 headers={'x-goog-api-key': api_key, 'Content-Type': 'application/json', 'User-Agent': 'TERA/0.1'})
    with urllib.request.urlopen(req, timeout=240) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    cand = (data.get('candidates') or [{}])[0]
    text = ''.join(p.get('text', '') for p in (cand.get('content') or {}).get('parts') or [] if not p.get('thought'))
    if not text.strip():
        raise RuntimeError(f'Gemini tidak memberi jawaban ({cand.get("finishReason") or "kosong"}).')
    m = re.search(r'\{[\s\S]*\}', text)
    if not m:
        raise RuntimeError('Jawaban Gemini bukan JSON.')
    return json.loads(m.group(0))


def gemini_video_module(api_key, model, vid, n_questions, instructions='', topic=''):
    """One module dict {'title','body','quiz','relevant','note'} for a video. Raises RuntimeError with a readable reason."""
    prompt = _prompt(n_questions, instructions, topic)
    models = list(dict.fromkeys([model or FALLBACK_MODELS[0]] + FALLBACK_MODELS))
    last = 'tidak diketahui'
    for i, m in enumerate(models):
        try:
            return _gemini_call(api_key, m, watch_url(vid), prompt)
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read().decode('utf-8', 'replace')).get('error', {}).get('message', '')
            except Exception:
                detail = ''
            last = f'Gemini HTTP {e.code}: {detail}'[:220]
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (i + 1))
                continue
            if e.code == 404:  # model name not available on this key: try the next one
                continue
            raise RuntimeError(last)
        except (urllib.error.URLError, TimeoutError) as e:
            last = f'Gagal terhubung ke Gemini: {getattr(e, "reason", e)}'
        except (ValueError, json.JSONDecodeError):
            last = 'Jawaban Gemini tidak dapat dibaca.'
    raise RuntimeError(last)


def _clean_quiz(items, limit):
    quiz = []
    for item in (items or [])[:limit]:
        if not isinstance(item, dict):
            continue
        q = str(item.get('question') or '').strip()
        opts = [str(o).strip() for o in (item.get('options') or []) if str(o).strip()][:4]
        try:
            ans = int(item.get('answer'))
        except (TypeError, ValueError):
            continue
        if q and len(opts) >= 2 and 0 <= ans < len(opts):
            quiz.append({'question': q[:500], 'options': [o[:300] for o in opts], 'answer': ans})
    return quiz


def ai_course_from_videos(cfg, video_ids, n_questions=3, instructions='', topic=''):
    """Builder-form draft: one lesson per usable video (in the given order) plus the combined quiz. Nothing is saved."""
    info = {}
    if cfg.youtube_api_key:
        try:
            info = youtube_details(cfg.youtube_api_key, video_ids)
        except RuntimeError:
            info = {}
        too_long = [v for v in video_ids if (info.get(v, {}).get('seconds') or 0) > MAX_VIDEO_MINUTES * 60]
        if too_long:
            names = ', '.join(f'"{info[v]["title"][:60]}" ({_clock(info[v]["seconds"])})' for v in too_long)
            raise ValueError(f'Video lebih dari {MAX_VIDEO_MINUTES} menit tidak diproses: {names}. Pilih video yang lebih pendek.')

    def work(vid):
        try:
            return vid, gemini_video_module(cfg.gemini_api_key, cfg.gemini_model, vid, n_questions, instructions, topic), None
        except RuntimeError as e:
            return vid, None, str(e)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(work, video_ids))
    lessons, quiz, notes = [], [], []
    for vid, data, err in results:
        label = f'"{(info.get(vid, {}).get("title") or vid)[:70]}"'
        if err:
            notes.append(f'{label} dilewati: {err}')
            continue
        title = str(data.get('title') or '').strip()[:250]
        body = str(data.get('body') or '').strip()
        if data.get('relevant') is False or not title or not body:
            notes.append(f'{label} dilewati: {str(data.get("note") or "isi video tidak cocok untuk modul").strip()[:200]}')
            continue
        lessons.append({'title': title, 'body': body, 'url': watch_url(vid)})
        quiz += _clean_quiz(data.get('quiz'), n_questions)
    if not lessons:
        raise ValueError('Tidak ada video yang berhasil diubah menjadi modul. ' + ' '.join(notes)[:800])
    minutes = sum((info.get(v, {}).get('seconds') or 600) for v, d, e in results if d and not e) // 60
    out = {
        'lessons': lessons,
        'quiz': quiz,
        'description': f'Kelas disusun dari {len(lessons)} video YouTube. Setiap modul berisi video, ringkasan bacaan, dan soal dari isi video tersebut.',
        'duration_minutes': max(5, min(600, minutes + 5 * len(lessons) + 2 * len(quiz))),
        'note': ' '.join(notes)[:900],
    }
    if topic:
        out['title'] = topic[:250]
    return out
