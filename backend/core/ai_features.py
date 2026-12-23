"""AI assistants built on the Sumopod chat API.

Every function returns plain data for the frontend and saves nothing; people stay in control
of what is stored. Functions that handle employee data send codes (K01, M01) instead of
names and map them back afterwards, so names never leave TERA.
"""
import datetime
import json
import re
from collections import Counter

from django.utils import timezone

from .models import (AISetting, Assessment, CompetencyRecord, Course, Employee, Enrollment,
                     QuizAttempt, Standard, WorkOrder, Material)
from .tasks import TruncatedAI, _json_object, call_sumopod

SYSTEM = ('Anda asisten pengembangan kompetensi teknisi fasilitas gedung (HVAC, elektrikal, plumbing, K3). '
          'Gunakan Bahasa Indonesia yang jelas. Jangan mengarang fakta, angka, standar, atau prosedur yang tidak ada di data.')


class AIUnavailable(Exception):
    pass


def ai_config():
    cfg = AISetting.objects.order_by('id').first()
    if not (cfg and cfg.enabled and cfg.api_key.strip()):
        raise AIUnavailable('AI belum aktif. Isi API key di Administrasi → Pengaturan AI.')
    return cfg


# The configured model reasons before answering and that reasoning counts toward max_tokens,
# so budgets are generous; a truncated or malformed answer gets one retry with double the budget.
MIN_TOKENS = 6000


def ask_json(prompt, max_tokens=MIN_TOKENS, timeout=85):  # two attempts stay under the 180 s proxy timeout
    cfg = ai_config()
    messages = [{'role': 'system', 'content': SYSTEM + ' Jawab hanya dalam JSON valid tanpa penjelasan tambahan.'},
                {'role': 'user', 'content': prompt}]
    budget = max(max_tokens, MIN_TOKENS)
    for attempt in range(2):
        try:
            return _json_object(call_sumopod(cfg.base_url, cfg.api_key, cfg.model, messages, timeout=timeout, max_tokens=budget))
        except (TruncatedAI, ValueError):
            if attempt:
                raise ValueError('AI belum berhasil memberi jawaban lengkap setelah dua percobaan. Silakan coba lagi; '
                                 'bila berulang, persempit data (misalnya pilih periode atau lokasi tertentu).')
            budget *= 2


def ask_text(messages, max_tokens=3000, timeout=85):
    cfg = ai_config()
    msgs = [{'role': 'system', 'content': SYSTEM}] + messages
    try:
        return call_sumopod(cfg.base_url, cfg.api_key, cfg.model, msgs, timeout=timeout, max_tokens=max(max_tokens, 3000))
    except TruncatedAI as e:
        try:
            return call_sumopod(cfg.base_url, cfg.api_key, cfg.model, msgs, timeout=timeout, max_tokens=max(max_tokens, 3000) * 2)
        except TruncatedAI:
            if e.partial.strip():
                return e.partial.strip() + '\n\n(Jawaban terpotong karena terlalu panjang.)'
            raise ValueError('Jawaban AI terlalu panjang. Coba pertanyaan yang lebih spesifik.')


def _int(v, default=None):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _s(v, n=800):
    return str(v or '').strip()[:n]


# ---------------------------------------------------------------- 1 + 2: development advisor

def competency_gaps(employee):
    today = timezone.localdate()
    records = {r.competency_id: r for r in CompetencyRecord.objects.filter(employee=employee)}
    gaps = []
    for st in Standard.objects.filter(position=employee.position, level__gt=0).select_related('competency').order_by('competency__code'):
        r = records.get(st.competency_id)
        current = r.level if r and r.valid_until >= today else 0
        if current < st.level:
            gaps.append({'competency_id': st.competency_id, 'code': st.competency.code, 'name': st.competency.name,
                         'target': st.level, 'current': current,
                         'expired': bool(r and r.valid_until < today)})
    return gaps


