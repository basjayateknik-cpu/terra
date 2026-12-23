import json,re,urllib.request,urllib.error
from pathlib import Path
from celery import shared_task
from .models import Material,Competency,MaterialMapping,AISetting

STOP={'dan','yang','dengan','untuk','sesuai','atau','dalam','pada','serta','terhadap','per','di','ke','of','the','and','to'}
def tokens(text): return {t for t in re.findall(r'[a-z0-9]+',text.lower()) if len(t)>2 and t not in STOP}

def call_sumopod(base_url,api_key,model,messages,timeout=30,max_tokens=700):
    url=base_url.rstrip('/')+'/chat/completions'
    payload=json.dumps({'model':model,'messages':messages,'temperature':0.2,'max_tokens':max_tokens}).encode('utf-8')
    req=urllib.request.Request(url,data=payload,method='POST',headers={'Content-Type':'application/json','Authorization':f'Bearer {api_key}','User-Agent':'TERA/0.1'})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as resp:
            data=json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        detail=e.read().decode('utf-8',errors='replace')[:300]
        try: detail=json.loads(detail).get('error',{}).get('message',detail)
        except Exception: pass
        raise RuntimeError(f'Sumopod HTTP {e.code}: {detail}')
    except urllib.error.URLError as e:
        raise RuntimeError(f'Gagal terhubung ke Sumopod: {e.reason}')
    choices=data.get('choices') or []
    if not choices: raise RuntimeError('Respons Sumopod tidak berisi choices.')
    content=(choices[0].get('message') or {}).get('content','') or ''
    # Reasoning models spend part of max_tokens on hidden reasoning; a cut-off answer is not usable JSON.
    if choices[0].get('finish_reason')=='length': raise TruncatedAI(content)
    return content.strip()

class TruncatedAI(RuntimeError):
    def __init__(self,partial=''):
        super().__init__('Jawaban AI terpotong karena melebihi batas panjang.');self.partial=partial

def extract_material(material):
    if not material.file: return material.notes,'Teks dari isian materi. URL eksternal tidak diambil secara otomatis.'
    return extract_path(material.file.path)

def extract_path(path):
    ext=Path(path).suffix.lower()
    if ext=='.pdf':
        from pypdf import PdfReader
        reader=PdfReader(path)
        if len(reader.pages)>500: raise ValueError('Maksimal 500 halaman.')
        text='\n'.join(p.extract_text() or '' for p in reader.pages)
    elif ext=='.docx':
        from docx import Document
        doc=Document(path)
        text='\n'.join([p.text for p in doc.paragraphs]+[' '.join(c.text for c in row.cells) for table in doc.tables for row in table.rows])
    elif ext=='.pptx':
        from pptx import Presentation
        text='\n'.join(s.text for slide in Presentation(path).slides for s in slide.shapes if hasattr(s,'text'))
    else: text=Path(path).read_text(encoding='utf-8',errors='replace')
    return text[:1_000_000],('Teks berhasil diekstraksi.' if text.strip() else 'Tidak ditemukan teks. Dokumen pindai perlu OCR atau transkrip; isikan ringkasan manual.')

def local_mapping(material,text):
    content=(material.title+'\n'+text+'\n'+material.notes).lower()
    terms=tokens(content); ranked=[]
    for competency in Competency.objects.all():
        keys=set(competency.keywords)|tokens(competency.name)
        matches=sorted(k for k in keys if k.lower() in content and (len(k)>4 or k.lower() in terms))
        exact=competency.code.lower() in terms
        if len(matches)<2 and not exact: continue
        score=min(99,round(100*(len(matches)+(3 if exact else 0))/max(len(keys),5)))
        if score<15 and not exact: continue
        fragments=[s.strip() for s in re.split(r'[\n.!?]',text) if any(k.lower() in s.lower() for k in matches)]
        evidence='Istilah: '+', '.join(matches[:8])+'. Kutipan: '+(' | '.join(fragments[:2])[:500] or material.title)
        ranked.append((score,competency,evidence))
    for score,c,evidence in sorted(ranked,key=lambda t:-t[0])[:6]:
        MaterialMapping.objects.update_or_create(material=material,competency=c,defaults={'score':score,'evidence':evidence,'approved':False})

