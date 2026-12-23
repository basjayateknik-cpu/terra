"use client";
import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Lightbulb, Plus, Sparkles } from "lucide-react";

type Row = Record<string, any>;
type Api = (path: string, method?: string, body?: any) => Promise<any>;

function useAiCall(api: Api) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Row | null>(null);
  const call = async (path: string, body: any = {}) => {
    setBusy(true);
    setError("");
    try {
      const r = await api(path, "POST", body);
      setResult(r);
      return r;
    } catch (e: any) {
      setError(e.message || "Permintaan AI gagal.");
      return null;
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, result, call, setResult };
}

function Notice() {
  return (
    <p className="tiny muted ai-notice">
      <Sparkles size={12} /> Dibuat AI dari data TERA. Periksa sebelum dipakai; keputusan tetap di tangan Anda.
    </p>
  );
}

function List({ title, items, icon }: { title: string; items: string[]; icon?: React.ReactNode }) {
  if (!items?.length) return null;
  return (
    <div className="ai-block">
      <h4>
        {icon}
        {title}
      </h4>
      <ul>
        {items.map((t, i) => (
          <li key={i}>{t}</li>
        ))}
      </ul>
    </div>
  );
}

const RunButton = ({ busy, onClick, label }: { busy: boolean; onClick: () => void; label: string }) => (
  <button type="button" className="btn" disabled={busy} onClick={onClick}>
    <Sparkles size={15} />
    {busy ? "AI sedang menganalisis..." : label}
  </button>
);

/* ---------------------------------------------------------------- 1 + 2 */