def development_advice(employee, scope):
    """Recommend published courses and draft development plans for one employee."""
    gaps = competency_gaps(employee)
    enrolled = {e.course_id: e for e in Enrollment.objects.filter(employee=employee)}
    courses = list(Course.objects.filter(status='published').prefetch_related('competencies'))
    course_lines = [f'C{c.id}: {c.title} [{", ".join(x.code for x in c.competencies.all()) or "-"}]'
                    + (' (sudah selesai)' if c.id in enrolled and enrolled[c.id].completed_at else
                       ' (sedang diikuti)' if c.id in enrolled else '') for c in courses]
    wo = list(WorkOrder.objects.filter(employees=employee).order_by('-updated_at').values_list('title', 'asset', 'status')[:40])
    wo_lines = [f'- {t}' + (f' ({a})' if a else '') + f' [{s}]' for t, a, s in wo]
    # Mentor candidates: colleagues in scope holding a valid record at or above target. Sent as codes only.
    today = timezone.localdate()
    mentors, mentor_lines = {}, []
    gap_ids = [g['competency_id'] for g in gaps]
    for r in (CompetencyRecord.objects.filter(competency_id__in=gap_ids, employee__in=scope, employee__active=True,
                                               valid_until__gte=today).exclude(employee=employee)
              .select_related('employee', 'competency')):
        g = next(x for x in gaps if x['competency_id'] == r.competency_id)
        if r.level >= g['target']:
            code = mentors.setdefault(r.employee_id, f'M{len(mentors) + 1:02d}')
            mentor_lines.append(f'{code}: {r.competency.code} level {r.level}, {r.employee.position}')
    gap_lines = [f'{g["code"]} {g["name"]}: target {g["target"]}, saat ini {g["current"]}' + (' (kedaluwarsa)' if g['expired'] else '') for g in gaps]
    data = ask_json(
        'Berikan rekomendasi pengembangan untuk satu karyawan.\n'
        f'JABATAN: {employee.position} | BIDANG: {employee.field} | LOKASI: {employee.site}\n'
        'KESENJANGAN KOMPETENSI:\n' + ('\n'.join(gap_lines) or '(tidak ada kesenjangan terhadap standar jabatan)') + '\n\n'
        'KELAS TERBIT:\n' + ('\n'.join(course_lines) or '(belum ada)') + '\n\n'
        'WORK ORDER TERBARU KARYAWAN:\n' + ('\n'.join(wo_lines) or '(tidak ada)') + '\n\n'
        'CALON MENTOR (kode saja):\n' + ('\n'.join(mentor_lines) or '(tidak ada)') + '\n\n'
        'Aturan: rekomendasikan hanya kelas dari daftar (pakai kode C..), jangan kelas yang sudah selesai. '
        'Rencana hanya untuk kompetensi pada daftar kesenjangan. Mentor hanya dari daftar calon mentor yang memegang kompetensi itu.\n'
        'Balas JSON: {"summary":"2-3 kalimat","recommendations":[{"course":"C1","priority":"tinggi|sedang|rendah","reason":"alasan merujuk kesenjangan atau WO"}],'
        '"plans":[{"competency":"KODE","goal":"sasaran terukur","course":"C1 atau null","mentor":"M01 atau null","due_days":30}]}',
        max_tokens=2500)
    course_ids = {c.id for c in courses}
    by_code = {g['code']: g for g in gaps}
    code_to_emp = {v: k for k, v in mentors.items()}
    names = dict(Employee.objects.filter(pk__in=mentors).values_list('id', 'name'))
    recs = []
    for r in (data.get('recommendations') or [])[:8]:
        cid = _int(str(r.get('course', '')).lstrip('Cc'))
        if cid in course_ids and not (cid in enrolled and enrolled[cid].completed_at) and cid not in [x['course'] for x in recs]:
            recs.append({'course': cid, 'priority': _s(r.get('priority'), 20) or 'sedang', 'reason': _s(r.get('reason'), 500),
                         'enrolled': cid in enrolled})
    plans = []
    for p in (data.get('plans') or [])[:8]:
        g = by_code.get(_s(p.get('competency'), 16).upper())
        if not g or not _s(p.get('goal')):
            continue
        cid = _int(str(p.get('course') or '').lstrip('Cc'))
        mid = code_to_emp.get(_s(p.get('mentor'), 8).upper())
        days = max(7, min(365, _int(p.get('due_days'), 30)))
        plans.append({'competency': g['competency_id'], 'competency_code': g['code'], 'goal': _s(p.get('goal'), 1000),
                      'course': cid if cid in course_ids else None, 'mentor': mid, 'mentor_name': names.get(mid, ''),
                      'due_date': str(timezone.localdate() + datetime.timedelta(days=days))})
    return {'gaps': gaps, 'summary': _s(data.get('summary'), 1200), 'recommendations': recs, 'plans': plans}


