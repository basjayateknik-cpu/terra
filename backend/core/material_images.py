"""Extract figures from a material's source file (PDF/DOCX/PPTX) and pick which ones belong to which lesson."""
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path

from django.conf import settings

MIN_SIDE = 120          # px; smaller images are icons/bullets
MIN_AREA = 150 * 150
MAX_ASPECT = 5          # thinner than 1:5 is a rule/banner
MAX_PER_MATERIAL = 60
MAX_PER_LESSON = 3
MAX_PX = 1400
_WORD = re.compile(r'[a-z0-9]{4,}')


def _words(text):
    return set(_WORD.findall((text or '').lower()))


def _to_jpeg(data):
    """Normalise to RGB JPEG (fpdf can't read every PDF image encoding). None if unusable."""
    from PIL import Image
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        return None
    w, h = img.size
    if min(w, h) < MIN_SIDE or w * h < MIN_AREA or max(w, h) / max(1, min(w, h)) > MAX_ASPECT:
        return None
    if img.mode in ('RGBA', 'LA', 'P'):
        img = img.convert('RGBA')
        bg = Image.new('RGB', img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    elif img.mode != 'RGB':
        img = img.convert('RGB')
    img.thumbnail((MAX_PX, MAX_PX))
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=85)
    return out.getvalue()


def _raw_images(path):
    """Yield (bytes, context_text, position 0..1) in document order."""
    ext = Path(path).suffix.lower()
    if ext == '.pdf':
        from pypdf import PdfReader
        pages = PdfReader(path).pages
        n = len(pages)
        for i, page in enumerate(pages):
            try:
                imgs = list(page.images)
            except Exception:
                continue
            if not imgs:
                continue
            text = page.extract_text() or ''
            for img in imgs:
                yield img.data, text, i / max(1, n - 1)
    elif ext == '.pptx':
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        slides = list(Presentation(path).slides)
        n = len(slides)
        for i, slide in enumerate(slides):
            text = '\n'.join(s.text for s in slide.shapes if hasattr(s, 'text'))
            for s in slide.shapes:
                if s.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    try:
                        yield s.image.blob, text, i / max(1, n - 1)
                    except Exception:
                        continue
    elif ext == '.docx':
        from docx import Document
        doc = Document(path)
        paras = doc.paragraphs
        n = len(paras)
        rels = doc.part.related_parts
        for i, p in enumerate(paras):
            for blip in p._p.xpath('.//a:blip'):
                rid = blip.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
                part = rels.get(rid)
                if part is None:
                    continue
                context = '\n'.join(x.text for x in paras[max(0, i - 3):i + 4])
                yield part.blob, context, i / max(1, n - 1)


def material_images(material):
    """Cached list of {'path','context','pos'} for a material's file. Empty when it has no usable figures."""
    if not material.file:
        return []
    folder = Path(settings.MEDIA_ROOT) / 'material_images' / str(material.pk)
    index = folder / 'index.json'
    if index.exists():
        try:
            data = json.loads(index.read_text(encoding='utf-8'))
            if data.get('source') == material.file.name:
                return [dict(x, path=str(folder / x['file'])) for x in data['images'] if (folder / x['file']).exists()]
        except (ValueError, KeyError):
            pass
    try:
        raw = list(_raw_images(material.file.path))
    except Exception:
        raw = []
    # An image repeated on many pages is a logo or letterhead, not a figure.
    counts = Counter(hashlib.sha1(d).hexdigest() for d, _, _ in raw)
    repeat_limit = max(2, len({pos for _, _, pos in raw}) // 3)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('*.jpg'):
        old.unlink()
    images, seen = [], set()
    for data, context, pos in raw:
        digest = hashlib.sha1(data).hexdigest()
        if digest in seen or counts[digest] > repeat_limit:
            continue
        seen.add(digest)
        jpeg = _to_jpeg(data)
        if not jpeg:
            continue
        name = f'{len(images) + 1:03d}.jpg'
        (folder / name).write_bytes(jpeg)
        images.append({'file': name, 'context': context[:3000], 'pos': round(pos, 4)})
        if len(images) >= MAX_PER_MATERIAL:
            break
    index.write_text(json.dumps({'source': material.file.name, 'images': images}), encoding='utf-8')
    return [dict(x, path=str(folder / x['file'])) for x in images]


def assign_images(course, lessons):
    """Map lesson id -> [(image path, caption)], using each lesson's own source material,
    otherwise the course's materials. Every figure goes to at most one lesson."""
    from .models import Material
    all_lessons = course.lessons or []
    fallback = list(course.materials.filter(status='published'))
    by_material = {}
    for l in all_lessons:
        mid = l.get('material')
        mats = [m for m in Material.objects.filter(pk=mid, status='published')] if isinstance(mid, int) else fallback
        for m in mats:
            by_material.setdefault(m.pk, (m, []))[1].append(l)
    result = {}
    for material, users in by_material.values():
        imgs = material_images(material)
        if not imgs:
            continue
        lesson_words = [_words(f'{l.get("title", "")} {l.get("body", "")}') for l in users]
        for img in imgs:
            ctx = _words(img['context'])
            scores = [len(ctx & w) for w in lesson_words]
            best = max(scores)
            # Pages with no shared vocabulary follow document order (lessons go from start to end of the source).
            k = scores.index(best) if best >= 3 else min(len(users) - 1, int(img['pos'] * len(users)))
            slot = result.setdefault(str(users[k].get('id')), [])
            if len(slot) < MAX_PER_LESSON:
                slot.append((img['path'], material.title))
    wanted = {str(l.get('id')) for l in lessons}
    return {k: v for k, v in result.items() if k in wanted}