def _json_object(raw):
    match=re.search(r'\{[\s\S]*\}',raw or '')
    if not match: raise ValueError('Output AI bukan JSON valid. Coba lagi atau kurangi jumlah modul/soal.')
    try: return json.loads(match.group(0))
    except json.JSONDecodeError: raise ValueError('Output AI terpotong atau bukan JSON valid. Coba lagi dengan jumlah modul/soal lebih sedikit.')

YOUTUBE_SEARCH='https://www.googleapis.com/youtube/v3/search'

def youtube_search(api_key,query,max_results=5,duration='medium'):
    """Embeddable, safe-search Indonesian YouTube results as [(video_id, title)]. Raises RuntimeError."""
    import urllib.parse
    params={'part':'snippet','q':query,'type':'video','maxResults':max_results,'videoEmbeddable':'true','safeSearch':'strict',
            'relevanceLanguage':'id','regionCode':'ID','key':api_key}
    if duration: params['videoDuration']=duration
    try:
        with urllib.request.urlopen(YOUTUBE_SEARCH+'?'+urllib.parse.urlencode(params),timeout=15) as resp:
            data=json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        try: detail=json.loads(e.read().decode('utf-8','replace')).get('error',{}).get('message','')
        except Exception: detail=''
        raise RuntimeError(f'YouTube HTTP {e.code}: {detail}'[:200])
    except urllib.error.URLError as e:
        raise RuntimeError(f'Gagal terhubung ke YouTube: {e.reason}')
    return [(it['id']['videoId'],(it.get('snippet') or {}).get('title','')) for it in data.get('items') or [] if (it.get('id') or {}).get('videoId')]

def attach_videos(api_key,lessons):
    """Fill lesson['url'] with a distinct YouTube video per lesson (using lesson['_video_query']). Returns how many got one."""
    from concurrent.futures import ThreadPoolExecutor
    def search(l):
        q=l.get('_video_query') or l['title']
        try: return youtube_search(api_key,q) or youtube_search(api_key,q,duration=None)  # 4-20 min first, then any length
        except RuntimeError: return []
    todo=[l for l in lessons if not l.get('url')]
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(search,todo))
    used=set();found=0
    for l,hits in zip(todo,results):
        pick=next((vid for vid,_ in hits if vid not in used),None)
        if pick: used.add(pick);l['url']=f'https://www.youtube.com/watch?v={pick}';found+=1
    return found

