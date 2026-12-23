"use client";
import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Award,
  BookOpen,
  Check,
  CheckCircle2,
  Circle,
  ClipboardCheck,
  Clock,
  Download,
  ExternalLink,
  FileText,
  GraduationCap,
  HelpCircle,
  Layers,
  Link2,
  Menu,
  NotebookPen,
  Play,
  PlayCircle,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Video,
  X,
} from "lucide-react";

type Row = Record<string, any>;

function parseVideoEmbed(url?: string): { kind: "youtube" | "vimeo" | "video" | "link"; src: string } | null {
  if (!url || !url.trim()) return null;
  const raw = url.trim();
  const ytMatch =
    raw.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([A-Za-z0-9_-]{6,})/) ||
    raw.match(/youtube\.com\/shorts\/([A-Za-z0-9_-]{6,})/);
  if (ytMatch) {
    return { kind: "youtube", src: `https://www.youtube.com/embed/${ytMatch[1]}?rel=0` };
  }
  const vimeoMatch = raw.match(/vimeo\.com\/(?:video\/)?(\d+)/);
  if (vimeoMatch) {
    return { kind: "vimeo", src: `https://player.vimeo.com/video/${vimeoMatch[1]}` };
  }
  if (/\.(mp4|webm|ogg)(\?.*)?$/i.test(raw)) {
    return { kind: "video", src: raw };
  }
  return { kind: "link", src: raw };
}

function estimateReadMinutes(body?: string, hasVideo?: boolean): number {
  const words = (body || "").trim().split(/\s+/).filter(Boolean).length;
  const readMin = Math.max(2, Math.ceil(words / 180));
  return hasVideo ? Math.max(5, readMin + 3) : readMin;
}

export interface CoursePlayerProps {
  course: Row;
  enrollment?: Row | null;
  user: Row;
  materials: Row[];
  competencies: Row[];
  busy: boolean;
  onClose: () => void;
  onEnroll: (courseId: number) => Promise<Row | null>;
  onCompleteLesson: (enrollmentId: number, lessonId: string) => Promise<Row | null>;
  onSubmitQuiz: (enrollmentId: number, answers: Record<string, number>) => Promise<Row | null>;
  onGoAssessments: () => void;
  aiEnabled?: boolean;
  onAsk?: (lessonId: string, question: string, history: Row[]) => Promise<string>;
}