export function DevelopmentAdvisor({
  api,
  employees,
  courses,
  initialEmployee,
  canManage,
  onAssign,
  onCreatePlan,
}: {
  api: Api;
  employees: { value: number; label: string }[];
  courses: Row[];
  initialEmployee?: number | null;
  canManage: boolean;
  onAssign: (courseId: number, employeeId: number) => Promise<void>;
  onCreatePlan: (plan: Row, employeeId: number) => Promise<void>;
}) {
  const [emp, setEmp] = useState<number | "">(initialEmployee ?? employees[0]?.value ?? "");
  const [done, setDone] = useState<Record<string, boolean>>({});
  const { busy, error, result: r, call, setResult } = useAiCall(api);
  const courseTitle = (id: number) => courses.find((c) => c.id === id)?.title || "Kelas #" + id;
  const act = async (key: string, fn: () => Promise<void>) => {
    try {
      await fn();
      setDone((d) => ({ ...d, [key]: true }));
    } catch {
      /* error shown by parent */
    }
  };
  return (
    <div className="ai-panel">
      <div className="form-grid">
        <label className="field">
          Karyawan
          <select
            value={emp}
            onChange={(e) => {
              setEmp(Number(e.target.value));
              setResult(null);
              setDone({});
            }}
          >
            {employees.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <div className="field" style={{ justifyContent: "flex-end" }}>
          <RunButton busy={busy} label="Analisis Kebutuhan Pengembangan" onClick={() => emp && call("ai/development/", { employee: emp })} />
        </div>
      </div>
      {error && <div className="alert error">{error}</div>}
      {r && (
        <>
          {r.summary && <p className="ai-summary">{r.summary}</p>}
          <div className="ai-block">
            <h4>Kesenjangan terhadap standar jabatan</h4>
            {r.gaps.length ? (
              <div className="ai-chips">
                {r.gaps.map((g: Row) => (
                  <span className="pill amber" key={g.code} title={g.name}>
                    {g.code} · {g.current}/{g.target}
                    {g.expired ? " (kedaluwarsa)" : ""}
                  </span>
                ))}
              </div>
            ) : (
              <p className="small muted">Tidak ada kesenjangan terhadap standar jabatan.</p>
            )}
          </div>
          <div className="ai-block">
            <h4>Rekomendasi pelatihan</h4>
            {!r.recommendations.length && <p className="small muted">Tidak ada kelas terbit yang cocok. Pertimbangkan membuat kelas baru.</p>}
            {r.recommendations.map((x: Row) => (
              <div className="ai-item" key={x.course}>
                <div className="grow">
                  <strong>{courseTitle(x.course)}</strong> <span className="pill">{x.priority}</span>
                  <div className="small muted">{x.reason}</div>
                </div>
                {canManage &&
                  (x.enrolled || done["c" + x.course] ? (
                    <span className="pill">Sudah ditugaskan</span>
                  ) : (
                    <button type="button" className="btn secondary sm" onClick={() => act("c" + x.course, () => onAssign(x.course, Number(emp)))}>
                      <Plus size={14} />
                      Tugaskan
                    </button>
                  ))}
              </div>
            ))}
          </div>
          <div className="ai-block">
            <h4>Draf rencana pengembangan</h4>
            {!r.plans.length && <p className="small muted">Tidak ada draf rencana.</p>}
            {r.plans.map((p: Row, i: number) => (
              <div className="ai-item" key={i}>
                <div className="grow">
                  <strong>{p.competency_code}</strong> · {p.goal}
                  <div className="small muted">
                    Tenggat {p.due_date}
                    {p.course ? " · Kelas: " + courseTitle(p.course) : ""}
                    {p.mentor_name ? " · Mentor: " + p.mentor_name : ""}
                  </div>
                </div>
                {canManage &&
                  (done["p" + i] ? (
                    <span className="pill">Tersimpan</span>
                  ) : (
                    <button type="button" className="btn secondary sm" onClick={() => act("p" + i, () => onCreatePlan(p, Number(emp)))}>
                      <Plus size={14} />
                      Simpan Rencana
                    </button>
                  ))}
              </div>
            ))}
          </div>
          <Notice />
        </>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- 5 */

export function TeamSummary({ api, period }: { api: Api; period: string }) {
  const { busy, error, result: r, call } = useAiCall(api);
  return (
    <div className="ai-panel">
      <RunButton busy={busy} label={`Buat Ringkasan Periode ${period === "all" ? "Semua" : period}`} onClick={() => call("ai/team-summary/", { period })} />
      {error && <div className="alert error">{error}</div>}
      {r && (
        <>
          <p className="ai-summary">{r.headline}</p>
          <List title="Hal positif" items={r.highlights} icon={<CheckCircle2 size={15} />} />
          <List title="Perlu perhatian" items={r.concerns} icon={<AlertTriangle size={15} />} />
          <List title="Tindakan yang disarankan" items={r.actions} icon={<Lightbulb size={15} />} />
          {r.by_site?.length > 0 && (
            <List title="Per lokasi" items={r.by_site.map((s: Row) => `${s.site}: ${s.note}`)} />
          )}
          <Notice />
        </>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- 6 */

export function QuizReview({ api, courseId }: { api: Api; courseId: number }) {
  const { busy, error, result: r, call } = useAiCall(api);
  return (
    <div className="ai-panel">
      <RunButton busy={busy} label="Analisis Kuis dengan AI" onClick={() => call(`courses/${courseId}/ai_quiz_review/`)} />
      {error && <div className="alert error">{error}</div>}
      {r && (
        <>
          <p className="ai-summary">
            {r.summary} <span className="muted small">({r.attempts} percobaan kuis)</span>
          </p>
          <div className="ai-block">
            <h4>Tingkat salah per soal</h4>
            {r.stats.map((s: Row) => {
              const item = r.items.find((i: Row) => i.question_id === String(s.id));
              return (
                <div className="ai-item" key={s.id}>
                  <div className="grow">
                    <strong>{s.question}</strong>
                    <div className="small muted">
                      {s.wrong_rate == null ? "Belum ada jawaban" : `${s.wrong_rate}% salah dari ${s.attempts} jawaban`}
                      {s.common_wrong ? ` · paling sering dipilih keliru: "${s.common_wrong}"` : ""}
                    </div>
                    {item && (
                      <div className="small ai-fix">
                        <AlertTriangle size={13} /> {item.issue} <br />
                        <Lightbulb size={13} /> {item.suggestion}
                      </div>
                    )}
                  </div>
                  {s.wrong_rate != null && (
                    <span className={"pill " + (s.wrong_rate >= 50 ? "red" : s.wrong_rate >= 30 ? "amber" : "")}>{s.wrong_rate}%</span>
                  )}
                </div>
              );
            })}
          </div>
          <Notice />
        </>
      )}
    </div>
  );
}

/* ---------------------------------------------------------------- 7 */

export function WoIdeas({ api, sites, onCreate }: { api: Api; sites: string[]; onCreate: (idea: Row) => void }) {
  const [site, setSite] = useState("");
  const { busy, error, result: r, call } = useAiCall(api);
  return (
    <div className="ai-panel">
      <div className="form-grid">
        <label className="field">
          Lokasi
          <select value={site} onChange={(e) => setSite(e.target.value)}>
            <option value="">Semua lokasi</option>
            {sites.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <div className="field" style={{ justifyContent: "flex-end" }}>
          <RunButton busy={busy} label="Cari Ide dari Work Order" onClick={() => call("ai/wo-ideas/", { site })} />
        </div>
      </div>
      {error && <div className="alert error">{error}</div>}
      {r && (
        <>
          <p className="small muted">Berdasarkan {r.wo_count} work order.</p>
          {!r.ideas.length && <p className="small muted">AI tidak menemukan topik baru.</p>}
          {r.ideas.map((idea: Row, i: number) => (
            <div className="ai-item" key={i}>
              <div className="grow">
                <strong>{idea.title}</strong>
                <div className="small muted">{idea.reason}</div>
                {idea.wo_examples?.length > 0 && <div className="tiny muted">Contoh WO: {idea.wo_examples.join("; ")}</div>}
                {idea.outline?.length > 0 && <div className="tiny muted">Garis besar: {idea.outline.join(" → ")}</div>}
              </div>
              <button type="button" className="btn secondary sm" onClick={() => onCreate(idea)}>
                <Plus size={14} />
                Buat Kelas
              </button>
            </div>
          ))}
          <Notice />
        </>
      )}
    </div>
  );
}