def ai_generate_course(cfg,sources,mode='all',lessons_count=5,questions_count=5,instructions='',existing_lessons=None):
    """Draft a course from source documents. Returns a dict for the builder form; nothing is saved.

    sources: list of (label, text, material_id_or_None). mode: all | lessons | quiz.
    """
    comps={c.code:c for c in Competency.objects.all().order_by('code')}
    budget=24000//max(1,len(sources)) if sources else 0
    src_text='\n\n'.join(f'[SUMBER {i+1}] {label}\n{text[:budget]}' for i,(label,text,_) in enumerate(sources))
    if mode=='quiz' and existing_lessons:
        src_text+='\n\n[MODUL KELAS SAAT INI]\n'+'\n\n'.join(f'{l.get("title","")}\n{l.get("body","")}' for l in existing_lessons)[:12000]
    if not src_text.strip(): raise ValueError('Sumber materi kosong. Pilih materi, unggah berkas, atau tempel teks silabus.')
    lesson_spec=('"lessons":[{"title":"judul modul","body":"isi bacaan 3-6 paragraf dipisah baris kosong, berisi penjelasan, langkah kerja, dan poin keselamatan sesuai sumber","source":1,"video_query":"3-6 kata kunci pencarian video YouTube berbahasa Indonesia untuk topik modul ini"}],' if mode in ('all','lessons') else '')
    quiz_spec=('"quiz":[{"question":"pertanyaan","options":["A","B","C","D"],"answer":0}],' if mode in ('all','quiz') else '')
    info_spec=('"title":"judul kelas","description":"2-3 kalimat ruang lingkup dan hasil belajar","category":"Teknis|HSE|Operasional|Kepemimpinan","duration_minutes":45,"competencies":["KODE"],' if mode=='all' else '')
    asks=[]
    if mode in ('all','lessons'): asks.append(f'tepat {lessons_count} modul berurutan dari dasar ke lanjut')
    if mode in ('all','quiz'): asks.append(f'tepat {questions_count} soal pilihan ganda (4 pilihan, satu jawaban benar, "answer" = indeks 0-3 pilihan benar, posisi jawaban benar bervariasi)')
    prompt=(
        'Susun pelatihan untuk teknisi berdasarkan SUMBER berikut. Buat '+' dan '.join(asks)+'.\n'
        'Gunakan Bahasa Indonesia. Isi harus bersumber dari dokumen; jangan mengarang angka, standar, atau prosedur yang tidak ada di sumber. '
        '"source" pada modul = nomor SUMBER yang paling banyak dipakai.\n'
        +(f'Instruksi tambahan dari pengelola: {instructions}\n' if instructions else '')
        +'Balas HANYA dengan JSON valid berbentuk:\n{'+info_spec+lesson_spec+quiz_spec+'"note":"catatan singkat bila sumber kurang lengkap"}\n\n'
        +(f'DAFTAR KOMPETENSI (pilih maksimal 4 kode yang relevan):\n'+'\n'.join(f'{c.code}: {c.name}' for c in comps.values())+'\n\n' if mode=='all' else '')
        +src_text
    )
    raw=call_sumopod(cfg.base_url,cfg.api_key,cfg.model,[
        {'role':'system','content':'Anda perancang kurikulum pelatihan teknik fasilitas gedung. Jawab hanya dalam JSON valid tanpa penjelasan tambahan.'},
        {'role':'user','content':prompt}
    ],timeout=170,max_tokens=16000)
    data=_json_object(raw)
    out={'note':str(data.get('note') or '').strip()[:500]}
    if mode=='all':
        out['title']=str(data.get('title') or '').strip()[:250]
        out['description']=str(data.get('description') or '').strip()[:2000]
        out['category']=str(data.get('category') or 'Teknis').strip()[:100] or 'Teknis'
        try: out['duration_minutes']=max(5,min(600,int(data.get('duration_minutes') or 45)))
        except (TypeError,ValueError): out['duration_minutes']=45
        out['competencies']=[comps[c].id for c in dict.fromkeys(str(x).strip().upper() for x in (data.get('competencies') or [])) if c in comps][:4]
    if mode in ('all','lessons'):
        lessons=[]
        for item in (data.get('lessons') or [])[:20]:
            if not isinstance(item,dict): continue
            title=str(item.get('title') or '').strip()[:250]; body=str(item.get('body') or '').strip()
            if not title or not body: continue
            lesson={'title':title,'body':body}
            try: src=sources[int(item.get('source'))-1]
            except (TypeError,ValueError,IndexError): src=None
            if src and src[2]: lesson['material']=src[2]
            lesson['_video_query']=str(item.get('video_query') or title).strip()[:120]
            lessons.append(lesson)
        if not lessons: raise ValueError('AI tidak menghasilkan modul yang valid. Coba lagi.')
        found=attach_videos(cfg.youtube_api_key,lessons) if getattr(cfg,'youtube_api_key','') else None
        for l in lessons: l.pop('_video_query',None)
        if found is not None:
            out['note']=(out['note']+' ' if out['note'] else '')+(f'Video YouTube dipilih otomatis untuk {found} dari {len(lessons)} modul; periksa relevansinya sebelum menyimpan.' if found else 'Video YouTube tidak ditemukan atau pencarian gagal; isi tautan video manual bila perlu.')
        out['lessons']=lessons
    if mode in ('all','quiz'):
        quiz=[]
        for item in (data.get('quiz') or [])[:30]:
            if not isinstance(item,dict): continue
            q=str(item.get('question') or '').strip(); opts=[str(o).strip() for o in (item.get('options') or []) if str(o).strip()][:4]
            try: ans=int(item.get('answer'))
            except (TypeError,ValueError): continue
            if q and len(opts)>=2 and 0<=ans<len(opts): quiz.append({'question':q[:500],'options':[o[:300] for o in opts],'answer':ans})
        if not quiz: raise ValueError('AI tidak menghasilkan soal kuis yang valid. Coba lagi.')
        out['quiz']=quiz
    return out

