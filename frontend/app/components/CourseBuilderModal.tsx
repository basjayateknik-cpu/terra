"use client";
import React, { useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  BookOpen,
  ClipboardCheck,
  Plus,
  Sparkles,
  Trash2,
  Video,
  X,
} from "lucide-react";

type Row = Record<string, any>;

interface LessonDraft {
  id: string;
  title: string;
  url: string;
  body: string;
  material: number | null;
}

interface QuizDraft {
  id: string;
  question: string;
  options: string[];
  answer: number;
}

export interface CourseBuilderModalProps {
  initial?: Row | null;
  materials: { value: number; label: string }[];
  competencies: { value: number; label: string }[];
  busy: boolean;
  participantCount?: number;
  aiEnabled?: boolean;
  sourceMaterials?: { value: number; label: string }[];
  onGenerate?: (form: FormData) => Promise<Row>;
  /** Gemini key saved: modules can be written from YouTube videos. */
  videoEnabled?: boolean;
  onVideoSearch?: (query: string) => Promise<Row[]>;
  onReview?: (payload: Row) => Promise<Row>;
  onLessonTool?: (action: string, title: string, body: string) => Promise<Row>;
  onCancel: () => void;
  onSave: (payload: Row, editId?: number) => Promise<void>;
  onDelete?: (id: number) => Promise<void>;
}