# ---------------------------------------------------------------- 3: tutor

def tutor_answer(course, lesson, question, history):
    material_text = ''
    if isinstance(lesson.get('material'), int):
        m = Material.objects.filter(pk=lesson['material'], status='published').first()
        material_text = (m.text or m.notes or '')[:12000] if m else ''
    context = (f'KELAS: {course.title}\nMODUL: {lesson.get("title", "")}\nISI MODUL:\n{lesson.get("body", "")[:12000]}'
               + (f'\n\nDOKUMEN SUMBER MODUL:\n{material_text}' if material_text else ''))
    messages = [{'role': 'user', 'content':
                 'Anda tutor untuk peserta pelatihan. Jawab HANYA berdasarkan materi di bawah. Bila jawabannya tidak ada di materi, '
                 'katakan terus terang bahwa materi tidak membahasnya dan sarankan bertanya ke atasan atau asesor. '
                 'Untuk pekerjaan berisiko, ingatkan mengikuti SOP lokasi. Jawab ringkas (maksimal 3 paragraf atau daftar langkah).\n\n' + context},
                {'role': 'assistant', 'content': 'Baik, saya akan menjawab hanya berdasarkan materi tersebut.'}]
    for turn in history[-6:]:
        if isinstance(turn, dict) and turn.get('role') in ('user', 'assistant') and _s(turn.get('content')):
            messages.append({'role': turn['role'], 'content': _s(turn['content'], 2000)})
    messages.append({'role': 'user', 'content': question[:2000]})
    return ask_text(messages, max_tokens=3000)


# ---------------------------------------------------------------- 4: assessor assist

def assessment_suggestion(assessment, evidence_file_text=''):
    comp = assessment.competency
    target = Standard.objects.filter(competency=comp, position=assessment.employee.position).values_list('level', flat=True).first()
    data = ask_json(
        'Bantu asesor menilai bukti kompetensi. Skala rubrik 1-4 (1 belum mampu, 2 dengan bimbingan, 3 mandiri, 4 mampu membimbing). '
        'Nilai hanya dari bukti yang ada; bila bukti tidak menunjukkan aspek tertentu, beri nilai rendah dan sebutkan bukti yang kurang.\n'
        f'KOMPETENSI: {comp.code} {comp.name}\nDESKRIPSI: {comp.description or "-"}\n'
        f'JABATAN PESERTA: {assessment.employee.position} | TARGET LEVEL: {target if target is not None else "-"}\n'
        f'URAIAN BUKTI PESERTA:\n{assessment.evidence[:8000]}\n'
        + (f'\nISI BERKAS BUKTI:\n{evidence_file_text[:12000]}\n' if evidence_file_text else '\n(Tidak ada berkas bukti yang dapat dibaca.)\n')
        + 'Balas JSON: {"rubric":{"knowledge":1,"practice":1,"safety":1},'
        '"rationale":{"knowledge":"alasan","practice":"alasan","safety":"alasan"},'
        '"missing_evidence":["bukti yang sebaiknya diminta"],"notes_draft":"draf catatan pertimbangan asesor"}',
        max_tokens=1800)
    rubric = {}
    for k in ('knowledge', 'practice', 'safety'):
        v = _int((data.get('rubric') or {}).get(k))
        rubric[k] = v if v in (1, 2, 3, 4) else 1
    rationale = {k: _s((data.get('rationale') or {}).get(k), 600) for k in rubric}
    return {'rubric': rubric, 'rationale': rationale,
            'missing_evidence': [_s(x, 300) for x in (data.get('missing_evidence') or [])[:6] if _s(x)],
            'notes_draft': _s(data.get('notes_draft'), 2000), 'level': min(rubric.values())}


# ---------------------------------------------------------------- 5: team summary