def ai_mapping(material,text,cfg):
    comps={c.code:c for c in Competency.objects.all().order_by('code')}
    comp_lines='\n'.join(f'{c.code}: {c.name} ({c.domain})' for c in comps.values())
    excerpt=(text or material.notes or material.title)[:7000]
    prompt=(
        'Petakan materi pelatihan berikut ke maksimal 6 kompetensi yang paling relevan dari daftar.\n'
        'Balas HANYA dengan JSON valid berbentuk:\n'
        '{"summary":"ringkasan 1 kalimat","mappings":[{"code":"KODE","score":85,"evidence":"alasan dan kutipan singkat"}]}\n\n'
        f'DAFTAR KOMPETENSI:\n{comp_lines}\n\n'
        f'JUDUL: {material.title}\nCATATAN: {material.notes}\nISI:\n{excerpt}'
    )
    raw=call_sumopod(cfg.base_url,cfg.api_key,cfg.model,[
        {'role':'system','content':'Anda asisten pemetaan kompetensi teknik. Jawab hanya dalam JSON valid tanpa penjelasan tambahan.'},
        {'role':'user','content':prompt}
    ],max_tokens=4000)
    match=re.search(r'\{[\s\S]*\}',raw)
    if not match: raise ValueError('Output AI bukan JSON valid.')
    parsed=json.loads(match.group(0))
    items=parsed.get('mappings') or []
    seen=set()
    for item in items[:6]:
        code=str(item.get('code','')).strip().upper()
        comp=comps.get(code)
        if not comp or code in seen: continue
        seen.add(code)
        try: score=max(1,min(99,int(round(float(item.get('score',70))))))
        except (TypeError,ValueError): score=70
        evidence=str(item.get('evidence','Usulan AI Sumopod.')).strip()[:600]
        MaterialMapping.objects.update_or_create(material=material,competency=comp,defaults={'score':score,'evidence':evidence,'approved':False})
    return str(parsed.get('summary','')).strip()

@shared_task
def analyze_material(material_id):
    material=Material.objects.get(pk=material_id)
    if material.status=='published': return
    try:
        text,note=extract_material(material)
        material.text=text
        material.extraction_status='ready' if (text.strip() or material.notes.strip()) else 'needs_text'
        material.status='review'
        MaterialMapping.objects.filter(material=material,approved=False).delete()
        cfg=AISetting.objects.order_by('id').first()
        if cfg and cfg.enabled and cfg.api_key.strip() and (text.strip() or material.notes.strip() or material.title.strip()):
            try:
                summary=ai_mapping(material,text,cfg)
                material.extraction_note=(note+' '+(summary+' ' if summary else '')+f'Dianalisis oleh AI Sumopod ({cfg.model}); hasil tetap memerlukan peninjauan.').strip()
            except Exception as exc:
                local_mapping(material,text)
                material.extraction_note=note+f' Pemetaan AI gagal ({str(exc)[:120]}); beralih ke kata kunci lokal.'
        else:
            local_mapping(material,text)
            material.extraction_note=note+' Mesin versi awal: pencocokan kata kunci lokal, bukan penilaian probabilitas AI.'
        material.save()
    except Exception:
        material.extraction_status='error';material.extraction_note='Berkas belum dapat dibaca. Periksa format, enkripsi, atau isi teks manual.';material.status='draft';material.save()