export default function CoursePlayer({
  course,
  enrollment,
  user,
  materials,
  competencies,
  busy,
  onClose,
  onEnroll,
  onCompleteLesson,
  onSubmitQuiz,
  onGoAssessments,
  aiEnabled = false,
  onAsk,
}: CoursePlayerProps) {
  const lessons: Row[] = Array.isArray(course.lessons) ? course.lessons : [];
  const quizQuestions: Row[] = Array.isArray(course.quiz_questions) ? course.quiz_questions : [];
  const passScore: number = typeof course.pass_score === "number" ? course.pass_score : 70;

  const initialStage = useMemo(() => {
    if (!enrollment) return { mode: "lesson" as const, idx: 0 };
    const doneSet = new Set((enrollment.completed_lessons || []).map(String));
    const firstUnread = lessons.findIndex((l) => !doneSet.has(String(l.id)));
    if (firstUnread >= 0) return { mode: "lesson" as const, idx: firstUnread };
    if (quizQuestions.length > 0 && (enrollment.quiz_score == null || enrollment.quiz_score < passScore)) {
      return { mode: "quiz" as const, idx: Math.max(0, lessons.length - 1) };
    }
    if (enrollment.completed_at) return { mode: "complete" as const, idx: Math.max(0, lessons.length - 1) };
    return { mode: "lesson" as const, idx: 0 };
  }, [course.id]);

  const [stageMode, setStageMode] = useState<"lesson" | "quiz" | "complete">(initialStage.mode);
  const [lessonIdx, setLessonIdx] = useState<number>(initialStage.idx);
  const [subTab, setSubTab] = useState<"overview" | "files" | "notes" | "ask">("overview");
  const [chat, setChat] = useState<Record<string, Row[]>>({});
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [quizResult, setQuizResult] = useState<Row | null>(null);
  const [localError, setLocalError] = useState("");
  const [noteText, setNoteText] = useState("");
  const [noteSavedAt, setNoteSavedAt] = useState("");

  const activeLesson = lessons[lessonIdx] || null;
  const lessonChat: Row[] = activeLesson ? chat[String(activeLesson.id)] || [] : [];
  const ask = async () => {
    const q = question.trim();
    if (!q || !activeLesson || !onAsk) return;
    const key = String(activeLesson.id);
    const history = chat[key] || [];
    setChat((c) => ({ ...c, [key]: [...history, { role: "user", content: q }] }));
    setQuestion("");
    setAsking(true);
    try {
      const answer = await onAsk(key, q, history);
      setChat((c) => ({ ...c, [key]: [...(c[key] || []), { role: "assistant", content: answer }] }));
    } catch (e: any) {
      setChat((c) => ({ ...c, [key]: [...(c[key] || []), { role: "error", content: e.message || "Gagal menghubungi AI." }] }));
    } finally {
      setAsking(false);
    }
  };
  const completedSet = useMemo(
    () => new Set((enrollment?.completed_lessons || []).map(String)),
    [enrollment?.completed_lessons],
  );
  const completedCount = lessons.filter((l) => completedSet.has(String(l.id))).length;
  const progressPct = enrollment?.progress ?? (lessons.length ? Math.round((completedCount / lessons.length) * 100) : 0);
  const isLessonDone = !!(activeLesson && completedSet.has(String(activeLesson.id)));
  const courseMaterials = useMemo(
    () => (course.materials || []).map((id: number) => materials.find((m) => m.id === id)).filter(Boolean) as Row[],
    [course.materials, materials],
  );
  const courseCompetencies = useMemo(
    () =>
      (course.competencies || [])
        .map((id: number) => competencies.find((c) => c.id === id))
        .filter(Boolean) as Row[],
    [course.competencies, competencies],
  );

  // Load personal study notes from localStorage per course + lesson
  const noteKey = `tera_note_${user?.id}_${course.id}_${activeLesson?.id || "general"}`;
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(noteKey) || "";
      setNoteText(saved);
      setNoteSavedAt("");
    } catch {
      setNoteText("");
    }
  }, [noteKey]);

  // Escape key closes player
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  const handleSaveNote = (val: string) => {
    setNoteText(val);
    try {
      window.localStorage.setItem(noteKey, val);
      setNoteSavedAt(new Date().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" }));
    } catch {
      // ignore storage errors
    }
  };

  const goNextFromLesson = () => {
    if (lessonIdx < lessons.length - 1) {
      setLessonIdx(lessonIdx + 1);
      setStageMode("lesson");
    } else if (quizQuestions.length > 0) {
      setStageMode("quiz");
    } else if (enrollment?.completed_at) {
      setStageMode("complete");
    }
  };

  const handleMarkAndNext = async () => {
    if (!enrollment || !activeLesson) return;
    setLocalError("");
    try {
      let updated = enrollment;
      if (!isLessonDone) {
        const res = await onCompleteLesson(enrollment.id, String(activeLesson.id));
        if (res) updated = res;
      }
      if (lessonIdx < lessons.length - 1) {
        setLessonIdx(lessonIdx + 1);
        setStageMode("lesson");
      } else if (quizQuestions.length > 0) {
        setStageMode("quiz");
      } else if (updated?.completed_at) {
        setStageMode("complete");
      }
    } catch (e: any) {
      setLocalError(e.message || "Gagal menyimpan kemajuan modul.");
    }
  };

  const handleMarkOnly = async () => {
    if (!enrollment || !activeLesson || isLessonDone) return;
    setLocalError("");
    try {
      await onCompleteLesson(enrollment.id, String(activeLesson.id));
    } catch (e: any) {
      setLocalError(e.message || "Gagal menandai modul.");
    }
  };

  const handleSubmitQuiz = async () => {
    if (!enrollment) return;
    setLocalError("");
    try {
      const res = await onSubmitQuiz(enrollment.id, answers);
      if (res) setQuizResult(res);
    } catch (e: any) {
      setLocalError(e.message || "Gagal mengirim jawaban kuis.");
    }
  };

  const handleStartEnroll = async () => {
    setLocalError("");
    try {
      await onEnroll(course.id);
    } catch (e: any) {
      setLocalError(e.message || "Gagal mendaftar ke pelatihan.");
    }
  };

  const videoInfo = activeLesson ? parseVideoEmbed(activeLesson.url) : null;
  const quizPassed = enrollment?.quiz_score != null && enrollment.quiz_score >= passScore;
  const lessonMaterial: Row | null =
    activeLesson && typeof activeLesson.material === "number"
      ? materials.find((m) => m.id === activeLesson.material) || null
      : null;
  const lessonMaterialIsPdf = !!lessonMaterial?.file_name?.toLowerCase().endsWith(".pdf");
  const allLessonsDone = lessons.length > 0 && completedCount === lessons.length;
  const answeredCount = Object.keys(answers).length;
  const letters = ["A", "B", "C", "D", "E", "F"];

  return (
    <div className="lms-overlay" role="dialog" aria-modal="true" aria-label={"Kelas " + course.title}>
      {/* Sticky Topbar */}
      <header className="lms-topbar">
        <div className="lms-topbar-left">
          <button type="button" className="lms-back-btn" onClick={onClose} disabled={busy}>
            <ArrowLeft size={18} />
            <span>Kembali</span>
          </button>
          <div className="lms-topbar-divider" />
          <div className="lms-topbar-title">
            <div className="lms-topbar-kicker">
              <span>{course.category || "Pelatihan"}</span>
              {course.competency_codes?.length > 0 && (
                <span>· {course.competency_codes.join(", ")}</span>
              )}
            </div>
            <strong>{course.title}</strong>
          </div>
        </div>
        <div className="lms-topbar-right">
          {enrollment ? (
            <div className="lms-top-progress">
              <div className="lms-top-progress-meta">
                <span>
                  {completedCount}/{lessons.length} modul
                </span>
                <strong>{progressPct}%</strong>
              </div>
              <div className="lms-progress-track">
                <span style={{ width: `${progressPct}%` }} />
              </div>
            </div>
          ) : (
            <span className="pill amber">Mode Pratinjau</span>
          )}
          <button
            type="button"
            className="btn ghost sm"
            title={sidebarOpen ? "Sembunyikan silabus (Mode Fokus)" : "Tampilkan silabus"}
            onClick={() => setSidebarOpen((v) => !v)}
          >
            <Menu size={18} />
            <span className="lms-hide-sm">{sidebarOpen ? "Mode Fokus" : "Silabus"}</span>
          </button>
        </div>
      </header>

      <div className={"lms-shell " + (sidebarOpen ? "with-sidebar" : "focus-mode")}>
        {/* Left Syllabus Sidebar */}
        {sidebarOpen && (
          <aside className="lms-sidebar" aria-label="Silabus pelatihan">
            <div className="lms-sidebar-head">
              <div>
                <div className="lms-sidebar-label">SILABUS PELATIHAN</div>
                <div className="lms-sidebar-stats">
                  <span>
                    <Clock size={13} /> {course.duration_minutes} menit
                  </span>
                  <span>
                    <Layers size={13} /> {lessons.length} modul
                  </span>
                  {quizQuestions.length > 0 && (
                    <span>
                      <HelpCircle size={13} /> {quizQuestions.length} soal
                    </span>
                  )}
                </div>
              </div>
              <button
                type="button"
                className="btn ghost sm lms-mobile-close"
                onClick={() => setSidebarOpen(false)}
                aria-label="Tutup silabus"
              >
                <X size={17} />
              </button>
            </div>

            <div className="lms-syllabus-list">
              <div className="lms-syllabus-section">Materi Pembelajaran</div>
              {lessons.map((l, idx) => {
                const done = completedSet.has(String(l.id));
                const active = stageMode === "lesson" && lessonIdx === idx;
                const media = parseVideoEmbed(l.url);
                const isVideo = media && media.kind !== "link";
                const mins = estimateReadMinutes(l.body, !!isVideo);
                return (
                  <button
                    type="button"
                    key={l.id}
                    className={"lms-syllabus-item " + (active ? "active " : "") + (done ? "done" : "")}
                    onClick={() => {
                      setLessonIdx(idx);
                      setStageMode("lesson");
                    }}
                  >
                    <span className="lms-syllabus-status">
                      {done ? (
                        <CheckCircle2 size={18} color="var(--color-success)" />
                      ) : active ? (
                        <PlayCircle size={18} color="var(--color-primary)" />
                      ) : (
                        <Circle size={18} color="#94a3b8" />
                      )}
                    </span>
                    <span className="lms-syllabus-body">
                      <strong>
                        {idx + 1}. {l.title}
                      </strong>
                      <small>
                        {isVideo ? (
                          <>
                            <Video size={12} /> Video &amp; Bacaan
                          </>
                        ) : media?.kind === "link" ? (
                          <>
                            <Link2 size={12} /> Bacaan &amp; Sumber
                          </>
                        ) : (
                          <>
                            <BookOpen size={12} /> Bacaan
                          </>
                        )}
                        {" · "}
                        {mins} mnt
                      </small>
                    </span>
                  </button>
                );
              })}

              {quizQuestions.length > 0 && (
                <>
                  <div className="lms-syllabus-section">Evaluasi Pengetahuan</div>
                  <button
                    type="button"
                    className={
                      "lms-syllabus-item " +
                      (stageMode === "quiz" ? "active " : "") +
                      (quizPassed ? "done" : "")
                    }
                    onClick={() => setStageMode("quiz")}
                  >
                    <span className="lms-syllabus-status">
                      {quizPassed ? (
                        <CheckCircle2 size={18} color="var(--color-success)" />
                      ) : (
                        <ClipboardCheck
                          size={18}
                          color={stageMode === "quiz" ? "var(--color-primary)" : "#94a3b8"}
                        />
                      )}
                    </span>
                    <span className="lms-syllabus-body">
                      <strong>Kuis Pengetahuan</strong>
                      <small>
                        {quizQuestions.length} soal · Min. {passScore}
                        {enrollment?.quiz_score != null && ` · Skor ${enrollment.quiz_score}`}
                      </small>
                    </span>
                  </button>
                </>
              )}

              {enrollment?.completed_at && (
                <>
                  <div className="lms-syllabus-section">Penyelesaian</div>
                  <button
                    type="button"
                    className={"lms-syllabus-item done " + (stageMode === "complete" ? "active" : "")}
                    onClick={() => setStageMode("complete")}
                  >
                    <span className="lms-syllabus-status">
                      <Award size={18} color="var(--color-success)" />
                    </span>
                    <span className="lms-syllabus-body">
                      <strong>Ringkasan &amp; Bukti Selesai</strong>
                      <small>Kelas selesai dipelajari</small>
                    </span>
                  </button>
                </>
              )}
            </div>

            {course.id && lessons.length > 0 && (
              <div className="lms-sidebar-files">
                <a
                  className="btn secondary sm"
                  style={{ width: "100%", justifyContent: "center" }}
                  href={`/api/courses/${course.id}/pdf/?download=1`}
                >
                  <Download size={14} />
                  Unduh Semua Modul (PDF)
                </a>
              </div>
            )}

            {courseMaterials.length > 0 && (
              <div className="lms-sidebar-files">
                <div className="lms-syllabus-section" style={{ paddingTop: 0 }}>
                  Berkas Pelatihan ({courseMaterials.length})
                </div>
                {courseMaterials.map((m) =>
                  m.file_name ? (
                    <a
                      key={m.id}
                      className="lms-file-chip"
                      href={"/api/materials/" + m.id + "/download/"}
                    >
                      <Download size={14} />
                      <span>{m.title}</span>
                    </a>
                  ) : m.source_url ? (
                    <a
                      key={m.id}
                      className="lms-file-chip"
                      href={m.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      <ExternalLink size={14} />
                      <span>{m.title}</span>
                    </a>
                  ) : null,
                )}
              </div>
            )}
          </aside>
        )}

        {/* Right Main Learning Stage */}
        <main className="lms-stage">
          <div className="lms-stage-scroll">
            {localError && (
              <div className="alert error alert-dismissible" role="alert">
                <span>{localError}</span>
                <button type="button" className="btn ghost sm" onClick={() => setLocalError("")}>
                  <X size={15} />
                </button>
              </div>
            )}

            {/* Preview / Enroll CTA Banner if user is not enrolled yet */}
            {!enrollment && (
              <div className="lms-enroll-banner">
                <div>
                  <span className="lms-banner-kicker">PRATINJAU KELAS</span>
                  <h2>{course.title}</h2>
                  <p>{course.description || "Pelajari modul terstruktur dan kerjakan kuis pengetahuan."}</p>
                </div>
                {course.status === "published" && (
                  <button
                    type="button"
                    className="btn lms-enroll-cta"
                    disabled={busy}
                    onClick={handleStartEnroll}
                  >
                    <Play size={17} />
                    {busy ? "Mendaftarkan..." : "Ikuti Pelatihan & Mulai Belajar"}
                  </button>
                )}
              </div>
            )}

            {/* STAGE MODE: LESSON */}
            {stageMode === "lesson" && activeLesson && (
              <div className="lms-lesson-container">
                {/* Video Theater if URL is video */}
                {videoInfo && videoInfo.kind !== "link" && (
                  <div className="lms-video-theater">
                    {videoInfo.kind === "video" ? (
                      <video controls className="lms-video-el" src={videoInfo.src}>
                        Browser Anda tidak mendukung pemutar video HTML5.
                      </video>
                    ) : (
                      <iframe
                        className="lms-video-iframe"
                        src={videoInfo.src}
                        title={activeLesson.title}
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                        allowFullScreen
                      />
                    )}
                  </div>
                )}

                {/* Lesson Editorial Header */}
                <div className="lms-lesson-header">
                  <div className="lms-lesson-meta">
                    <span className="lms-module-pill">
                      Modul {lessonIdx + 1} dari {lessons.length}
                    </span>
                    <span className="muted small">
                      <Clock size={14} style={{ verticalAlign: "-2px", marginRight: 4 }} />
                      Estimasi {estimateReadMinutes(activeLesson.body, !!(videoInfo && videoInfo.kind !== "link"))}{" "}
                      menit
                    </span>
                    {isLessonDone && <span className="pill">Sudah dibaca</span>}
                    {course.id && (
                      <a
                        className="btn ghost sm lms-pdf-link"
                        href={`/api/courses/${course.id}/pdf/?lesson=${encodeURIComponent(String(activeLesson.id))}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <FileText size={14} />
                        PDF Modul
                      </a>
                    )}
                  </div>
                  <h1>{activeLesson.title}</h1>
                </div>

                {/* External link resource box if URL is a non-video link */}
                {videoInfo && videoInfo.kind === "link" && (
                  <div className="lms-resource-box">
                    <div className="lms-resource-icon">
                      <ExternalLink size={20} />
                    </div>
                    <div className="grow">
                      <strong>Sumber Belajar Eksternal</strong>
                      <div className="small muted">{videoInfo.src}</div>
                    </div>
                    <a
                      className="btn secondary sm"
                      href={videoInfo.src}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Buka Tautan
                      <ExternalLink size={14} />
                    </a>
                  </div>
                )}

                {/* Lesson file: PDFs are embedded, other files offered for download */}
                {lessonMaterial && lessonMaterialIsPdf && (
                  <div className="lms-pdf-frame">
                    <iframe
                      src={"/api/materials/" + lessonMaterial.id + "/download/?inline=1"}
                      title={lessonMaterial.title}
                    />
                  </div>
                )}
                {lessonMaterial && (lessonMaterial.file_name || lessonMaterial.source_url) && (
                  <div className="lms-resource-box">
                    <div className="lms-resource-icon">
                      <FileText size={20} />
                    </div>
                    <div className="grow">
                      <strong>{lessonMaterial.title}</strong>
                      <div className="small muted">
                        {lessonMaterial.file_name || lessonMaterial.source_url}
                      </div>
                    </div>
                    {lessonMaterial.file_name ? (
                      <a
                        className="btn secondary sm"
                        href={"/api/materials/" + lessonMaterial.id + "/download/"}
                      >
                        <Download size={14} />
                        Unduh
                      </a>
                    ) : (
                      <a
                        className="btn secondary sm"
                        href={lessonMaterial.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Buka Tautan
                        <ExternalLink size={14} />
                      </a>
                    )}
                  </div>
                )}

                {/* Rich Reading Content */}
                <article className="lms-article">
                  {(activeLesson.body || "")
                    .split(/\n{2,}/)
                    .filter((p: string) => p.trim())
                    .map((para: string, i: number) => (
                      <p key={i}>{para}</p>
                    ))}
                </article>

                {/* Coursera-style Sub-Tabs below Lesson Content */}
                <div className="lms-subtabs">
                  <div className="lms-subtab-bar" role="tablist">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={subTab === "overview"}
                      className={subTab === "overview" ? "active" : ""}
                      onClick={() => setSubTab("overview")}
                    >
                      <GraduationCap size={16} />
                      Ringkasan &amp; Kompetensi
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={subTab === "files"}
                      className={subTab === "files" ? "active" : ""}
                      onClick={() => setSubTab("files")}
                    >
                      <FileText size={16} />
                      Lampiran ({courseMaterials.length})
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={subTab === "notes"}
                      className={subTab === "notes" ? "active" : ""}
                      onClick={() => setSubTab("notes")}
                    >
                      <NotebookPen size={16} />
                      Catatan Saya {noteText.trim() ? "•" : ""}
                    </button>
                    {aiEnabled && onAsk && enrollment && (
                      <button
                        type="button"
                        role="tab"
                        aria-selected={subTab === "ask"}
                        className={subTab === "ask" ? "active" : ""}
                        onClick={() => setSubTab("ask")}
                      >
                        <Sparkles size={16} />
                        Tanya AI
                      </button>
                    )}
                  </div>

                  <div className="lms-subtab-panel">
                    {subTab === "overview" && (
                      <div className="lms-overview-grid">
                        <div>
                          <h3>Tentang Pelatihan Ini</h3>
                          <p className="muted">
                            {course.description || "Tidak ada deskripsi tambahan."}
                          </p>
                          <div className="lms-notice">
                            <ShieldCheck size={17} />
                            <span>
                              Penyelesaian modul &amp; kuis dicatat sebagai bukti pengetahuan.
                              Kewenangan kerja dan pengesahan level kompetensi ditetapkan terpisah
                              melalui Asesmen Praktik.
                            </span>
                          </div>
                        </div>
                        <div>
                          <h3>Kompetensi Sasaran</h3>
                          {courseCompetencies.length > 0 ? (
                            <div className="lms-comp-list">
                              {courseCompetencies.map((comp) => (
                                <div className="lms-comp-item" key={comp.id}>
                                  <span className="code">{comp.code}</span>
                                  <span>{comp.name}</span>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <p className="small muted">Belum ada kompetensi tertaut.</p>
                          )}
                        </div>
                      </div>
                    )}

                    {subTab === "files" && (
                      <div>
                        {courseMaterials.length > 0 ? (
                          <div className="lms-files-grid">
                            {courseMaterials.map((m) => (
                              <div className="lms-file-card" key={m.id}>
                                <FileText size={22} color="var(--color-primary)" />
                                <div className="grow">
                                  <strong>{m.title}</strong>
                                  <div className="tiny muted">
                                    {m.file_name || m.source_url || "Materi referensi"}
                                  </div>
                                </div>
                                {m.file_name ? (
                                  <a
                                    className="btn secondary sm"
                                    href={"/api/materials/" + m.id + "/download/"}
                                  >
                                    <Download size={14} />
                                    Unduh
                                  </a>
                                ) : m.source_url ? (
                                  <a
                                    className="btn secondary sm"
                                    href={m.source_url}
                                    target="_blank"
                                    rel="noreferrer"
                                  >
                                    <ExternalLink size={14} />
                                    Buka
                                  </a>
                                ) : null}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <p className="small muted" style={{ margin: 0 }}>
                            Pelatihan ini tidak memiliki berkas lampiran tambahan.
                          </p>
                        )}
                      </div>
                    )}

                    {subTab === "ask" && (
                      <div className="ai-chat">
                        <p className="small muted" style={{ marginTop: 0 }}>
                          Tanyakan isi modul <strong>{activeLesson.title}</strong>. AI hanya menjawab dari materi modul ini;
                          untuk pekerjaan nyata tetap ikuti SOP lokasi dan arahan atasan.
                        </p>
                        <div className="ai-chat-log" aria-live="polite">
                          {lessonChat.map((m, i) => (
                            <div key={i} className={"ai-msg " + m.role}>
                              {String(m.content)
                                .split(/\n{2,}/)
                                .map((para, j) => (
                                  <p key={j}>{para}</p>
                                ))}
                            </div>
                          ))}
                          {asking && <div className="ai-msg assistant muted">AI sedang menyusun jawaban...</div>}
                        </div>
                        <form
                          className="ai-chat-form"
                          onSubmit={(e) => {
                            e.preventDefault();
                            ask();
                          }}
                        >
                          <input
                            value={question}
                            onChange={(e) => setQuestion(e.target.value)}
                            placeholder="Contoh: kenapa LOTO wajib sebelum membuka panel?"
                            maxLength={1000}
                          />
                          <button className="btn sm" disabled={asking || !question.trim()}>
                            Kirim
                          </button>
                        </form>
                      </div>
                    )}

                    {subTab === "notes" && (
                      <div>
                        <div className="split-title" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                          <span className="small muted">
                            Catatan pribadi untuk modul <strong>{activeLesson.title}</strong> (tersimpan otomatis di browser Anda)
                          </span>
                          {noteSavedAt && (
                            <span className="tiny muted">Tersimpan pukul {noteSavedAt}</span>
                          )}
                        </div>
                        <textarea
                          className="lms-notes-area"
                          rows={5}
                          value={noteText}
                          onChange={(e) => handleSaveNote(e.target.value)}
                          placeholder="Tulis poin penting SOP, parameter pengecekan, atau pertanyaan untuk asesor di sini..."
                        />
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* STAGE MODE: DEDICATED QUIZ */}
            {stageMode === "quiz" && (
              <div className="lms-quiz-container">
                <div className="lms-quiz-hero">
                  <div>
                    <span className="lms-module-pill">EVALUASI PENGETAHUAN</span>
                    <h1>Kuis: {course.title}</h1>
                    <p className="muted">
                      Jawab seluruh {quizQuestions.length} pertanyaan di bawah ini. Nilai minimal
                      kelulusan adalah <strong>{passScore}</strong>. Anda dapat mengulang kuis bila belum
                      mencapai batas lulus.
                    </p>
                  </div>
                  <div className="lms-quiz-scorebox">
                    <span>Nilai Terbaik</span>
                    <strong>
                      {enrollment?.quiz_score != null ? enrollment.quiz_score : "—"}
                    </strong>
                    <small>
                      {quizPassed
                        ? "Lulus"
                        : enrollment?.quiz_score != null
                          ? "Perlu mengulang"
                          : "Belum dikerjakan"}
                    </small>
                  </div>
                </div>

                {!allLessonsDone && enrollment && (
                  <div className="alert" style={{ marginBottom: 20 }}>
                    Anda baru menyelesaikan <strong>{completedCount} dari {lessons.length}</strong>{" "}
                    modul bacaan. Anda tetap bisa mengerjakan kuis sekarang, namun kelas baru
                    ditandai selesai setelah seluruh modul dibaca dan nilai kuis minimal {passScore}.
                  </div>
                )}

                {quizResult && (
                  <div
                    className={"lms-quiz-result " + (quizResult.passed ? "passed" : "failed")}
                    role="status"
                  >
                    <div className="lms-result-score">
                      <strong>{quizResult.score}</strong>
                      <span>/ 100</span>
                    </div>
                    <div className="grow">
                      <h3>
                        {quizResult.passed
                          ? "Selamat! Anda lulus kuis pengetahuan"
                          : `Belum mencapai nilai minimal (${passScore})`}
                      </h3>
                      <p>{quizResult.note}</p>
                    </div>
                    <div className="actions">
                      {!quizResult.passed && (
                        <button
                          type="button"
                          className="btn secondary sm"
                          onClick={() => {
                            setAnswers({});
                            setQuizResult(null);
                          }}
                        >
                          <RotateCcw size={15} />
                          Ulangi Kuis
                        </button>
                      )}
                      {(quizResult.enrollment?.completed_at || enrollment?.completed_at) && (
                        <button
                          type="button"
                          className="btn sm"
                          onClick={() => setStageMode("complete")}
                        >
                          <Award size={15} />
                          Lihat Ringkasan Selesai
                        </button>
                      )}
                    </div>
                  </div>
                )}

                <div className="lms-quiz-list">
                  {quizQuestions.map((q, qIdx) => (
                    <div className="lms-quiz-card" key={q.id}>
                      <div className="lms-quiz-qhead">
                        <span className="lms-q-num">Soal {qIdx + 1}</span>
                        {answers[q.id] !== undefined && (
                          <span className="tiny muted">Terjawab</span>
                        )}
                      </div>
                      <h3 className="lms-quiz-question">{q.question}</h3>
                      <div className="lms-quiz-options">
                        {q.options.map((opt: string, optIdx: number) => {
                          const selected = answers[q.id] === optIdx;
                          return (
                            <label
                              key={optIdx}
                              className={"lms-quiz-opt " + (selected ? "selected" : "")}
                            >
                              <input
                                type="radio"
                                name={`quiz_${q.id}`}
                                checked={selected}
                                disabled={!enrollment}
                                onChange={() =>
                                  setAnswers((prev) => ({ ...prev, [q.id]: optIdx }))
                                }
                              />
                              <span className="lms-opt-letter">
                                {letters[optIdx] || optIdx + 1}
                              </span>
                              <span className="lms-opt-text">{opt}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="lms-quiz-submitbar">
                  <span className="small muted">
                    Terjawab: <strong>{answeredCount}</strong> dari{" "}
                    <strong>{quizQuestions.length}</strong> pertanyaan
                  </span>
                  <div className="actions">
                    {answeredCount > 0 && (
                      <button
                        type="button"
                        className="btn ghost sm"
                        onClick={() => {
                          setAnswers({});
                          setQuizResult(null);
                        }}
                      >
                        Reset Pilihan
                      </button>
                    )}
                    <button
                      type="button"
                      className="btn"
                      disabled={busy || !enrollment || answeredCount !== quizQuestions.length}
                      onClick={handleSubmitQuiz}
                    >
                      <Check size={17} />
                      {busy ? "Menilai jawaban..." : "Kirim Jawaban Kuis"}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* STAGE MODE: COMPLETION / CERTIFICATE SUMMARY */}
            {stageMode === "complete" && (
              <div className="lms-cert-wrap">
                <div className="lms-cert">
                  <div className="lms-cert-badge">
                    <Sparkles size={26} />
                  </div>
                  <span className="lms-cert-kicker">BUKTI PENYELESAIAN PEMBELAJARAN</span>
                  <h1>{course.title}</h1>
                  <p className="muted">Diberikan kepada peserta yang telah menuntaskan seluruh modul dan kuis:</p>
                  <div className="lms-cert-name">{user?.name}</div>
                  <div className="small muted">
                    {user?.nik} · {user?.position} · {user?.site}
                  </div>
                  <div className="lms-cert-metrics">
                    <div>
                      <span>Modul Selesai</span>
                      <strong>
                        {completedCount}/{lessons.length}
                      </strong>
                    </div>
                    <div>
                      <span>Skor Kuis</span>
                      <strong>{enrollment?.quiz_score ?? "—"}</strong>
                    </div>
                    <div>
                      <span>Tanggal Selesai</span>
                      <strong>
                        {enrollment?.completed_at
                          ? new Date(enrollment.completed_at).toLocaleDateString("id-ID", {
                              day: "numeric",
                              month: "short",
                              year: "numeric",
                            })
                          : "-"}
                      </strong>
                    </div>
                  </div>
                  <div className="lms-notice" style={{ textAlign: "left", marginTop: 22 }}>
                    <ShieldCheck size={18} />
                    <span>
                      Bukti ini mencatat penyelesaian pembelajaran daring pada TERA. Untuk
                      memperoleh pengesahan level kompetensi aktual, lanjutkan ke tahap{" "}
                      <strong>Asesmen Praktik</strong> bersama asesor.
                    </span>
                  </div>
                  <div className="actions" style={{ justifyContent: "center", marginTop: 24 }}>
                    <button
                      type="button"
                      className="btn secondary"
                      onClick={() => {
                        setLessonIdx(0);
                        setStageMode("lesson");
                      }}
                    >
                      <BookOpen size={16} />
                      Ulas Kembali Materi
                    </button>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => {
                        onClose();
                        onGoAssessments();
                      }}
                    >
                      <ClipboardCheck size={16} />
                      Lanjut ke Jadwal Asesmen
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Sticky Bottom Navigation Bar (Lesson Mode) */}
          {stageMode === "lesson" && activeLesson && (
            <footer className="lms-footer">
              <button
                type="button"
                className="btn secondary"
                disabled={lessonIdx <= 0}
                onClick={() => setLessonIdx((i) => Math.max(0, i - 1))}
              >
                <ArrowLeft size={16} />
                Modul Sebelumnya
              </button>

              <div className="lms-footer-right">
                {enrollment && !isLessonDone && (
                  <button
                    type="button"
                    className="btn ghost"
                    disabled={busy}
                    onClick={handleMarkOnly}
                  >
                    <Check size={16} />
                    Tandai Dibaca
                  </button>
                )}

                {enrollment ? (
                  <button
                    type="button"
                    className="btn"
                    disabled={busy}
                    onClick={handleMarkAndNext}
                  >
                    {!isLessonDone
                      ? lessonIdx < lessons.length - 1
                        ? "Selesai & Modul Berikutnya"
                        : quizQuestions.length > 0
                          ? "Selesai & Lanjut ke Kuis"
                          : "Selesaikan Kelas"
                      : lessonIdx < lessons.length - 1
                        ? "Modul Berikutnya"
                        : quizQuestions.length > 0
                          ? "Lanjut ke Kuis"
                          : "Lihat Ringkasan"}
                    <ArrowRight size={16} />
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn secondary"
                    onClick={goNextFromLesson}
                    disabled={lessonIdx >= lessons.length - 1 && quizQuestions.length === 0}
                  >
                    {lessonIdx < lessons.length - 1 ? "Pratinjau Berikutnya" : "Lihat Kuis"}
                    <ArrowRight size={16} />
                  </button>
                )}
              </div>
            </footer>
          )}
        </main>
      </div>
    </div>
  );
}