export default function CourseBuilderModal({
  initial,
  materials,
  competencies,
  busy,
  participantCount = 0,
  aiEnabled = false,
  sourceMaterials = [],
  onGenerate,
  videoEnabled = false,
  onVideoSearch,
  onReview,
  onLessonTool,
  onCancel,
  onSave,
  onDelete,
}: CourseBuilderModalProps) {
  const [tab, setTab] = useState<"info" | "lessons" | "quiz">("info");
  const [title, setTitle] = useState(initial?.title || "");
  const [category, setCategory] = useState(initial?.category || "Teknis");
  const [duration, setDuration] = useState<number>(initial?.duration_minutes || 45);
  const [passScore, setPassScore] = useState<number>(initial?.pass_score ?? 70);
  const [status, setStatus] = useState(initial?.status || "published");
  const [description, setDescription] = useState(initial?.description || "");
  const [selectedMats, setSelectedMats] = useState<number[]>(initial?.materials || []);
  const [selectedComps, setSelectedComps] = useState<number[]>(initial?.competencies || []);

  const [lessons, setLessons] = useState<LessonDraft[]>(() => {
    if (Array.isArray(initial?.lessons) && initial.lessons.length) {
      return initial.lessons.map((l: Row, idx: number) => ({
        id: String(l.id || idx + 1),
        title: l.title || "",
        url: l.url || "",
        body: l.body || "",
        material: typeof l.material === "number" ? l.material : null,
      }));
    }
    return [
      {
        id: "1",
        title: "Pendahuluan & Tujuan Pembelajaran",
        url: "",
        body: "",
        material: null,
      },
    ];
  });

  const [quiz, setQuiz] = useState<QuizDraft[]>(() => {
    // `quiz` (with answer keys) is only sent to admin/HR; fall back to questions without keys.
    const source = Array.isArray(initial?.quiz) ? initial.quiz : initial?.quiz_questions;
    if (Array.isArray(source) && source.length) {
      return source.map((q: Row, idx: number) => {
        const options = Array.isArray(q.options) ? [...q.options] : [];
        while (options.length < 4) options.push("");
        return {
          id: String(q.id || `q${idx + 1}`),
          question: q.question || "",
          options: options.slice(0, 4),
          answer: typeof q.answer === "number" ? q.answer : 0,
        };
      });
    }
    return [];
  });

  const [localError, setLocalError] = useState("");
  const letters = ["A", "B", "C", "D"];

  // --- AI draft generation ---
  const [aiOpen, setAiOpen] = useState(!!initial?.ai_seed);
  const [aiMode, setAiMode] = useState<"all" | "lessons" | "quiz" | "video">(
    aiEnabled || !videoEnabled ? "all" : "video",
  );
  const [vidQuery, setVidQuery] = useState("");
  const [vidResults, setVidResults] = useState<Row[]>([]);
  const [vidPicked, setVidPicked] = useState<string[]>([]);
  const [vidPaste, setVidPaste] = useState("");
  const [vidQuestions, setVidQuestions] = useState(3);
  const [vidSearching, setVidSearching] = useState(false);
  const pastedVideos = vidPaste.split(/\s+/).filter((v) => v.trim());
  const videoCount = new Set([...vidPicked, ...pastedVideos]).size;

  const searchVideos = async () => {
    if (!onVideoSearch || !vidQuery.trim()) return;
    setLocalError("");
    setVidSearching(true);
    try {
      setVidResults(await onVideoSearch(vidQuery.trim()));
    } catch (err: any) {
      setLocalError(err.message || "Pencarian video gagal.");
    } finally {
      setVidSearching(false);
    }
  };
  const [aiMats, setAiMats] = useState<number[]>([]);
  const [aiFile, setAiFile] = useState<File | null>(null);
  const [aiText, setAiText] = useState<string>(initial?.ai_seed || "");
  const [review, setReview] = useState<Row | null>(null);
  const [reviewBusy, setReviewBusy] = useState(false);
  const [toolBusy, setToolBusy] = useState<number | null>(null);

  const runReview = async () => {
    if (!onReview) return;
    setLocalError("");
    setReviewBusy(true);
    try {
      setReview(
        await onReview({
          title,
          description,
          lessons: lessons.map((l) => ({ title: l.title, body: l.body })),
          quiz: quiz.map((q) => ({ question: q.question, options: q.options, answer: q.answer })),
        }),
      );
    } catch (err: any) {
      setLocalError(err.message || "Pemeriksaan AI gagal.");
    } finally {
      setReviewBusy(false);
    }
  };

  const runLessonTool = async (idx: number, action: string) => {
    if (!onLessonTool || !action) return;
    const l = lessons[idx];
    if (!l.body.trim()) {
      setLocalError(`Isi bacaan modul ${idx + 1} masih kosong.`);
      return;
    }
    if ((action === "simplify" || action === "translate") && !window.confirm("Isi bacaan modul ini akan diganti dengan hasil AI. Lanjutkan?"))
      return;
    setLocalError("");
    setToolBusy(idx);
    try {
      const r = await onLessonTool(action, l.title, l.body);
      updateLesson(idx, { body: r.body });
    } catch (err: any) {
      setLocalError(err.message || "Alat AI gagal.");
    } finally {
      setToolBusy(null);
    }
  };
  const [aiInstr, setAiInstr] = useState("");
  const [aiLessons, setAiLessons] = useState(5);
  const [aiQuestions, setAiQuestions] = useState(5);
  const [aiBusy, setAiBusy] = useState(false);
  const [aiNote, setAiNote] = useState("");

  const hasContent = (m: typeof aiMode) =>
    (m !== "quiz" && lessons.some((l) => l.title.trim() || l.body.trim())) ||
    (m !== "lessons" && quiz.length > 0);

  const runVideoAi = async () => {
    if (!onGenerate) return;
    setLocalError("");
    setAiNote("");
    if (!videoCount) {
      setLocalError("Centang video dari hasil pencarian atau tempel tautan YouTube.");
      return;
    }
    if (videoCount > 8) {
      setLocalError("Maksimal 8 video per sekali susun.");
      return;
    }
    if (hasContent("all") && !window.confirm("Modul dan kuis di form akan diganti dengan hasil dari video. Lanjutkan?"))
      return;
    const fd = new FormData();
    fd.append("mode", "video");
    [...vidPicked, ...pastedVideos].forEach((v) => fd.append("videos", v));
    fd.append("questions_per_video", String(vidQuestions));
    if (vidQuery.trim()) fd.append("topic", vidQuery.trim());
    if (aiInstr.trim()) fd.append("instructions", aiInstr.trim());
    setAiBusy(true);
    try {
      const r = await onGenerate(fd);
      if (r.title && !title.trim()) setTitle(r.title);
      if (r.description && !description.trim()) setDescription(r.description);
      if (r.duration_minutes) setDuration(r.duration_minutes);
      const base = lessons.reduce((m, l) => Math.max(m, parseInt(l.id, 10) || 0), 0);
      setLessons(
        r.lessons.map((l: Row, i: number) => ({
          id: String(base + i + 1),
          title: l.title || "",
          body: l.body || "",
          url: l.url || "",
          material: null,
        })),
      );
      const stamp = Date.now().toString(36);
      setQuiz(
        (r.quiz || []).map((q: Row, i: number) => {
          const options = [...q.options];
          while (options.length < 4) options.push("");
          return { id: `ai${stamp}_${i + 1}`, question: q.question, options: options.slice(0, 4), answer: q.answer };
        }),
      );
      setAiNote(
        `${r.lessons.length} modul disusun dari video. Tonton ulang bagian penting dan periksa kunci jawaban sebelum menyimpan.` +
          (r.note ? " Catatan: " + r.note : ""),
      );
      setAiOpen(false);
      setTab("lessons");
    } catch (err: any) {
      setLocalError(err.message || "Gagal menyusun modul dari video.");
    } finally {
      setAiBusy(false);
    }
  };

  const runAi = async () => {
    if (!onGenerate) return;
    if (aiMode === "video") return runVideoAi();
    setLocalError("");
    setAiNote("");
    const usesModules = aiMode === "quiz" && lessons.some((l) => l.body.trim());
    if (!aiMats.length && !aiFile && !aiText.trim() && !usesModules) {
      setLocalError("Pilih materi, unggah berkas, atau tempel teks silabus sebagai sumber AI.");
      return;
    }
    if (hasContent(aiMode) && !window.confirm("Hasil AI akan menggantikan isi yang sudah ada di form. Lanjutkan?"))
      return;
    const fd = new FormData();
    fd.append("mode", aiMode);
    aiMats.forEach((id) => fd.append("materials", String(id)));
    if (aiFile) fd.append("file", aiFile);
    if (aiText.trim()) fd.append("text", aiText.trim());
    if (aiInstr.trim()) fd.append("instructions", aiInstr.trim());
    fd.append("lessons_count", String(aiLessons));
    fd.append("questions_count", String(aiQuestions));
    if (aiMode === "quiz")
      fd.append(
        "existing_lessons",
        JSON.stringify(lessons.map((l) => ({ title: l.title, body: l.body }))),
      );
    setAiBusy(true);
    try {
      const r = await onGenerate(fd);
      if (aiMode === "all") {
        if (r.title) setTitle(r.title);
        if (r.description) setDescription(r.description);
        if (r.category) setCategory(r.category);
        if (r.duration_minutes) setDuration(r.duration_minutes);
        if (Array.isArray(r.competencies) && r.competencies.length) setSelectedComps(r.competencies);
      }
      if (Array.isArray(r.lessons)) {
        // New ids start after the current maximum so old learner progress never
        // attaches to a different, newly generated module.
        const base = lessons.reduce((m, l) => Math.max(m, parseInt(l.id, 10) || 0), 0);
        setLessons(
          r.lessons.map((l: Row, i: number) => ({
            id: String(base + i + 1),
            title: l.title || "",
            body: l.body || "",
            url: l.url || "",
            material: typeof l.material === "number" ? l.material : null,
          })),
        );
      }
      if (Array.isArray(r.quiz)) {
        const stamp = Date.now().toString(36);
        setQuiz(
          r.quiz.map((q: Row, i: number) => {
            const options = [...q.options];
            while (options.length < 4) options.push("");
            return { id: `ai${stamp}_${i + 1}`, question: q.question, options: options.slice(0, 4), answer: q.answer };
          }),
        );
      }
      setAiNote(
        "Draf AI dimasukkan ke form. Periksa setiap modul dan kunci jawaban sebelum menyimpan." +
          (r.note ? " Catatan AI: " + r.note : ""),
      );
      setAiOpen(false);
      setTab(aiMode === "quiz" ? "quiz" : aiMode === "lessons" ? "lessons" : "info");
    } catch (err: any) {
      setLocalError(err.message || "Gagal membuat draf dengan AI.");
    } finally {
      setAiBusy(false);
    }
  };

  const toggleId = (arr: number[], id: number) =>
    arr.includes(id) ? arr.filter((x) => x !== id) : [...arr, id];

  const addLesson = () => {
    const nextId = String(
      lessons.reduce((m, l) => Math.max(m, parseInt(l.id, 10) || 0), 0) + 1,
    );
    setLessons((prev) => [...prev, { id: nextId, title: "", url: "", body: "", material: null }]);
  };

  const moveLesson = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= lessons.length) return;
    setLessons((prev) => {
      const next = [...prev];
      const [item] = next.splice(idx, 1);
      next.splice(target, 0, item);
      return next;
    });
  };

  const updateLesson = (idx: number, patch: Partial<LessonDraft>) => {
    setLessons((prev) => prev.map((l, i) => (i === idx ? { ...l, ...patch } : l)));
  };

  const removeLesson = (idx: number) => {
    if (lessons.length <= 1) return;
    setLessons((prev) => prev.filter((_, i) => i !== idx));
  };

  const addQuestion = () => {
    const nextId = `q${quiz.length + 1}_${Date.now().toString().slice(-3)}`;
    setQuiz((prev) => [
      ...prev,
      { id: nextId, question: "", options: ["", "", "", ""], answer: 0 },
    ]);
  };

  const updateQuestion = (idx: number, patch: Partial<QuizDraft>) => {
    setQuiz((prev) => prev.map((q, i) => (i === idx ? { ...q, ...patch } : q)));
  };

  const updateOption = (qIdx: number, optIdx: number, val: string) => {
    setQuiz((prev) =>
      prev.map((q, i) => {
        if (i !== qIdx) return q;
        const opts = [...q.options];
        opts[optIdx] = val;
        return { ...q, options: opts };
      }),
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError("");
    if (!title.trim()) {
      setTab("info");
      setLocalError("Judul pelatihan wajib diisi.");
      return;
    }
    // Keep each lesson's id: learner progress is stored by lesson id, so renumbering
    // after a reorder would mark the wrong modules as read.
    const cleanLessons = lessons.map((l) => ({
      id: l.id,
      title: l.title.trim(),
      body: l.body.trim(),
      ...(l.url.trim() ? { url: l.url.trim() } : {}),
      ...(l.material ? { material: l.material } : {}),
    }));
    const incomplete = cleanLessons.findIndex(
      (l) => !l.title || (!l.body && !l.url && !l.material),
    );
    if (incomplete >= 0) {
      setTab("lessons");
      setLocalError(
        `Modul ${incomplete + 1} wajib memiliki judul serta isi bacaan, tautan video/sumber, atau berkas materi.`,
      );
      return;
    }
    const cleanQuiz: Row[] = [];
    for (let i = 0; i < quiz.length; i++) {
      const q = quiz[i];
      if (!q.question.trim()) {
        setTab("quiz");
        setLocalError(`Pertanyaan kuis #${i + 1} wajib diisi atau hapus jika tidak dipakai.`);
        return;
      }
      const trimmedOpts = q.options.map((o) => o.trim());
      const nonEmptyIndices = trimmedOpts
        .map((val, idx) => ({ val, idx }))
        .filter((x) => x.val.length > 0);
      if (nonEmptyIndices.length < 2) {
        setTab("quiz");
        setLocalError(`Pertanyaan kuis #${i + 1} memerlukan minimal 2 pilihan jawaban.`);
        return;
      }
      const mappedAnswer = nonEmptyIndices.findIndex((x) => x.idx === q.answer);
      if (mappedAnswer < 0) {
        setTab("quiz");
        setLocalError(`Kunci jawaban pertanyaan #${i + 1} menunjuk pilihan yang kosong.`);
        return;
      }
      cleanQuiz.push({
        id: q.id,
        question: q.question.trim(),
        options: nonEmptyIndices.map((x) => x.val),
        answer: mappedAnswer,
      });
    }
    const payload: Row = {
      title: title.trim(),
      category: category.trim() || "Teknis",
      duration_minutes: Number(duration) || 30,
      pass_score: Math.min(100, Math.max(0, Math.round(Number(passScore) || 0))),
      status,
      description: description.trim(),
      materials: selectedMats,
      competencies: selectedComps,
      lessons: cleanLessons,
      quiz: cleanQuiz,
    };
    try {
      await onSave(payload, initial?.id);
    } catch (err: any) {
      setLocalError(err.message || "Gagal menyimpan pelatihan.");
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      {localError && (
        <div className="alert error" role="alert" style={{ marginBottom: 14 }}>
          {localError}
        </div>
      )}

      <div className="lesson-tabs" style={{ marginBottom: 18 }}>
        <button
          type="button"
          className={tab === "info" ? "selected" : ""}
          onClick={() => setTab("info")}
        >
          1. Info Kelas
        </button>
        <button
          type="button"
          className={tab === "lessons" ? "selected" : ""}
          onClick={() => setTab("lessons")}
        >
          <BookOpen size={14} style={{ marginRight: 5, verticalAlign: "-2px" }} />
          2. Silabus Modul ({lessons.length})
        </button>
        <button
          type="button"
          className={tab === "quiz" ? "selected" : ""}
          onClick={() => setTab("quiz")}
        >
          <ClipboardCheck size={14} style={{ marginRight: 5, verticalAlign: "-2px" }} />
          3. Kuis ({quiz.length})
        </button>
      </div>

      {onGenerate && (
        <div className="ai-builder">
          <div className="ai-builder-head">
            <div>
              <strong>
                <Sparkles size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />
                Buat dengan AI
              </strong>
              <span className="small muted">
                {aiEnabled || videoEnabled
                  ? " Susun info kelas, modul, dan kuis dari dokumen, silabus, atau video YouTube. Hasilnya draf yang bisa diedit."
                  : " AI belum aktif. Isi API key di Administrasi → Pengaturan AI."}
              </span>
            </div>
            <button
              type="button"
              className={"btn sm " + (aiOpen ? "ghost" : "secondary")}
              disabled={!aiEnabled && !videoEnabled}
              onClick={() => setAiOpen((v) => !v)}
            >
              {aiOpen ? <X size={15} /> : <Sparkles size={15} />}
              {aiOpen ? "Tutup" : "Buka"}
            </button>
          </div>
          {aiOpen && (
            <div className="form-grid" style={{ marginTop: 12 }}>
              <label className="field">
                Yang dibuat
                <select value={aiMode} onChange={(e) => setAiMode(e.target.value as any)}>
                  <option value="all" disabled={!aiEnabled}>Seluruh kelas (info, modul, kuis)</option>
                  <option value="lessons" disabled={!aiEnabled}>Modul saja</option>
                  <option value="quiz" disabled={!aiEnabled}>Kuis saja</option>
                  <option value="video" disabled={!videoEnabled}>
                    Dari video YouTube (1 video = 1 modul){videoEnabled ? "" : " — isi API key Gemini"}
                  </option>
                </select>
              </label>
              {aiMode === "video" ? (
                <>
                  <label className="field">
                    Soal per video
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={vidQuestions}
                      onChange={(e) => setVidQuestions(Number(e.target.value))}
                    />
                  </label>
                  {onVideoSearch && (
                    <div className="field full">
                      <span>Cari video</span>
                      <div className="assign-filters">
                        <input
                          value={vidQuery}
                          onChange={(e) => setVidQuery(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") {
                              e.preventDefault();
                              searchVideos();
                            }
                          }}
                          placeholder="Contoh: perawatan AHU, cara cek chiller"
                        />
                        <button
                          type="button"
                          className="btn secondary sm"
                          disabled={vidSearching || !vidQuery.trim()}
                          onClick={searchVideos}
                        >
                          {vidSearching ? "Mencari..." : "Cari"}
                        </button>
                      </div>
                      {vidResults.length > 0 && (
                        <div className="video-pick-list">
                          {vidResults.map((v) => {
                            const on = vidPicked.includes(v.url);
                            return (
                              <label key={v.id} className={"video-pick" + (on ? " on" : "")}>
                                <input
                                  type="checkbox"
                                  checked={on}
                                  onChange={() =>
                                    setVidPicked((p) => (on ? p.filter((u) => u !== v.url) : [...p, v.url]))
                                  }
                                />
                                {v.thumbnail && <img src={v.thumbnail} alt="" loading="lazy" />}
                                <span>
                                  <strong>{v.title}</strong>
                                  <span className="tiny muted">
                                    {v.channel}
                                    {v.duration ? " · " + v.duration : ""}
                                  </span>
                                </span>
                                <a href={v.url} target="_blank" rel="noreferrer" className="tiny">
                                  Tonton
                                </a>
                              </label>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                  <label className="field full">
                    Atau tempel tautan YouTube (satu per baris)
                    <textarea
                      rows={2}
                      value={vidPaste}
                      onChange={(e) => setVidPaste(e.target.value)}
                      placeholder="https://www.youtube.com/watch?v=..."
                    />
                  </label>
                  <label className="field full">
                    Instruksi tambahan (opsional)
                    <input
                      value={aiInstr}
                      onChange={(e) => setAiInstr(e.target.value)}
                      placeholder="Contoh: untuk teknisi baru, tekankan K3 dan LOTO"
                    />
                  </label>
                  <div className="field full">
                    <button type="button" className="btn" disabled={aiBusy || !videoCount} onClick={runVideoAi}>
                      <Video size={15} />
                      {aiBusy
                        ? "AI sedang menonton video... (bisa 1–3 menit)"
                        : `Susun ${videoCount || ""} modul dari video`}
                    </button>
                    <span className="tiny muted">
                      Hanya video publik, maksimal 8 video dan 60 menit per video. Isi modul diambil dari video, bukan SOP resmi.
                    </span>
                  </div>
                </>
              ) : (
              <>
              <div className="field">
                <span>Jumlah</span>
                <div className="assign-filters">
                  {aiMode !== "quiz" && (
                    <input
                      type="number"
                      min={1}
                      max={15}
                      value={aiLessons}
                      onChange={(e) => setAiLessons(Number(e.target.value))}
                      aria-label="Jumlah modul"
                      title="Jumlah modul"
                    />
                  )}
                  {aiMode !== "lessons" && (
                    <input
                      type="number"
                      min={1}
                      max={20}
                      value={aiQuestions}
                      onChange={(e) => setAiQuestions(Number(e.target.value))}
                      aria-label="Jumlah soal"
                      title="Jumlah soal"
                    />
                  )}
                </div>
                <span className="tiny muted">
                  {aiMode === "all" ? "Modul · Soal" : aiMode === "lessons" ? "Modul" : "Soal"}
                </span>
              </div>
              {sourceMaterials.length > 0 && (
                <div className="field full">
                  <span>Sumber dari materi yang sudah diunggah</span>
                  <div className="builder-chip-box">
                    {sourceMaterials.map((m) => {
                      const on = aiMats.includes(m.value);
                      return (
                        <button
                          type="button"
                          key={m.value}
                          className={"filter-tab " + (on ? "active" : "")}
                          onClick={() => setAiMats((p) => toggleId(p, m.value))}
                        >
                          {m.label}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
              <label className="field">
                Atau unggah dokumen / silabus
                <input
                  type="file"
                  accept=".pdf,.docx,.pptx,.txt,.md"
                  onChange={(e) => setAiFile(e.target.files?.[0] || null)}
                />
                <span className="tiny muted">Hanya dibaca untuk AI, tidak disimpan sebagai materi.</span>
              </label>
              <label className="field">
                Instruksi tambahan (opsional)
                <input
                  value={aiInstr}
                  onChange={(e) => setAiInstr(e.target.value)}
                  placeholder="Contoh: untuk teknisi baru, tekankan K3 dan LOTO"
                />
              </label>
              <label className="field full">
                Atau tempel teks silabus / poin materi
                <textarea
                  rows={3}
                  value={aiText}
                  onChange={(e) => setAiText(e.target.value)}
                  placeholder={
                    aiMode === "quiz"
                      ? "Kosongkan untuk membuat kuis dari modul yang sudah ada di form."
                      : "Tempel silabus, daftar topik, atau isi SOP di sini."
                  }
                />
              </label>
              <div className="field full">
                <button type="button" className="btn" disabled={aiBusy} onClick={runAi}>
                  <Sparkles size={15} />
                  {aiBusy ? "AI sedang menyusun... (bisa 1–2 menit)" : "Buat Draf dengan AI"}
                </button>
              </div>
              </>
              )}
            </div>
          )}
        </div>
      )}

      {aiNote && (
        <div className="alert" style={{ marginBottom: 14 }}>
          {aiNote}
        </div>
      )}

      {initial && participantCount > 0 && (
        <div className="alert" style={{ marginBottom: 14 }}>
          Kelas ini sudah diikuti {participantCount} peserta. Modul dan kuis tetap bisa diubah;
          kemajuan peserta pada modul yang ada tetap tersimpan. Kelas tidak dapat dikembalikan ke draf atau dihapus.
        </div>
      )}

      {tab === "info" && (
        <div className="form-grid">
          <label className="field full">
            Judul pelatihan
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Contoh: Pemeliharaan Preventif Chiller & AHU"
              required
            />
          </label>
          <label className="field">
            Kategori
            <input
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="Teknis, HSE, CMMS, Kepemimpinan..."
              required
            />
          </label>
          <label className="field">
            Estimasi durasi (menit)
            <input
              type="number"
              min={5}
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
            />
          </label>
          <label className="field">
            Status publikasi
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="published">Terbit (langsung tampil di katalog)</option>
              <option value="draft" disabled={participantCount > 0}>
                Draf (hanya admin/HR)
              </option>
            </select>
          </label>
          <label className="field">
            Nilai lulus kuis (0–100)
            <input
              type="number"
              min={0}
              max={100}
              value={passScore}
              onChange={(e) => setPassScore(Number(e.target.value))}
            />
          </label>
          <label className="field full">
            Deskripsi singkat pelatihan
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Jelaskan ruang lingkup, sasaran peserta, dan hasil belajar dari kelas ini."
            />
          </label>
          {competencies.length > 0 && (
            <div className="field full">
              <span>Kompetensi terkait</span>
              <div className="builder-chip-box">
                {competencies.map((c) => {
                  const on = selectedComps.includes(c.value);
                  return (
                    <button
                      type="button"
                      key={c.value}
                      className={"filter-tab " + (on ? "active" : "")}
                      onClick={() => setSelectedComps((p) => toggleId(p, c.value))}
                    >
                      {c.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
          {materials.length > 0 && (
            <div className="field full">
              <span>Lampiran berkas materi terbit</span>
              <div className="builder-chip-box">
                {materials.map((m) => {
                  const on = selectedMats.includes(m.value);
                  return (
                    <button
                      type="button"
                      key={m.value}
                      className={"filter-tab " + (on ? "active" : "")}
                      onClick={() => setSelectedMats((p) => toggleId(p, m.value))}
                    >
                      {m.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "lessons" && (
        <div className="builder-stack">
          <div className="split-title" style={{ justifyContent: "space-between" }}>
            <span className="small muted">
              Isi tiap modul dengan bacaan, video (YouTube, Vimeo, MP4), atau berkas materi terbit. PDF ditampilkan langsung di pemutar kelas.
            </span>
            <button type="button" className="btn secondary sm" onClick={addLesson}>
              <Plus size={15} />
              Tambah Modul
            </button>
          </div>
          {lessons.map((l, idx) => (
            <div className="builder-item" key={l.id + "_" + idx}>
              <div className="builder-item-head">
                <strong>Modul {idx + 1}</strong>
                <div className="actions">
                  {onLessonTool && aiEnabled && (
                    <select
                      className="ai-tool-select"
                      value=""
                      disabled={toolBusy !== null}
                      onChange={(e) => runLessonTool(idx, e.target.value)}
                      aria-label="Alat AI untuk modul"
                    >
                      <option value="">{toolBusy === idx ? "AI bekerja..." : "✨ Alat AI"}</option>
                      <option value="summary">Tambah ringkasan</option>
                      <option value="checklist">Tambah checklist lapangan</option>
                      <option value="simplify">Sederhanakan bahasa</option>
                      <option value="translate">Terjemahkan ke Indonesia</option>
                    </select>
                  )}
                  <button
                    type="button"
                    className="btn ghost sm"
                    disabled={idx === 0}
                    onClick={() => moveLesson(idx, -1)}
                    aria-label="Naikkan modul"
                  >
                    <ArrowUp size={14} />
                  </button>
                  <button
                    type="button"
                    className="btn ghost sm"
                    disabled={idx === lessons.length - 1}
                    onClick={() => moveLesson(idx, 1)}
                    aria-label="Turunkan modul"
                  >
                    <ArrowDown size={14} />
                  </button>
                  <button
                    type="button"
                    className="btn danger-outline sm"
                    disabled={lessons.length <= 1}
                    onClick={() => removeLesson(idx)}
                    aria-label="Hapus modul"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
              <div className="form-grid">
                <label className="field">
                  Judul modul
                  <input
                    value={l.title}
                    onChange={(e) => updateLesson(idx, { title: e.target.value })}
                    placeholder="Contoh: Pemeriksaan Tekanan Refrigeran"
                    required
                  />
                </label>
                <label className="field">
                  <span>
                    <Video size={13} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                    Tautan Video / Sumber (opsional)
                  </span>
                  <input
                    type="url"
                    value={l.url}
                    onChange={(e) => updateLesson(idx, { url: e.target.value })}
                    placeholder="https://youtube.com/watch?v=... atau tautan dokumen"
                  />
                </label>
                <label className="field full">
                  Berkas materi modul (opsional)
                  <select
                    value={l.material ?? ""}
                    onChange={(e) =>
                      updateLesson(idx, {
                        material: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                  >
                    <option value="">Tanpa berkas</option>
                    {materials.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                  {!materials.length && (
                    <span className="tiny muted">
                      Belum ada materi terbit. Unggah dan sahkan berkas di menu Materi dan Pemetaan.
                    </span>
                  )}
                </label>
                <label className="field full">
                  Isi materi bacaan
                  <textarea
                    rows={4}
                    value={l.body}
                    onChange={(e) => updateLesson(idx, { body: e.target.value })}
                    placeholder="Tulis langkah kerja, penjelasan konsep, atau poin penting SOP. Pisahkan paragraf dengan baris kosong. Boleh kosong bila modul berisi video atau berkas."
                  />
                </label>
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "quiz" && (
        <div className="builder-stack">
          <div className="split-title" style={{ justifyContent: "space-between" }}>
            <span className="small muted">
              Opsional. Jika diisi, peserta wajib mencapai nilai lulus ({passScore}) untuk menyelesaikan kelas.
            </span>
            <button type="button" className="btn secondary sm" onClick={addQuestion}>
              <Plus size={15} />
              Tambah Pertanyaan
            </button>
          </div>
          {!quiz.length && (
            <div className="empty" style={{ padding: "24px 12px" }}>
              Belum ada pertanyaan kuis. Klik <strong>Tambah Pertanyaan</strong> untuk menambahkan evaluasi.
            </div>
          )}
          {quiz.map((q, qIdx) => (
            <div className="builder-item" key={q.id}>
              <div className="builder-item-head">
                <strong>Pertanyaan #{qIdx + 1}</strong>
                <button
                  type="button"
                  className="btn danger-outline sm"
                  onClick={() => setQuiz((prev) => prev.filter((_, i) => i !== qIdx))}
                >
                  <Trash2 size={14} />
                  Hapus
                </button>
              </div>
              <div className="form-grid">
                <label className="field full">
                  Teks pertanyaan
                  <input
                    value={q.question}
                    onChange={(e) => updateQuestion(qIdx, { question: e.target.value })}
                    placeholder="Tulis pertanyaan evaluasi..."
                  />
                </label>
                {q.options.map((opt, optIdx) => (
                  <label className="field" key={optIdx}>
                    Pilihan {letters[optIdx]} {optIdx < 2 ? "(wajib)" : "(opsional)"}
                    <input
                      value={opt}
                      onChange={(e) => updateOption(qIdx, optIdx, e.target.value)}
                      placeholder={`Jawaban ${letters[optIdx]}`}
                    />
                  </label>
                ))}
                <label className="field full">
                  Kunci jawaban benar
                  <select
                    value={q.answer}
                    onChange={(e) => updateQuestion(qIdx, { answer: Number(e.target.value) })}
                  >
                    {q.options.map((opt, optIdx) => (
                      <option key={optIdx} value={optIdx}>
                        Pilihan {letters[optIdx]}
                        {opt.trim() ? ` — ${opt.trim().slice(0, 50)}` : ""}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            </div>
          ))}
        </div>
      )}

      {review && (
        <div className="ai-review">
          <div className="ai-builder-head">
            <strong>
              <Sparkles size={15} style={{ verticalAlign: "-3px", marginRight: 6 }} />
              Hasil pemeriksaan AI: {review.verdict || "-"}
            </strong>
            <button type="button" className="btn ghost sm" onClick={() => setReview(null)} aria-label="Tutup hasil pemeriksaan">
              <X size={14} />
            </button>
          </div>
          {review.summary && <p className="small">{review.summary}</p>}
          {!review.issues?.length && <p className="small muted">Tidak ada masalah berarti.</p>}
          {review.issues?.map((i: Row, n: number) => (
            <div className="ai-item" key={n}>
              <span className={"pill " + (i.severity === "tinggi" ? "red" : i.severity === "sedang" ? "amber" : "gray")}>{i.severity}</span>
              <div className="grow small">
                <strong>{i.where}</strong> · {i.issue}
                {i.fix && <div className="muted">Saran: {i.fix}</div>}
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="modal-footer">
        <div className="actions">
          <button type="button" className="btn secondary" onClick={onCancel}>
            Batal
          </button>
          {initial?.id && onDelete && participantCount === 0 && (
            <button
              type="button"
              className="btn danger-outline"
              disabled={busy}
              onClick={async () => {
                if (!window.confirm(`Hapus pelatihan "${initial.title}"? Tindakan ini tidak dapat dibatalkan.`)) return;
                setLocalError("");
                try {
                  await onDelete(initial.id);
                } catch (err: any) {
                  setLocalError(err.message || "Gagal menghapus pelatihan.");
                }
              }}
            >
              <Trash2 size={15} />
              Hapus
            </button>
          )}
        </div>
        <div className="actions">
          {tab === "info" && (
            <button type="button" className="btn secondary" onClick={() => setTab("lessons")}>
              Lanjut ke Silabus →
            </button>
          )}
          {tab === "lessons" && (
            <button type="button" className="btn secondary" onClick={() => setTab("quiz")}>
              Lanjut ke Kuis →
            </button>
          )}
          {onReview && aiEnabled && (
            <button type="button" className="btn secondary" disabled={reviewBusy} onClick={runReview}>
              <Sparkles size={15} />
              {reviewBusy ? "Memeriksa..." : "Periksa dengan AI"}
            </button>
          )}
          <button type="submit" className="btn" disabled={busy}>
            {busy ? "Menyimpan..." : initial?.id ? "Simpan Perubahan" : "Simpan Pelatihan"}
          </button>
        </div>
      </div>
    </form>
  );
}