def team_summary(perf):
    items = perf['items']
    if not items:
        raise ValueError('Tidak ada data karyawan dalam lingkup Anda.')
    labels = {x['employee_id']: f'K{i + 1:02d}' for i, x in enumerate(items)}
    lines = []
    for x in items:
        a = x['attendance'] or {}
        lines.append(f'{labels[x["employee_id"]]} | {x["position"]} | {x["site"]} | hadir {a.get("attendance_rate", "-")}% '
                     f'terlambat {a.get("late_days", "-")} hari | WO {x["wo"]["completed"]}/{x["wo"]["total"]} selesai | '
                     f'belajar {x["learning"]["completed"]}/{x["learning"]["enrolled"]} kelas, progres {x["learning"]["avg_progress"]} | '
                     f'KPI {x["kpi"]["avg"]} | skor {x["combined_score"]} ({x["grade"]})')
    data = ask_json(
        f'Buat ringkasan kinerja tim untuk atasan, {"semua periode (absensi memakai bulan terakhir tiap karyawan)" if perf["period"] == "all" else "periode " + perf["period"]}. Rujuk karyawan dengan kode K.. saja. '
        'Nilai "None" berarti data belum tersedia, bukan nol.\n'
        f'TOTAL: {json.dumps(perf["totals"], ensure_ascii=False)}\nPER KARYAWAN:\n' + '\n'.join(lines[:150]) + '\n\n'
        'Balas JSON: {"headline":"1 kalimat","highlights":["hal positif"],"concerns":["hal yang perlu perhatian, sebut kode K.."],'
        '"actions":["tindakan konkret untuk atasan"],"by_site":[{"site":"nama lokasi","note":"catatan"}]}',
        max_tokens=2000)
    names = {labels[x['employee_id']]: x['name'] for x in items}

    def unmask(text):
        return re.sub(r'\bK\d{2}\b', lambda m: names.get(m.group(0), m.group(0)), _s(text, 800))
    return {'period': perf['period'], 'headline': unmask(data.get('headline')),
            'highlights': [unmask(x) for x in (data.get('highlights') or [])[:6]],
            'concerns': [unmask(x) for x in (data.get('concerns') or [])[:8]],
            'actions': [unmask(x) for x in (data.get('actions') or [])[:6]],
            'by_site': [{'site': _s(s.get('site'), 150), 'note': unmask(s.get('note'))}
                        for s in (data.get('by_site') or [])[:10] if isinstance(s, dict)]}


# ---------------------------------------------------------------- 6: quiz analysis

def quiz_stats(course):
    attempts = list(QuizAttempt.objects.filter(enrollment__course=course).values_list('answers', flat=True))
    stats = []
    for q in course.quiz or []:
        picks = Counter(a.get(str(q['id'])) for a in attempts if isinstance(a, dict) and str(q['id']) in a)
        total = sum(picks.values())
        wrong = total - picks.get(q['answer'], 0)
        common_wrong = max(((k, v) for k, v in picks.items() if k != q['answer']), key=lambda t: t[1], default=(None, 0))
        stats.append({'id': q['id'], 'question': q['question'], 'attempts': total,
                      'wrong_rate': round(wrong / total * 100, 1) if total else None,
                      'common_wrong': q['options'][common_wrong[0]] if isinstance(common_wrong[0], int) and 0 <= common_wrong[0] < len(q['options']) else None})
    return stats, len(attempts)


