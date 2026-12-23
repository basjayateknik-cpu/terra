"use client";
import React, { useMemo, useState } from "react";

type Row = Record<string, any>;

export interface AssignCourseModalProps {
  courses: Row[];
  employees: Row[];
  enrollments: Row[];
  initialCourseId?: number | null;
  busy: boolean;
  onCancel: () => void;
  onAssign: (courseId: number, employeeIds: number[], dueDate: string) => Promise<void>;
}

export default function AssignCourseModal({
  courses,
  employees,
  enrollments,
  initialCourseId,
  busy,
  onCancel,
  onAssign,
}: AssignCourseModalProps) {
  const [courseId, setCourseId] = useState<number | "">(initialCourseId ?? "");
  const [dueDate, setDueDate] = useState("");
  const [query, setQuery] = useState("");
  const [site, setSite] = useState("");
  const [position, setPosition] = useState("");
  const [selected, setSelected] = useState<number[]>([]);
  const [localError, setLocalError] = useState("");

  const active = employees.filter((e) => e.active !== false);
  const sites = Array.from(new Set(active.map((e) => e.site).filter(Boolean))).sort();
  const positions = Array.from(new Set(active.map((e) => e.position).filter(Boolean))).sort();
  const enrolled = useMemo(
    () => new Set(enrollments.filter((en) => en.course === courseId).map((en) => en.employee)),
    [enrollments, courseId],
  );
  const visible = active.filter(
    (e) =>
      (!site || e.site === site) &&
      (!position || e.position === position) &&
      (!query || (e.name + " " + e.nik).toLowerCase().includes(query.toLowerCase())),
  );
  const selectable = visible.filter((e) => !enrolled.has(e.id));
  const allVisibleSelected =
    selectable.length > 0 && selectable.every((e) => selected.includes(e.id));

  const toggle = (id: number) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  const toggleAllVisible = () =>
    setSelected((prev) =>
      allVisibleSelected
        ? prev.filter((id) => !selectable.some((e) => e.id === id))
        : Array.from(new Set([...prev, ...selectable.map((e) => e.id)])),
    );

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError("");
    if (!courseId) return setLocalError("Pilih pelatihan terlebih dahulu.");
    const ids = selected.filter((id) => !enrolled.has(id));
    if (!ids.length) return setLocalError("Pilih minimal satu karyawan yang belum terdaftar.");
    try {
      await onAssign(Number(courseId), ids, dueDate);
    } catch (err: any) {
      setLocalError(err.message || "Gagal menugaskan pelatihan.");
    }
  };

  return (
    <form onSubmit={submit}>
      {localError && (
        <div className="alert error" role="alert" style={{ marginBottom: 14 }}>
          {localError}
        </div>
      )}
      <div className="form-grid">
        <label className="field">
          Pelatihan
          <select
            value={courseId}
            onChange={(e) => {
              setCourseId(e.target.value ? Number(e.target.value) : "");
              setSelected([]);
            }}
            required
          >
            <option value="">Pilih pelatihan terbit</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Tenggat (opsional)
          <input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
        </label>
        <label className="field">
          Cari karyawan
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Nama atau NIK"
          />
        </label>
        <div className="field">
          <span>Filter</span>
          <div className="assign-filters">
            <select value={site} onChange={(e) => setSite(e.target.value)} aria-label="Lokasi">
              <option value="">Semua lokasi</option>
              {sites.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <select
              value={position}
              onChange={(e) => setPosition(e.target.value)}
              aria-label="Jabatan"
            >
              <option value="">Semua jabatan</option>
              {positions.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      <div className="assign-head">
        <label className="assign-check">
          <input
            type="checkbox"
            checked={allVisibleSelected}
            disabled={!courseId || !selectable.length}
            onChange={toggleAllVisible}
          />
          Pilih semua yang tampil ({selectable.length})
        </label>
        <span className="small muted">{selected.length} karyawan dipilih</span>
      </div>
      <div className="assign-list">
        {visible.map((e) => {
          const already = !!courseId && enrolled.has(e.id);
          return (
            <label className={"assign-row" + (already ? " disabled" : "")} key={e.id}>
              <input
                type="checkbox"
                disabled={!courseId || already}
                checked={already || selected.includes(e.id)}
                onChange={() => toggle(e.id)}
              />
              <span className="grow">
                <strong>{e.name}</strong>
                <span className="tiny muted">
                  {" "}
                  · {e.nik} · {e.position || "-"} · {e.site || "-"}
                </span>
              </span>
              {already && <span className="pill">Sudah terdaftar</span>}
            </label>
          );
        })}
        {!visible.length && <div className="empty">Tidak ada karyawan yang cocok.</div>}
      </div>

      <div className="modal-footer">
        <button type="button" className="btn secondary" onClick={onCancel}>
          Batal
        </button>
        <button type="submit" className="btn" disabled={busy || !courseId || !selected.length}>
          {busy ? "Menugaskan..." : `Tugaskan ke ${selected.length} karyawan`}
        </button>
      </div>
    </form>
  );
}
