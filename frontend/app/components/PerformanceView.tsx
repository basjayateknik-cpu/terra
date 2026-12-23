"use client";
import React, { useMemo, useState } from "react";
import {
  Award,
  BookOpen,
  CalendarCheck2,
  ClipboardList,
  Download,
  Eye,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  Wrench,
} from "lucide-react";

type Row = Record<string, any>;

export interface PerformanceViewProps {
  summary: Row | null;
  attendanceList: Row[];
  kpis: Row[];
  employees: Row[];
  period: string;
  search: string;
  site: string;
  manager: boolean;
  admin: boolean;
  busy: boolean;
  onChangePeriod: (period: string) => void;
  onOpenAttendanceForm: (prefill?: Row) => void;
  onOpenAttendanceCsv: () => void;
  canSyncAttendanceApi?: boolean;
  onSyncAttendanceApi?: (period: string) => void;
  onDeleteAttendance: (attId: number) => void;
  onOpenKpiForm: () => void;
  onValidateKpi: (kpiId: number) => void;
  onOpenEmployeeWOs: (emp: Row) => void;
  onOpenDetail: (item: Row) => void;
}

function gradePillClass(grade: string) {
  if (grade === "Sangat Baik") return "pill";
  if (grade === "Baik") return "pill blue";
  if (grade === "Perlu Perhatian") return "pill red";
  return "pill gray";
}