def quiz_review(course):
    stats, n = quiz_stats(course)
    if not stats:
        raise ValueError('Pelatihan ini tidak memiliki kuis.')
    q_lines = [f'{q["id"]}: {q["question"]} | pilihan: {" / ".join(q["options"])} | kunci: {q["options"][q["answer"]]} | '
               f'salah {s["wrong_rate"] if s["wrong_rate"] is not None else "-"}% dari {s["attempts"]} jawaban'
               + (f' | jawaban salah terbanyak: {s["common_wrong"]}' if s['common_wrong'] else '')
               for q, s in zip(course.quiz, stats)]
    modules = '\n\n'.join(f'{l.get("title", "")}\n{l.get("body", "")[:3000]}' for l in course.lessons or [])[:14000]
    data = ask_json(
        f'Analisis kualitas kuis berdasarkan {n} percobaan peserta. Cari soal ambigu, kunci jawaban meragukan, '
        'soal yang jawabannya tidak dibahas di modul, dan bagian modul yang perlu diperjelas.\n'
        'SOAL:\n' + '\n'.join(q_lines) + '\n\nMODUL:\n' + modules + '\n\n'
        'Balas JSON: {"summary":"2 kalimat","items":[{"question_id":"id","issue":"masalah","suggestion":"perbaikan soal atau modul"}]}',
        max_tokens=2000)
    valid = {str(q['id']) for q in course.quiz}
    return {'attempts': n, 'stats': stats, 'summary': _s(data.get('summary'), 800),
            'items': [{'question_id': str(i.get('question_id')), 'issue': _s(i.get('issue'), 500), 'suggestion': _s(i.get('suggestion'), 800)}
                      for i in (data.get('items') or [])[:12] if isinstance(i, dict) and str(i.get('question_id')) in valid]}


# ---------------------------------------------------------------- 7: course ideas from work orders

def wo_course_ideas(scope, site=''):
    qs = WorkOrder.objects.filter(employees__in=scope).distinct()
    if site:
        qs = qs.filter(site=site)
    rows = list(qs.order_by('-updated_at').values_list('title', 'asset', 'site', 'status')[:400])
    if not rows:
        raise ValueError('Belum ada data work order dalam lingkup ini.')
    counts = Counter(re.sub(r'\s+', ' ', t.strip().lower()) for t, *_ in rows)
    wo_lines = [f'{n}x {t}' for t, n in counts.most_common(120)]
    sites = Counter(s for _, _, s, _ in rows)
    courses = list(Course.objects.prefetch_related('competencies').values_list('title', flat=True))
    from .models import Competency
    comp_lines = [f'{c.code}: {c.name}' for c in Competency.objects.order_by('code')]
    data = ask_json(
        'Dari pola work order berikut, usulkan topik pelatihan yang paling dibutuhkan teknisi. '
        'Utamakan pekerjaan yang sering muncul atau berisiko. Jangan usulkan topik yang sudah ada di daftar kelas.\n'
        f'LOKASI: {dict(sites.most_common(10))}\nJUDUL WO (frekuensi):\n' + '\n'.join(wo_lines) + '\n\n'
        'KELAS YANG SUDAH ADA:\n' + ('\n'.join(courses) or '(belum ada)') + '\n\nKOMPETENSI:\n' + '\n'.join(comp_lines) + '\n\n'
        'Balas JSON: {"ideas":[{"title":"judul kelas","reason":"alasan merujuk pola WO","wo_examples":["judul WO"],'
        '"competencies":["KODE"],"outline":["topik modul"]}]}',
        max_tokens=2500)
    codes = dict(Competency.objects.values_list('code', 'id'))
    ideas = []
    for i in (data.get('ideas') or [])[:8]:
        if not isinstance(i, dict) or not _s(i.get('title')):
            continue
        ideas.append({'title': _s(i.get('title'), 250), 'reason': _s(i.get('reason'), 600),
                      'wo_examples': [_s(x, 200) for x in (i.get('wo_examples') or [])[:4]],
                      'competencies': [codes[c] for c in dict.fromkeys(_s(x, 16).upper() for x in (i.get('competencies') or [])) if c in codes][:4],
                      'outline': [_s(x, 200) for x in (i.get('outline') or [])[:10] if _s(x)]})
    return {'wo_count': len(rows), 'ideas': ideas}


# ---------------------------------------------------------------- 8: course review

