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
    return (choices[0].get('message') or {}).get('content','').strip()

def extract_material(material):
    if not material.file: return material.notes,'Teks dari isian materi. URL eksternal tidak diambil secara otomatis.'
    path=material.file.path; ext=Path(path).suffix.lower()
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
    ])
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