export default function PerformanceView({
  summary,
  attendanceList,
  kpis,
  employees,
  period,
  search,
  site,
  manager,
  admin,
  busy,
  onChangePeriod,
  onOpenAttendanceForm,
  onOpenAttendanceCsv,
  canSyncAttendanceApi,
  onSyncAttendanceApi,
  onDeleteAttendance,
  onOpenKpiForm,
  onValidateKpi,
  onOpenEmployeeWOs,
  onOpenDetail,
}: PerformanceViewProps) {
  const [subTab, setSubTab] = useState<"combined" | "attendance" | "kpi">("combined");
  const currentMonth = new Date().toISOString().slice(0, 7);

  const periodOptions = useMemo(() => {
    const set = new Set<string>([currentMonth]);
    for (const p of summary?.available_periods || []) set.add(p);
    return Array.from(set).sort().reverse();
  }, [summary?.available_periods, currentMonth]);

  const q = search.trim().toLowerCase();
  const visibleItems: Row[] = useMemo(() => {
    const raw: Row[] = summary?.items || [];
    return raw.filter((item) => {
      if (site && item.site !== site) return false;
      if (q) {
        const hay = `${item.name} ${item.nik} ${item.position} ${item.site} ${item.grade}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [summary?.items, site, q]);

  const visibleAttendance: Row[] = useMemo(() => {
    return attendanceList.filter((a) => {
      if (site && a.site !== site) return false;
      if (period !== "all" && a.period !== period) return false;
      if (q) {
        const hay = `${a.employee_name} ${a.employee_nik} ${a.site} ${a.period} ${a.notes || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [attendanceList, site, period, q]);

  const stats = useMemo(() => {
    const attRates = visibleItems
      .filter((x) => x.attendance)
      .map((x) => x.attendance.attendance_rate as number);
    const lateTotal = visibleItems.reduce((s, x) => s + (x.attendance?.late_days || 0), 0);
    const woTotal = visibleItems.reduce((s, x) => s + (x.wo?.total || 0), 0);
    const woDone = visibleItems.reduce((s, x) => s + (x.wo?.completed || 0), 0);
    const lmsEnrolled = visibleItems.reduce((s, x) => s + (x.learning?.enrolled || 0), 0);
    const lmsDone = visibleItems.reduce((s, x) => s + (x.learning?.completed || 0), 0);
    const scores = visibleItems
      .filter((x) => x.combined_score !== null && x.combined_score !== undefined)
      .map((x) => x.combined_score as number);
    return {
      avgAtt: attRates.length ? (attRates.reduce((a, b) => a + b, 0) / attRates.length).toFixed(1) : null,
      withAtt: attRates.length,
      lateTotal,
      woTotal,
      woDone,
      lmsEnrolled,
      lmsDone,
      avgScore: scores.length ? (scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(1) : null,
    };
  }, [visibleItems]);

  return (
    <>
      <div className="alert">
        <strong>Rekap Kinerja Terpadu</strong> menggabungkan 3 pilar per karyawan:{" "}
        <strong>Absensi</strong> (hadir, terlambat, izin/sakit, alpha · bobot 40%),{" "}
        <strong>Work Order CMMS</strong> (jumlah WO dikerjakan &amp; selesai · bobot 35%), dan{" "}
        <strong>Pembelajaran LMS</strong> (jumlah pelatihan diambil &amp; progres · bobot 25%).
        Pilar yang belum memiliki data tidak diubah menjadi nol.
      </div>

      {/* 4 Overview Stat Cards */}
      <div className="stats">
        <div className="stat">
          <div className="stat-icon">
            <CalendarCheck2 size={23} />
          </div>
          <div>
            <strong>{stats.avgAtt !== null ? `${stats.avgAtt}%` : "—"}</strong>
            <span>
              Rata-rata Kehadiran ({stats.withAtt}/{visibleItems.length} org · {stats.lateTotal} telat)
            </span>
          </div>
        </div>
        <div className="stat">
          <div className="stat-icon">
            <Wrench size={23} />
          </div>
          <div>
            <strong>
              {stats.woDone}/{stats.woTotal}
            </strong>
            <span>WO CMMS Selesai / Dikerjakan</span>
          </div>
        </div>
        <div className="stat">
          <div className="stat-icon">
            <BookOpen size={23} />
          </div>
          <div>
            <strong>{stats.lmsEnrolled}</strong>
            <span>Pembelajaran Diambil ({stats.lmsDone} selesai)</span>
          </div>
        </div>
        <div className="stat">
          <div className="stat-icon">
            <Award size={23} />
          </div>
          <div>
            <strong>{stats.avgScore !== null ? stats.avgScore : "—"}</strong>
            <span>Rata-rata Indeks Gabungan</span>
          </div>
        </div>
      </div>

      {/* Controls & Sub-Tabs */}
      <div className="filters">
        <div className="filter-tabs" style={{ marginBottom: 0 }}>
          <button
            type="button"
            className={"filter-tab " + (subTab === "combined" ? "active" : "")}
            onClick={() => setSubTab("combined")}
          >
            Ringkasan Terpadu <span>{visibleItems.length}</span>
          </button>
          <button
            type="button"
            className={"filter-tab " + (subTab === "attendance" ? "active" : "")}
            onClick={() => setSubTab("attendance")}
          >
            Data Absensi <span>{visibleAttendance.length}</span>
          </button>
          <button
            type="button"
            className={"filter-tab " + (subTab === "kpi" ? "active" : "")}
            onClick={() => setSubTab("kpi")}
          >
            KPI Manual <span>{kpis.length}</span>
          </button>
        </div>

        <div className="actions">
          <select
            className="location"
            value={period}
            onChange={(e) => onChangePeriod(e.target.value)}
            aria-label="Filter periode kinerja"
          >
            <option value="all">Semua Periode</option>
            {periodOptions.map((p) => (
              <option key={p} value={p}>
                Periode {p}
              </option>
            ))}
          </select>
          {manager && (
            <button
              type="button"
              className="btn sm"
              onClick={() =>
                onOpenAttendanceForm({
                  period: period === "all" ? currentMonth : period,
                })
              }
            >
              <Plus size={15} />
              Input Absensi
            </button>
          )}
          {admin && canSyncAttendanceApi && onSyncAttendanceApi && (
            <button
              type="button"
              className="btn secondary sm"
              disabled={busy}
              onClick={() => onSyncAttendanceApi(period)}
            >
              <RefreshCw size={15} />
              Tarik Absensi API
            </button>
          )}
          {admin && (
            <button
              type="button"
              className="btn secondary sm"
              onClick={onOpenAttendanceCsv}
            >
              <Upload size={15} />
              Impor CSV Absensi
            </button>
          )}
          {manager && subTab === "kpi" && (
            <button type="button" className="btn secondary sm" onClick={onOpenKpiForm}>
              <ClipboardList size={15} />
              Input KPI Manual
            </button>
          )}
        </div>
      </div>

      {/* TAB 1: COMBINED SCORECARD */}
      {subTab === "combined" && (
        <div className="card">
          {visibleItems.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Karyawan</th>
                    <th>Absensi (Hadir / Telat / Lainnya)</th>
                    <th>WO Dikerjakan</th>
                    <th>Pembelajaran Diambil</th>
                    <th>Indeks Gabungan</th>
                    <th>Tindakan</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleItems.map((item) => {
                    const att = item.attendance;
                    const wo = item.wo;
                    const lms = item.learning;
                    const empObj = employees.find((e) => e.id === item.employee_id);
                    return (
                      <tr key={item.employee_id}>
                        <td>
                          <strong>{item.name}</strong>
                          <div className="tiny muted">
                            {item.nik} · {item.position} · {item.site}
                          </div>
                        </td>
                        <td>
                          {att ? (
                            <div className="perf-att-cell">
                              <div className="perf-chips">
                                <span className="perf-chip green">
                                  Hadir {att.present_days}/{att.working_days}
                                </span>
                                <span className={"perf-chip " + (att.late_days > 0 ? "amber" : "gray")}>
                                  Telat {att.late_days}
                                </span>
                                {(att.leave_days > 0 || att.sick_days > 0) && (
                                  <span className="perf-chip blue">
                                    Izin/Sakit {att.leave_days + att.sick_days}
                                  </span>
                                )}
                                {att.absent_days > 0 && (
                                  <span className="perf-chip red">Alpha {att.absent_days}</span>
                                )}
                              </div>
                              <div className="tiny muted">
                                Kehadiran {att.attendance_rate}% · Tepat waktu {att.on_time_rate}% ({att.period})
                              </div>
                            </div>
                          ) : (
                            <span className="muted small">Belum ada data absensi</span>
                          )}
                        </td>
                        <td>
                          {wo.total > 0 ? (
                            <div>
                              <button
                                type="button"
                                className="btn secondary sm"
                                onClick={() => empObj && onOpenEmployeeWOs(empObj)}
                              >
                                {wo.completed}/{wo.total} WO Selesai
                              </button>
                              <div className="tiny muted" style={{ marginTop: 4 }}>
                                Penyelesaian {wo.completion_rate}%
                                {wo.in_progress > 0 ? ` · ${wo.in_progress} aktif` : ""}
                              </div>
                            </div>
                          ) : (
                            <span className="muted small">0 WO</span>
                          )}
                        </td>
                        <td>
                          {lms.enrolled > 0 ? (
                            <div className="perf-lms-cell">
                              <strong>
                                {lms.enrolled} kelas{" "}
                                <span className="muted small">({lms.completed} selesai)</span>
                              </strong>
                              <div className="progress" style={{ margin: "5px 0 4px", maxWidth: 150 }}>
                                <span style={{ width: `${lms.avg_progress ?? 0}%` }} />
                              </div>
                              <div className="tiny muted">
                                Progres {lms.avg_progress ?? 0}%
                                {lms.avg_quiz_score !== null ? ` · Kuis ${lms.avg_quiz_score}` : ""}
                              </div>
                            </div>
                          ) : (
                            <span className="muted small">0 pelatihan</span>
                          )}
                        </td>
                        <td>
                          <div className="perf-score-cell">
                            <strong>
                              {item.combined_score !== null ? item.combined_score : "—"}
                            </strong>
                            <span className={gradePillClass(item.grade)}>{item.grade}</span>
                          </div>
                          <div className="tiny muted">{item.pillars_available}/3 pilar terisi</div>
                        </td>
                        <td>
                          <div className="actions nowrap">
                            <button
                              type="button"
                              className="btn ghost sm"
                              onClick={() => onOpenDetail(item)}
                            >
                              <Eye size={14} />
                              Detail
                            </button>
                            {manager && (
                              <button
                                type="button"
                                className="btn secondary sm"
                                onClick={() =>
                                  onOpenAttendanceForm({
                                    employee: item.employee_id,
                                    period:
                                      att?.period ||
                                      (period === "all" ? currentMonth : period),
                                    working_days: att?.working_days ?? 22,
                                    present_days: att?.present_days ?? 22,
                                    late_days: att?.late_days ?? 0,
                                    leave_days: att?.leave_days ?? 0,
                                    sick_days: att?.sick_days ?? 0,
                                    absent_days: att?.absent_days ?? 0,
                                    notes: att?.notes ?? "",
                                  })
                                }
                              >
                                {att ? "Ubah Absensi" : "Input Absensi"}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty">Belum ada karyawan dalam lingkup filter saat ini.</div>
          )}
        </div>
      )}

      {/* TAB 2: ATTENDANCE HISTORY */}
      {subTab === "attendance" && (
        <div className="card">
          <div className="card-head">
            <h2>Rekap Absensi Karyawan</h2>
            <a className="btn ghost sm" href="/template_absensi.csv" download>
              <Download size={14} />
              Unduh Template CSV
            </a>
          </div>
          {visibleAttendance.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Karyawan</th>
                    <th>Periode</th>
                    <th>Hari Kerja</th>
                    <th>Hadir</th>
                    <th>Terlambat</th>
                    <th>Izin / Sakit</th>
                    <th>Alpha</th>
                    <th>Kehadiran</th>
                    <th>Tindakan</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleAttendance.map((a) => (
                    <tr key={a.id}>
                      <td>
                        <strong>{a.employee_name}</strong>
                        <div className="tiny muted">
                          {a.employee_nik} · {a.site}
                        </div>
                      </td>
                      <td>
                        <span className="code">{a.period}</span>
                      </td>
                      <td>{a.working_days}</td>
                      <td>
                        <strong>{a.present_days}</strong>
                      </td>
                      <td>
                        <span className={"perf-chip " + (a.late_days > 0 ? "amber" : "gray")}>
                          {a.late_days}
                        </span>
                      </td>
                      <td>
                        {a.leave_days} izin / {a.sick_days} sakit
                      </td>
                      <td>
                        <span className={"perf-chip " + (a.absent_days > 0 ? "red" : "gray")}>
                          {a.absent_days}
                        </span>
                      </td>
                      <td>
                        <strong>{a.attendance_rate ?? "-"}%</strong>
                        <div className="tiny muted">Tepat waktu {a.on_time_rate ?? "-"}%</div>
                      </td>
                      <td>
                        <div className="actions nowrap">
                          {manager && (
                            <>
                              <button
                                type="button"
                                className="btn secondary sm"
                                onClick={() => onOpenAttendanceForm(a)}
                              >
                                Ubah
                              </button>
                              <button
                                type="button"
                                className="btn danger-outline sm"
                                disabled={busy}
                                onClick={() => onDeleteAttendance(a.id)}
                                aria-label="Hapus data absensi"
                              >
                                <Trash2 size={14} />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty">
              Belum ada data absensi untuk periode ini. Gunakan tombol <strong>Input Absensi</strong>{" "}
              atau <strong>Impor CSV Absensi</strong> di atas.
            </div>
          )}
        </div>
      )}

      {/* TAB 3: MANUAL KPI ENTRIES */}
      {subTab === "kpi" && (
        <div className="card">
          <div className="card-head">
            <h2>Indikator KPI Tambahan (Manual Terverifikasi)</h2>
            {manager && (
              <button type="button" className="btn sm" onClick={onOpenKpiForm}>
                <Plus size={15} />
                Input KPI Manual
              </button>
            )}
          </div>
          {kpis.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Karyawan</th>
                    <th>Periode / Indikator</th>
                    <th>Data Sumber</th>
                    <th>Realisasi</th>
                    <th>Status</th>
                    <th>Tindakan</th>
                  </tr>
                </thead>
                <tbody>
                  {kpis.map((k) => (
                    <tr key={k.id}>
                      <td>{k.employee_name}</td>
                      <td>
                        <strong>{k.period}</strong>
                        <div className="small muted">{k.indicator}</div>
                      </td>
                      <td>
                        {k.source} · {k.numerator ?? "?"} / {k.denominator ?? "?"}
                      </td>
                      <td>{k.actual === null ? "Belum tersedia" : k.actual + "%"}</td>
                      <td>
                        <span className={"pill " + (k.status === "validated" ? "" : "amber")}>
                          {k.status === "validated" ? "Tervalidasi" : "Draf"}
                        </span>
                      </td>
                      <td>
                        {manager && k.status !== "validated" && (
                          <button
                            type="button"
                            className="btn secondary sm"
                            disabled={busy}
                            onClick={() => onValidateKpi(k.id)}
                          >
                            Validasi
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty">Belum ada indikator KPI manual tambahan.</div>
          )}
        </div>
      )}
    </>
  );
}