def course_review(payload):
    lessons = [l for l in (payload.get('lessons') or []) if isinstance(l, dict)]
    quiz = [q for q in (payload.get('quiz') or []) if isinstance(q, dict)]
    if not lessons:
        raise ValueError('Tambahkan minimal satu modul sebelum diperiksa.')
    mod = '\n\n'.join(f'MODUL {i + 1}: {_s(l.get("title"), 250)}\n{_s(l.get("body"), 4000)}' for i, l in enumerate(lessons))[:20000]
    qz = '\n'.join(f'SOAL {i + 1}: {_s(q.get("question"), 500)} | pilihan: {" / ".join(map(str, q.get("options") or []))} | '
                   f'kunci: {(q.get("options") or ["?"])[_int(q.get("answer"), 0)] if 0 <= _int(q.get("answer"), 0) < len(q.get("options") or []) else "?"}'
                   for i, q in enumerate(quiz))
    data = ask_json(
        'Tinjau draf kelas sebelum diterbitkan. Periksa: langkah K3 yang hilang untuk pekerjaan berisiko (LOTO, APD, izin kerja), '
        'informasi teknis yang tampak keliru atau tidak konsisten, kunci jawaban yang salah atau meragukan, soal yang jawabannya tidak ada di modul, '
        'serta bahasa yang terlalu sulit bagi teknisi. Jangan melaporkan hal kecil.\n'
        f'JUDUL: {_s(payload.get("title"), 250)}\nDESKRIPSI: {_s(payload.get("description"), 1000)}\n\n{mod}\n\n{qz or "(tanpa kuis)"}\n\n'
        'Balas JSON: {"verdict":"siap terbit|perlu perbaikan","summary":"1-2 kalimat",'
        '"issues":[{"severity":"tinggi|sedang|rendah","where":"Modul 2 / Soal 3 / Umum","issue":"masalah","fix":"saran perbaikan"}]}',
        max_tokens=2200)
    order = {'tinggi': 0, 'sedang': 1, 'rendah': 2}
    issues = [{'severity': _s(i.get('severity'), 10).lower() or 'sedang', 'where': _s(i.get('where'), 60),
               'issue': _s(i.get('issue'), 500), 'fix': _s(i.get('fix'), 600)}
              for i in (data.get('issues') or [])[:15] if isinstance(i, dict) and _s(i.get('issue'))]
    issues.sort(key=lambda i: order.get(i['severity'], 1))
    return {'verdict': _s(data.get('verdict'), 30), 'summary': _s(data.get('summary'), 600), 'issues': issues}


# ---------------------------------------------------------------- 9 + 10: lesson tools

LESSON_TOOLS = {
    'summary': ('Tulis bagian "Ringkasan" berisi 3-5 poin terpenting dari modul.', 'append'),
    'checklist': ('Tulis bagian "Checklist Lapangan" berisi langkah yang bisa dicentang teknisi saat bekerja, urut, singkat, termasuk poin K3.', 'append'),
    'simplify': ('Tulis ulang isi modul dengan bahasa sederhana untuk teknisi lapangan. Pertahankan seluruh langkah, angka, dan peringatan keselamatan.', 'replace'),
    'translate': ('Terjemahkan isi modul ke Bahasa Indonesia yang baku dan mudah dipahami teknisi. Istilah teknis umum boleh tetap dalam bahasa aslinya.', 'replace'),
}


def lesson_tool(action, title, body):
    if action not in LESSON_TOOLS:
        raise ValueError('Aksi tidak dikenal.')
    if not _s(body):
        raise ValueError('Isi bacaan modul masih kosong.')
    instruction, how = LESSON_TOOLS[action]
    text = ask_text([{'role': 'user', 'content':
                      f'{instruction} Gunakan hanya informasi dari modul. Format teks biasa: paragraf dipisah baris kosong, '
                      'butir diawali "- ", langkah diawali "1. ". Tanpa markdown tebal/judul, tanpa pembuka atau penutup.\n\n'
                      f'JUDUL MODUL: {title}\nISI MODUL:\n{body[:15000]}'}], max_tokens=8000).strip()
    text = re.sub(r'\*\*|__|^#+\s*', '', text, flags=re.M)
    text = re.sub(r'^\s*[-*]\s+(\d+[.)])\s*', r'\1 ', text, flags=re.M)  # '- 1. x' -> '1. x'
    if not text:
        raise ValueError('AI tidak menghasilkan teks.')
    if how == 'append':
        heading = 'Ringkasan' if action == 'summary' else 'Checklist Lapangan'
        text = re.sub(rf'^\s*{heading}\s*:?\s*\n', '', text, flags=re.I)
        return {'body': f'{body.rstrip()}\n\n{heading}:\n{text}', 'mode': how}
    return {'body': text, 'mode': how}
