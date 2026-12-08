"use client";
import React, { useEffect, useState } from "react";
import {
  Home,
  BookOpen,
  Library,
  GraduationCap,
  TrendingUp,
  FolderUp,
  ClipboardCheck,
  ShieldCheck,
  BarChart3,
  FileChartColumn,
  Settings,
  Search,
  Bell,
  LogOut,
  Menu,
  X,
  Users,
  Layers,
  Upload,
  Plus,
  Download,
  ChevronRight,
  Check,
  FileText,
  Clock,
  CalendarDays,
  Play,
  Building2,
  Link2,
  RefreshCw,
  Inbox,
  LockKeyhole,
  Eye,
  EyeOff,
  CheckCircle2,
  ArrowRight,
  ExternalLink,
  KeyRound,
  Award,
} from "lucide-react";
type Row = Record<string, any>;
type Field = {
  name: string;
  label: string;
  type?: string;
  required?: boolean;
  options?: { value: string | number; label: string }[];
  value?: any;
  help?: string;
};
const icons: Record<string, React.ElementType> = {
  dashboard: Home,
  learning: BookOpen,
  catalog: Library,
  competencies: GraduationCap,
  plans: TrendingUp,
  materials: FolderUp,
  assessments: ClipboardCheck,
  hse: ShieldCheck,
  kpis: BarChart3,
  reports: FileChartColumn,
  admin: Settings,
};
const statuses: Record<string, string> = {
  draft: "Draf",
  candidate: "Kandidat katalog",
  review: "Menunggu peninjauan",
  published: "Terbit",
  scheduled: "Terjadwal",
  submitted: "Bukti terkirim",
  approved: "Disahkan",
  proposed: "Diusulkan",
  validated: "Tervalidasi",
  ready: "Teks terbaca",
  needs_text: "Perlu teks/OCR",
  pending: "Menunggu proses",
  error: "Perlu pemeriksaan",
};
const names: Record<string, string> = {
  dashboard: "Beranda",
  learning: "Pembelajaran Saya",
  catalog: "Katalog Pelatihan",
  competencies: "Kompetensi",
  plans: "Rencana Pengembangan",
  materials: "Materi dan Pemetaan",
  assessments: "Asesmen",
  hse: "HSE",
  kpis: "Kinerja",
  reports: "Laporan",
  admin: "Administrasi",
};
const resources = [
  "employees",
  "competencies",
  "standards",
  "materials",
  "courses",
  "enrollments",
  "assessments",
  "records",
  "plans",
  "hse",
  "kpis",
  "workorders",
];
const escapeError = (v: any): string =>
  typeof v === "string"
    ? v
    : Array.isArray(v)
      ? v.map(escapeError).join(" ")
      : v && typeof v === "object"
        ? Object.entries(v)
            .map(
              ([k, x]) =>
                (k === "detail" || k === "non_field_errors" ? "" : k + ": ") +
                escapeError(x),
            )
            .join(" ")
        : "Permintaan belum berhasil.";
function csrfToken() {
  return (
    document.cookie
      .split("; ")
      .find((x) => x.startsWith("csrftoken="))
      ?.split("=")
      .slice(1)
      .join("=") || ""
  );
}
async function api(path: string, method = "GET", body?: any) {
  const form = body instanceof FormData;
  const res = await fetch("/api/" + path, {
    method,
    credentials: "same-origin",
    headers: {
      ...(form ? {} : { "Content-Type": "application/json" }),
      ...(method !== "GET"
        ? { "X-CSRFToken": decodeURIComponent(csrfToken()) }
        : {}),
    },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  });
  const result = await res
    .json()
    .catch(() => ({ detail: "Respons server tidak dapat dibaca." }));
  if (!res.ok) throw new Error(escapeError(result));
  return result;
}
function Brand() {
  return (
    <div className="brand">
      <div className="brand-symbol" aria-hidden="true">
        <i className="b1" />
        <i className="b2">
          <span className="jaya-mark">
            <img src="/jaya.png" alt="" />
          </span>
        </i>
        <i className="b3" />
        <i className="b4" />
      </div>
      <div>
        <strong>TERA</strong>
        <small>Learning &amp; Competency</small>
      </div>
    </div>
  );
}
function Pill({ value }: { value: string }) {
  const lower = (value || "").toLowerCase();
  const variant = [
    "draft",
    "candidate",
    "scheduled",
    "pending",
    "belum dinilai",
  ].includes(lower)
    ? "gray"
    : ["assigned"].includes(lower)
      ? "blue"
      : [
            "review",
            "proposed",
            "submitted",
            "needs_text",
            "dalam proses",
            "perlu asesmen ulang",
            "in progress",
          ].includes(lower)
        ? "amber"
        : ["error", "temuan kritis terbuka", "nonaktif", "hold"].includes(lower)
          ? "red"
          : "";
  return (
    <span className={"pill " + variant}>{statuses[value] || value}</span>
  );
}
function Empty({
  text = "Belum ada data untuk ditampilkan.",
}: {
  text?: string;
}) {
  return (
    <div className="empty">
      <Inbox size={32} />
      {text}
    </div>
  );
}
function Progress({ value }: { value: number }) {
  return (
    <div
      className="progress"
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label="Kemajuan pembelajaran"
    >
      <span style={{ width: value + "%" }} />
    </div>
  );
}
function Table({
  headers,
  rows,
}: {
  headers: string[];
  rows: React.ReactNode[][];
}) {
  return rows.length ? (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {headers.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, j) => (
                <td key={j}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty />
  );
}
function FieldInput({ f }: { f: Field }) {
  const [reveal, setReveal] = useState(false);
  const isPass = f.type === "password";
  return (
    <label
      className={
        "field " +
        (["textarea", "file", "json", "multiselect"].includes(f.type || "")
          ? "full"
          : "")
      }
    >
      <span>
        {f.label}
        {f.required ? " *" : ""}
      </span>
      {f.type === "select" || f.type === "multiselect" ? (
        <select
          name={f.name}
          required={f.required}
          defaultValue={
            f.type === "multiselect" ? (f.value ?? []) : (f.value ?? "")
          }
          multiple={f.type === "multiselect"}
          size={f.type === "multiselect" ? 6 : undefined}
        >
          {f.type === "select" && <option value="">Pilih...</option>}
          {f.options?.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      ) : f.type === "textarea" || f.type === "json" ? (
        <textarea
          name={f.name}
          required={f.required}
          defaultValue={f.value ?? ""}
        />
      ) : f.type === "checkbox" ? (
        <input
          name={f.name}
          type="checkbox"
          defaultChecked={f.value ?? false}
        />
      ) : isPass ? (
        <div className="input-wrap">
          <input
            name={f.name}
            type={reveal ? "text" : "password"}
            required={f.required}
            defaultValue={f.value ?? ""}
          />
          <button
            type="button"
            className="input-toggle"
            aria-label={reveal ? "Sembunyikan kata sandi" : "Lihat kata sandi"}
            onClick={() => setReveal((v) => !v)}
          >
            {reveal ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        </div>
      ) : (
        <input
          name={f.name}
          type={f.type || "text"}
          required={f.required}
          defaultValue={f.type === "file" ? undefined : (f.value ?? "")}
          accept={f.type === "file" ? ".pdf,.docx,.pptx,.txt,.md" : undefined}
          min={f.type === "number" ? 0 : undefined}
          step={f.type === "number" ? "any" : undefined}
        />
      )}{" "}
      {f.help && <small className="muted">{f.help}</small>}
    </label>
  );
}

export default function App() {
  const [user, setUser] = useState<Row | null>(null),
    [boot, setBoot] = useState(true),
    [data, setData] = useState<Record<string, Row[]>>({}),
    [dash, setDash] = useState<Row>({}),
    [page, setPage] = useState("dashboard"),
    [search, setSearch] = useState(""),
    [site, setSite] = useState(""),
    [toast, setToast] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [mobile, setMobile] = useState(false),
    [modal, setModal] = useState<Row | null>(null),
    [adminTab, setAdminTab] = useState("employees"),
    [lessonIndex, setLessonIndex] = useState(0),
    [answers, setAnswers] = useState<Record<string, number>>({}),
    [quizResult, setQuizResult] = useState<Row | null>(null),
    [selectedCodes, setSelectedCodes] = useState<string[]>([]),
    [reviewSearch, setReviewSearch] = useState(""),
    [showPass, setShowPass] = useState(false),
    [subFilter, setSubFilter] = useState("all"),
    [rubricDraft, setRubricDraft] = useState<Record<string, number>>({}),
    [aiConfig, setAiConfig] = useState<Row | null>(null),
    [aiForm, setAiForm] = useState({
      provider: "sumopod",
      base_url: "https://ai.sumopod.com/v1",
      model: "gpt-6-luna",
      api_key: "",
      enabled: true,
    }),
    [showAiKey, setShowAiKey] = useState(false),
    [aiTestResult, setAiTestResult] = useState<string>(""),
    [cmmsConfig, setCmmsConfig] = useState<Row | null>(null),
    [cmmsForm, setCmmsForm] = useState({
      source_system: "CMMS",
      endpoint_url: "",
      employees_endpoint_url: "",
      auth_type: "bearer",
      api_token: "",
      strict_site: true,
      enabled: true,
    }),
    [showCmmsToken, setShowCmmsToken] = useState(false),
    [cmmsFeedback, setCmmsFeedback] = useState<Row | null>(null),
    [woEmpFilter, setWoEmpFilter] = useState("all"),
    [woStatusFilter, setWoStatusFilter] = useState("all");
  const list = (key: string) => data[key] || [];
  const admin = !!user && ["admin", "hr"].includes(user.role),
    manager = !!user && ["admin", "hr", "manager"].includes(user.role),
    staff = !!user && user.role !== "employee";
  const notify = (message: string) => {
    setToast(message);
    setTimeout(() => setToast(""), 6000);
  };
  async function loadAiSettings() {
    if (!admin) return;
    const cfg = await api("ai-settings/");
    setAiConfig(cfg);
    setAiForm({
      provider: cfg.provider || "sumopod",
      base_url: cfg.base_url || "https://ai.sumopod.com/v1",
      model: cfg.model || "gpt-6-luna",
      api_key: "",
      enabled: cfg.enabled ?? true,
    });
  }
  async function loadCmmsSettings() {
    if (!admin) return;
    const cfg = await api("cmms-settings/");
    setCmmsConfig(cfg);
    setCmmsForm({
      source_system: cfg.source_system || "CMMS",
      endpoint_url: cfg.endpoint_url || "",
      employees_endpoint_url: cfg.employees_endpoint_url || "",
      auth_type: cfg.auth_type || "bearer",
      api_token: "",
      strict_site: cfg.strict_site ?? true,
      enabled: cfg.enabled ?? true,
    });
  }
  async function reload() {
    const [dashboard, ...sets] = await Promise.all([
      api("dashboard/"),
      ...resources.map((k) => api(k + "/")),
    ]);
    setDash(dashboard);
    setData(Object.fromEntries(resources.map((r, i) => [r, sets[i]])));
  }
  useEffect(() => {
    (async () => {
      try {
        await api("auth/csrf/");
        const u = await api("auth/me/");
        setUser(u);
      } catch {
      } finally {
        setBoot(false);
      }
    })();
  }, []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (modal && !busy) setModal(null);
        else if (mobile) setMobile(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modal, busy, mobile]);
  useEffect(() => {
    if (user) {
      reload().catch((e) => setError(e.message));
      if (["admin", "hr"].includes(user.role)) {
        loadAiSettings().catch(() => {});
        loadCmmsSettings().catch(() => {});
      }
    }
  }, [user]);
  async function run(
    job: () => Promise<any>,
    message = "Data berhasil disimpan.",
  ) {
    setBusy(true);
    setError("");
    try {
      await job();
      await reload();
      notify(message);
      return true;
    } catch (e: any) {
      setError(e.message);
      return false;
    } finally {
      setBusy(false);
    }
  }
  async function loginSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api("auth/csrf/");
      const u = await api("auth/login/", "POST", Object.fromEntries(f));
      setUser(u);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function signout() {
    try {
      await api("auth/logout/", "POST", {});
      setUser(null);
      setData({});
      setPage("dashboard");
      setModal(null);
    } catch (e: any) {
      notify(e.message);
    }
  }
  const open = (value: Row) => {
    setError("");
    setModal(value);
    setAnswers({});
    setQuizResult(null);
    setLessonIndex(0);
    setRubricDraft({});
  };
  const go = (next: string) => {
    setPage(next);
    setSearch("");
    setSubFilter("all");
    setMobile(false);
    setError("");
  };
  const employeeOptions = list("employees").map((e) => ({
    value: e.id,
    label: e.name + " · " + e.nik,
  }));
  const competencyOptions = list("competencies").map((e) => ({
    value: e.id,
    label: e.code + " · " + e.name,
  }));
  const courseOptions = list("courses")
    .filter((e) => e.status === "published")
    .map((e) => ({ value: e.id, label: e.title }));
  const assessorOptions = list("employees")
    .filter((e) => ["admin", "hr", "manager", "assessor"].includes(e.role))
    .map((e) => ({ value: e.username, label: e.name }));
  const match = (r: Row) =>
    JSON.stringify(r).toLowerCase().includes(search.toLowerCase()) &&
    (!site ||
      (!r.site && !r.employee) ||
      r.site === site ||
      list("employees").find((e) => e.id === r.employee)?.site === site);
  const filtered = (key: string) => list(key).filter(match);
  const courseById = (id: number) => list("courses").find((c) => c.id === id);
  const ownEnrollments = list("enrollments").filter(
    (e) => e.employee === user?.id,
  );
  const startCourse = (c: Row, e?: Row) => {
    open({ kind: "learn", course: c, enrollment: e });
  };
  const woHasEmployee = (w: Row, empId: number) =>
    w.employee === empId ||
    (Array.isArray(w.employee_ids) && w.employee_ids.includes(empId));
  const woDisplayEmployees = (w: Row) =>
    Array.isArray(w.employee_names) && w.employee_names.length
      ? w.employee_names
      : w.employee_name
        ? [w.employee_name]
        : [];
  const woStatusSummary = (wos: Row[]) => {
    const counts: Record<string, number> = {};
    for (const w of wos) counts[w.status] = (counts[w.status] || 0) + 1;
    return Object.entries(counts).sort((a, b) => b[1] - a[1]);
  };
  const openEmployeeWOs = (emp: Row) => {
    const wos = list("workorders").filter((w) => woHasEmployee(w, emp.id));
    open({
      kind: "employeeWOs",
      title: `Work Order CMMS · ${emp.name} (${emp.nik})`,
      employee: emp,
      wos,
    });
  };
  const statCards: [string, any, React.ElementType, string][] = manager
    ? [
        ["Karyawan aktif", dash.counts?.employees, Users, "admin"],
        ["Pelatihan tersedia", dash.counts?.courses, GraduationCap, "catalog"],
        [
          "Asesmen menunggu",
          dash.counts?.pending_assessments,
          ClipboardCheck,
          "assessments",
        ],
        [
          "Pemetaan perlu ditinjau",
          dash.counts?.pending_mapping,
          Layers,
          "materials",
        ],
      ]
    : [
        ["Pelatihan aktif", dash.counts?.active_learning, BookOpen, "learning"],
        ["Pelatihan selesai", dash.counts?.completed_learning, Check, "learning"],
        [
          "Asesmen menunggu",
          dash.counts?.pending_assessments,
          ClipboardCheck,
          "assessments",
        ],
        [
          "Kompetensi terverifikasi",
          list("records").filter((r) => r.employee === user?.id && r.valid)
            .length,
          ShieldCheck,
          "competencies",
        ],
      ];
  const quickEmployee = (obj?: Row) =>
    open({
      kind: "form",
      title: obj ? "Ubah data karyawan" : "Tambah karyawan",
      endpoint: "employees/" + (obj ? obj.id + "/" : ""),
      method: obj ? "PATCH" : "POST",
      fields: [
        { name: "nik", label: "NIK", required: true, value: obj?.nik },
        {
          name: "name",
          label: "Nama lengkap",
          required: true,
          value: obj?.name,
        },
        {
          name: "position",
          label: "Jabatan",
          type: "select",
          required: true,
          value: obj?.position,
          options: [
            "Chief",
            "Deputy Chief",
            "Supervisor",
            "Leader",
            "Senior teknisi",
            "Teknisi",
            "Admin engineering",
            "Admin logistik",
            "Drafter",
          ].map((x) => ({ value: x, label: x })),
        },
        {
          name: "field",
          label: "Bidang",
          value: obj?.field || "HVAC",
          required: true,
        },
        {
          name: "site",
          label: "Lokasi penugasan",
          value: obj?.site || "Gedung A",
          required: true,
        },
        {
          name: "role",
          label: "Peran aplikasi",
          type: "select",
          value: obj?.role || "employee",
          options: ["employee", "manager", "assessor", "hr", "admin"].map(
            (x) => ({ value: x, label: x }),
          ),
        },
        {
          name: "manager",
          label: "Atasan langsung",
          type: "select",
          options: employeeOptions.filter((x) => x.value !== obj?.id),
          value: obj?.manager || "",
        },
        ...(!obj
          ? [
              { name: "login_name", label: "Username", required: true },
              {
                name: "password",
                label: "Kata sandi awal",
                type: "password",
                required: true,
                help: "Minimal 10 karakter. Gunakan kata sandi unik.",
              },
            ]
          : [
              {
                name: "password",
                label: "Atur kata sandi baru (opsional)",
                type: "password",
                required: false,
                help: "Kosongkan jika tidak mengubah kata sandi. Minimal 10 karakter bila diisi.",
              },
            ]),
        {
          name: "active",
          label: "Akun aktif",
          type: "checkbox",
          value: obj?.active ?? true,
        },
      ],
    });
  const uploadMaterial = () =>
    open({
      kind: "form",
      title: "Unggah materi pelatihan",
      endpoint: "materials/",
      multipart: true,
      fields: [
        { name: "title", label: "Judul materi", required: true },
        {
          name: "file",
          label: "Berkas materi",
          type: "file",
          help: "PDF, DOCX, PPTX, TXT atau MD, maksimal 20 MB. Dokumen pindai memerlukan OCR di luar versi ini.",
        },
        { name: "source_url", label: "URL sumber (opsional)", type: "url" },
        {
          name: "notes",
          label: "Isi teks atau konteks tambahan",
          type: "textarea",
          help: "Pemetaan awal menggunakan kata kunci lokal dan selalu memerlukan peninjauan.",
        },
      ],
    });
  const newPlan = () =>
    open({
      kind: "form",
      title: "Rencana pengembangan individu",
      endpoint: "plans/",
      fields: [
        {
          name: "employee",
          label: "Karyawan",
          type: "select",
          required: true,
          options: employeeOptions,
        },
        {
          name: "competency",
          label: "Kompetensi",
          type: "select",
          required: true,
          options: competencyOptions,
        },
        {
          name: "course",
          label: "Pelatihan pendukung",
          type: "select",
          options: courseOptions,
        },
        {
          name: "mentor",
          label: "Mentor",
          type: "select",
          options: employeeOptions,
        },
        { name: "due_date", label: "Tenggat", type: "date" },
        {
          name: "goal",
          label: "Sasaran dan bukti yang diharapkan",
          type: "textarea",
          required: true,
        },
      ],
    });
  const newAssessment = () =>
    open({
      kind: "form",
      title: "Jadwalkan asesmen praktik",
      endpoint: "assessments/",
      fields: [
        {
          name: "employee",
          label: "Karyawan",
          type: "select",
          options: employeeOptions,
          required: true,
        },
        {
          name: "competency",
          label: "Kompetensi",
          type: "select",
          options: competencyOptions,
          required: true,
        },
        {
          name: "assessor_username",
          label: "Asesor",
          type: "select",
          options: assessorOptions,
          required: true,
        },
        {
          name: "scheduled_date",
          label: "Tanggal asesmen",
          type: "date",
          required: true,
        },
        { name: "notes", label: "Rencana asesmen", type: "textarea" },
      ],
    });
  const assign = () =>
    open({
      kind: "form",
      title: "Tugaskan pelatihan",
      endpoint: "enrollments/",
      fields: [
        {
          name: "employee",
          label: "Karyawan",
          type: "select",
          options: employeeOptions,
          required: true,
        },
        {
          name: "course",
          label: "Pelatihan",
          type: "select",
          options: courseOptions,
          required: true,
        },
        { name: "due_date", label: "Tenggat", type: "date" },
      ],
    });
  const formSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const body: Row = {};
    for (const f of modal!.fields as Field[]) {
      if (f.type === "checkbox") body[f.name] = fd.has(f.name);
      else if (f.type === "multiselect")
        body[f.name] = fd.getAll(f.name).map(Number);
      else {
        const value = fd.get(f.name);
        if (value !== "" && value !== null)
          body[f.name] = f.type === "number" ? Number(value) : value;
        else if (f.type === "select") body[f.name] = null;
      }
    }
    if (body.assessor_username) {
      const emp = list("employees").find(
        (x) => x.username === body.assessor_username,
      );
      body.assessor = emp?.user_id;
      delete body.assessor_username;
    }
    if (modal!.endpoint === "courses/") {
      const title = body.lesson_title || "Materi utama";
      body.lessons = [
        {
          id: "1",
          title,
          body: body.content || "",
          url: body.lesson_url || "",
        },
      ];
      delete body.lesson_title;
      delete body.content;
      delete body.lesson_url;
      body.quiz = body.quiz_question
        ? [
            {
              id: "q1",
              question: body.quiz_question,
              options: [body.quiz_option_a || "", body.quiz_option_b || ""],
              answer: Number(body.quiz_answer ?? 0),
            },
          ]
        : [];
      for (const key of [
        "quiz_question",
        "quiz_option_a",
        "quiz_option_b",
        "quiz_answer",
      ])
        delete body[key];
    }
    if (modal!.endpoint === "standards/") {
      const existing = list("standards").find(
        (s) =>
          s.competency === Number(body.competency) &&
          s.position === body.position,
      );
      if (existing) {
        const ok = await run(() =>
          api("standards/" + existing.id + "/", "PATCH", {
            level: Number(body.level),
          }),
        );
        if (ok) setModal(null);
        return;
      }
    }
    for (const [key, value] of Array.from(fd.entries())) {
      if (value instanceof File && value.size === 0) fd.delete(key);
    }
    const payload = modal!.multipart ? fd : body;
    const ok = await run(() =>
      api(modal!.endpoint, modal!.method || "POST", payload),
    );
    if (ok) setModal(null);
  };

  function dashboardView() {
    const learning = (manager ? list("enrollments") : ownEnrollments).slice(
      0,
      3,
    );
    const next = ownEnrollments.find((e) => !e.completed_at);
    return (
      <>
        <div className="stats">
          {statCards.map(([label, value, Icon, target], i) => {
            const I = Icon;
            return (
              <button
                type="button"
                className="stat clickable"
                key={i}
                onClick={() => go(target)}
              >
                <div className="stat-icon">
                  <I size={24} />
                </div>
                <div>
                  <strong>{value ?? 0}</strong>
                  <span>{label}</span>
                </div>
              </button>
            );
          })}
        </div>
        <div className="grid2">
          <section className="card">
            <div className="card-head">
              <h2>{manager ? "Pembelajaran Tim" : "Lanjutkan Belajar"}</h2>
              <button className="btn ghost" onClick={() => go("learning")}>
                Lihat semua
              </button>
            </div>
            {!manager && next ? (
              <div className="hero-course">
                <span className="pill">Pelatihan ditugaskan</span>
                <h2 style={{ marginTop: 18, marginBottom: 10 }}>
                  {next.course_title}
                </h2>
                <p className="muted small">
                  Selesaikan materi, lalu ikuti kuis dan asesmen yang
                  ditugaskan.
                </p>
                <Progress value={next.progress} />
                <div className="meta">
                  <span>{next.progress}% materi dibaca</span>
                  <span>Tenggat: {next.due_date || "Belum ditetapkan"}</span>
                </div>
                <button
                  className="btn"
                  onClick={() => startCourse(courseById(next.course)!, next)}
                >
                  <Play size={17} />
                  Lanjutkan Belajar
                </button>
              </div>
            ) : learning.length ? (
              learning.map((e) => (
                <div className="learning-row" key={e.id}>
                  <div className="course-icon">
                    <BookOpen size={26} />
                  </div>
                  <div className="grow">
                    <strong>{e.course_title}</strong>
                    <div className="small muted">{e.employee_name}</div>
                    <Progress value={e.progress} />
                    <span className="tiny muted">
                      {e.progress}% materi dibaca
                    </span>
                  </div>
                  <Pill
                    value={e.completed_at ? "Selesai belajar" : "Dalam proses"}
                  />
                </div>
              ))
            ) : (
              <Empty text="Belum ada penugasan pelatihan." />
            )}
          </section>
          <section className="card">
            <h2>
              {manager ? "Pemetaan Materi Otomatis" : "Agenda Asesmen Saya"}
            </h2>
            {manager ? (
              <>
                <div className="dropzone">
                  <Upload size={34} />
                  <strong>Unggah materi pelatihan</strong>
                  <span className="small muted">PDF, PPTX, DOCX, TXT</span>
                  <br />
                  <button className="btn" onClick={uploadMaterial}>
                    <FolderUp size={16} />
                    Pilih Berkas
                  </button>
                </div>
                <p className="small muted">
                  Pencocokan kata kunci lokal menghasilkan usulan pemetaan.
                  Publikasi dilakukan setelah pengesahan HR.
                </p>
                <button
                  className="btn secondary"
                  onClick={() => go("materials")}
                >
                  Tinjau Materi
                </button>
              </>
            ) : (
              list("assessments")
                .filter(
                  (a) => a.employee === user?.id && a.status !== "approved",
                )
                .slice(0, 3)
                .map((a) => (
                  <div className="learning-row" key={a.id}>
                    <CalendarDays size={27} color="var(--color-primary)" />
                    <div className="grow">
                      <strong>
                        {a.competency_code} · {a.competency_name}
                      </strong>
                      <div className="meta">
                        {a.scheduled_date || "Jadwal belum ditetapkan"} ·{" "}
                        {a.assessor_name}
                      </div>
                      <Pill value={a.status} />
                    </div>
                    <button
                      className="btn secondary"
                      onClick={() => go("assessments")}
                    >
                      Detail
                    </button>
                  </div>
                ))
            )}
            {!manager && list("assessments").length === 0 && (
              <Empty text="Belum ada jadwal asesmen." />
            )}
          </section>
        </div>
        <div className="grid2">
          <section className="card">
            <h2>
              {manager
                ? "Kompetensi dan Kesiapan"
                : "Kompetensi Prioritas Saya"}
            </h2>
            <Table
              headers={["Kompetensi", "Target", "Status"]}
              rows={list("competencies")
                .filter((c) => (c.standards?.[user?.position] || 0) > 0)
                .slice(0, 5)
                .map((c) => {
                  const r = list("records").find(
                    (r) => r.employee === user?.id && r.competency === c.id,
                  );
                  return [
                    <span key={c.id}>
                      <strong>{c.code}</strong> · {c.name}
                    </span>,
                    "Level " + c.standards[user!.position],
                    r ? (
                      <Pill
                        value={
                          r.valid
                            ? "Level " + r.level + " terverifikasi"
                            : "Perlu asesmen ulang"
                        }
                      />
                    ) : (
                      <Pill value="Belum dinilai" />
                    ),
                  ];
                })}
            />
            <p className="tiny muted" style={{ marginTop: 18 }}>
              Status belum dinilai berarti bukti kompetensi belum diverifikasi.
            </p>
          </section>
          <section className="card">
            <h2>Akses Cepat</h2>
            <div className="row-gap">
              {manager ? (
                <button
                  className="btn secondary"
                  onClick={() => {
                    setAdminTab("employees");
                    go("admin");
                  }}
                >
                  <Users size={18} />
                  Data Karyawan
                </button>
              ) : (
                <button
                  className="btn secondary"
                  onClick={() => go("learning")}
                >
                  <BookOpen size={18} />
                  Pembelajaran Saya
                </button>
              )}
              <button
                className="btn secondary"
                onClick={() => go("competencies")}
              >
                <GraduationCap size={18} />
                Matriks Kompetensi
              </button>
              <button
                className="btn secondary"
                onClick={() => go("assessments")}
              >
                <ClipboardCheck size={18} />
                Jadwal Asesmen
              </button>
            </div>
            <div className="alert" style={{ marginTop: 22, marginBottom: 0 }}>
              Penyelesaian pelatihan dan pengesahan kompetensi dicatat terpisah.
            </div>
          </section>
        </div>
      </>
    );
  }

  function coursesView() {
    const enroll = page === "learning";
    const baseRows = enroll
      ? filtered("enrollments").filter(
          (e) => manager || e.employee === user?.id,
        )
      : filtered("courses");
    const categories = Array.from(
      new Set(list("courses").map((c) => c.category).filter(Boolean)),
    );
    const rows =
      !enroll && subFilter !== "all"
        ? baseRows.filter((c) => c.category === subFilter)
        : baseRows;
    return (
      <>
        {!enroll && categories.length > 1 && (
          <div className="filter-tabs" role="tablist" aria-label="Filter kategori">
            <button
              type="button"
              className={"filter-tab " + (subFilter === "all" ? "active" : "")}
              onClick={() => setSubFilter("all")}
            >
              Semua <span>{baseRows.length}</span>
            </button>
            {categories.map((cat) => (
              <button
                type="button"
                key={cat}
                className={"filter-tab " + (subFilter === cat ? "active" : "")}
                onClick={() => setSubFilter(cat)}
              >
                {cat}{" "}
                <span>
                  {baseRows.filter((c) => c.category === cat).length}
                </span>
              </button>
            ))}
          </div>
        )}
        <div className="filters">
          <span className="muted small">
            {rows.length} {enroll ? "penugasan" : "pelatihan"} tersedia sesuai
            hak akses
          </span>
          {manager && enroll && (
            <button className="btn" onClick={assign}>
              <Plus size={16} />
              Tugaskan Pelatihan
            </button>
          )}
          {admin && !enroll && (
            <button
              className="btn"
              onClick={() =>
                open({
                  kind: "form",
                  title: "Buat pelatihan",
                  endpoint: "courses/",
                  fields: [
                    { name: "title", label: "Judul pelatihan", required: true },
                    {
                      name: "category",
                      label: "Kategori",
                      value: "Teknis",
                      required: true,
                    },
                    {
                      name: "duration_minutes",
                      label: "Durasi (menit)",
                      type: "number",
                      value: 30,
                    },
                    {
                      name: "status",
                      label: "Status",
                      type: "select",
                      value: "draft",
                      options: [
                        { value: "draft", label: "Draf" },
                        { value: "published", label: "Terbit" },
                      ],
                    },
                    {
                      name: "description",
                      label: "Deskripsi",
                      type: "textarea",
                    },
                    {
                      name: "materials",
                      label: "Materi terbit terkait",
                      type: "multiselect",
                      options: list("materials")
                        .filter((m) => m.status === "published")
                        .map((m) => ({ value: m.id, label: m.title })),
                    },
                    {
                      name: "competencies",
                      label: "Kompetensi terkait",
                      type: "multiselect",
                      options: competencyOptions,
                    },
                    {
                      name: "lesson_title",
                      label: "Judul materi utama",
                      required: true,
                    },
                    {
                      name: "lesson_url",
                      label: "Tautan video/sumber opsional",
                      type: "url",
                    },
                    {
                      name: "content",
                      label: "Isi pembelajaran",
                      type: "textarea",
                      required: true,
                    },
                    {
                      name: "quiz_question",
                      label: "Pertanyaan kuis (opsional)",
                    },
                    { name: "quiz_option_a", label: "Pilihan jawaban A" },
                    { name: "quiz_option_b", label: "Pilihan jawaban B" },
                    {
                      name: "quiz_answer",
                      label: "Jawaban benar",
                      type: "select",
                      value: "0",
                      options: [
                        { value: "0", label: "A" },
                        { value: "1", label: "B" },
                      ],
                    },
                  ],
                })
              }
            >
              <Plus size={16} />
              Buat Pelatihan
            </button>
          )}
        </div>
        <div className="cards">
          {rows.map((row) => {
            const c = enroll ? courseById(row.course) : row;
            if (!c) return null;
            const e = enroll
              ? row
              : ownEnrollments.find((e) => e.course === c.id);
            return (
              <article className="card course-card" key={row.id}>
                <div className="course-top">
                  <div className="course-icon">
                    <BookOpen size={28} />
                  </div>
                  <Pill value={c.status} />
                </div>
                <h3>{c.title}</h3>
                <div className="meta">
                  <span>{c.category}</span>
                  <span>{c.duration_minutes} menit</span>
                  <span>{c.competency_codes?.join(", ")}</span>
                </div>
                <p className="muted">{c.description}</p>
                {enroll && (
                  <>
                    <div className="small muted">
                      Peserta: {row.employee_name}
                    </div>
                    <Progress value={row.progress} />
                    <div className="meta">
                      <span>{row.progress}% materi dibaca</span>
                      <span>Kuis: {row.quiz_score ?? "Belum diikuti"}</span>
                    </div>
                  </>
                )}
                <div className="actions">
                  {e && e.employee === user?.id ? (
                    <button className="btn" onClick={() => startCourse(c, e)}>
                      <Play size={16} />
                      {e.completed_at ? "Buka Kembali" : "Lanjutkan Belajar"}
                    </button>
                  ) : !e && c.status === "published" ? (
                    <button
                      className="btn"
                      onClick={() =>
                        run(
                          () =>
                            api("enrollments/", "POST", {
                              employee: user!.id,
                              course: c.id,
                            }),
                          "Berhasil mengikuti pelatihan.",
                        )
                      }
                      disabled={busy}
                    >
                      Ikuti Pelatihan
                    </button>
                  ) : (
                    <button
                      className="btn secondary"
                      onClick={() =>
                        open({
                          kind: "detail",
                          title: c.title,
                          body: c.description,
                        })
                      }
                    >
                      Lihat Detail
                    </button>
                  )}
                  {e?.completed_at && <Pill value="Selesai belajar" />}
                </div>
              </article>
            );
          })}
        </div>
        {!rows.length && <Empty />}
      </>
    );
  }

  function competenciesView() {
    const baseComps = filtered("competencies");
    const domains = Array.from(
      new Set(list("competencies").map((c) => c.domain).filter(Boolean)),
    );
    const comps =
      subFilter === "all"
        ? baseComps
        : baseComps.filter((c) => c.domain === subFilter);
    return (
      <>
        <div className="alert">
          Standar jabatan berasal dari rancangan SOM. Level 0 berarti tidak
          diwajibkan. Kompetensi aktual diperbarui hanya melalui asesmen praktik
          yang disahkan, dengan masa tinjau.
        </div>
        <div className="filters">
          <div className="filter-tabs" style={{ marginBottom: 0 }}>
            <button
              type="button"
              className={"filter-tab " + (subFilter === "all" ? "active" : "")}
              onClick={() => setSubFilter("all")}
            >
              Semua domain <span>{baseComps.length}</span>
            </button>
            {domains.map((d) => (
              <button
                type="button"
                key={d}
                className={"filter-tab " + (subFilter === d ? "active" : "")}
                onClick={() => setSubFilter(d)}
              >
                {d}{" "}
                <span>{baseComps.filter((c) => c.domain === d).length}</span>
              </button>
            ))}
          </div>
          {admin && (
            <button
              className="btn"
              onClick={() =>
                open({
                  kind: "form",
                  title: "Atur standar kompetensi jabatan",
                  endpoint: "standards/",
                  fields: [
                    {
                      name: "competency",
                      label: "Kompetensi",
                      type: "select",
                      required: true,
                      options: competencyOptions,
                    },
                    {
                      name: "position",
                      label: "Jabatan",
                      type: "select",
                      required: true,
                      options: [
                        "Chief",
                        "Deputy Chief",
                        "Supervisor",
                        "Leader",
                        "Senior teknisi",
                        "Teknisi",
                        "Admin engineering",
                        "Admin logistik",
                        "Drafter",
                      ].map((x) => ({ value: x, label: x })),
                    },
                    {
                      name: "level",
                      label: "Target level (0–4)",
                      type: "number",
                      required: true,
                      value: 3,
                    },
                  ],
                })
              }
            >
              Atur Standar Jabatan
            </button>
          )}
        </div>
        <div className="card">
          <Table
            headers={[
              "Kode dan kompetensi",
              "Domain",
              "Target jabatan saya",
              "Hasil asesmen saya",
              "Cakupan tim",
            ]}
            rows={comps.map((c) => {
              const r = list("records").find(
                (r) => r.employee === user?.id && r.competency === c.id,
              );
              return [
                <span key={c.id}>
                  <span className="code">{c.code}</span>{" "}
                  <strong>{c.name}</strong>
                </span>,
                <span className="pill gray" key="dom">
                  {c.domain}
                </span>,
                c.standards?.[user!.position]
                  ? "Level " + c.standards[user!.position]
                  : "Tidak diwajibkan",
                r ? (
                  <Pill
                    value={
                      r.valid
                        ? "Level " + r.level + " terverifikasi"
                        : "Perlu asesmen ulang"
                    }
                  />
                ) : (
                  <Pill value="Belum dinilai" />
                ),
                manager
                  ? list("records").filter(
                      (r) => r.competency === c.id && r.valid,
                    ).length + " terverifikasi"
                  : "Pribadi",
              ];
            })}
          />
        </div>
      </>
    );
  }

  function materialsView() {
    const baseMats = filtered("materials");
    const matTabs = [
      ["all", "Semua", baseMats],
      [
        "review",
        "Menunggu peninjauan",
        baseMats.filter((m) => m.status === "review"),
      ],
      [
        "candidate",
        "Kandidat katalog",
        baseMats.filter((m) => m.extraction_status === "candidate"),
      ],
      [
        "published",
        "Terbit",
        baseMats.filter((m) => m.status === "published"),
      ],
      [
        "draft",
        "Draf lainnya",
        baseMats.filter(
          (m) => m.status === "draft" && m.extraction_status !== "candidate",
        ),
      ],
    ] as [string, string, Row[]][];
    const mats = (matTabs.find(([k]) => k === subFilter) || matTabs[0])[2];
    return (
      <>
        <div className="alert alert-dismissible">
          <span>
            <strong>Metode pemetaan aktif:</strong>{" "}
            {dash.mapping_method ||
              "Kata kunci lokal; hasil perlu pengesahan."}{" "}
            Dokumen pindai dan video memerlukan teks atau transkrip. Materi dari
            katalog masih kandidat sampai ditinjau.
          </span>
          {admin && (
            <button
              type="button"
              className="btn secondary"
              onClick={() => {
                loadAiSettings().catch((e) => setError(e.message));
                setAdminTab("ai");
                go("admin");
              }}
            >
              <Settings size={16} />
              Pengaturan AI
            </button>
          )}
        </div>
        <div className="filters">
          <div className="filter-tabs" style={{ marginBottom: 0 }}>
            {matTabs.map(([k, label, arr]) => (
              <button
                type="button"
                key={k}
                className={"filter-tab " + (subFilter === k ? "active" : "")}
                onClick={() => setSubFilter(k)}
              >
                {label} <span>{arr.length}</span>
              </button>
            ))}
          </div>
          <button className="btn" onClick={uploadMaterial}>
            <Upload size={17} />
            Unggah Materi
          </button>
        </div>
        <div className="card">
          <Table
            headers={["Materi", "Status", "Usulan kompetensi", "Tindakan"]}
            rows={mats.map((m) => [
              <span key={m.id}>
                <strong>{m.title}</strong>
                <div className="small muted">
                  {m.file_name || "Referensi / materi teks"}
                </div>
                <div className="tiny muted">{m.extraction_note}</div>
              </span>,
              <Pill value={m.status} />,
              <div className="actions">
                {m.mappings?.map((x: Row) => (
                  <span
                    className={"pill " + (x.approved ? "" : "blue")}
                    key={x.id}
                  >
                    {x.code}
                    {x.score ? ` (${x.score})` : ""}
                    {x.approved ? " ✓" : ""}
                  </span>
                ))}
              </div>,
              <div className="actions">
                {admin && m.status !== "published" && (
                  <>
                    <button
                      className="btn secondary"
                      onClick={() => {
                        setSelectedCodes(
                          m.mappings?.map((x: Row) => x.code) || [],
                        );
                        setReviewSearch("");
                        open({
                          kind: "review",
                          title: "Tinjau Pemetaan",
                          material: m,
                        });
                      }}
                    >
                      Tinjau
                    </button>
                    <button
                      className="btn ghost"
                      disabled={busy}
                      onClick={() =>
                        run(
                          () => api("materials/" + m.id + "/reanalyze/", "POST", {}),
                          "Materi dianalisis ulang.",
                        )
                      }
                    >
                      <RefreshCw size={15} />
                      Analisis Ulang
                    </button>
                  </>
                )}
                {m.file_name && (
                  <a
                    className="btn ghost"
                    href={"/api/materials/" + m.id + "/download/"}
                  >
                    <Download size={16} />
                    Berkas
                  </a>
                )}
                {m.source_url && (
                  <a
                    className="btn ghost"
                    href={m.source_url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <ExternalLink size={15} />
                    Sumber
                  </a>
                )}
              </div>,
            ])}
          />
        </div>
      </>
    );
  }

  function assessmentsView() {
    const baseAss = filtered("assessments");
    const assTabs = [
      ["all", "Semua", baseAss],
      [
        "scheduled",
        "Terjadwal",
        baseAss.filter((a) => a.status === "scheduled"),
      ],
      [
        "submitted",
        "Bukti terkirim",
        baseAss.filter((a) => a.status === "submitted"),
      ],
      [
        "approved",
        "Disahkan",
        baseAss.filter((a) => a.status === "approved"),
      ],
    ] as [string, string, Row[]][];
    const asses = (assTabs.find(([k]) => k === subFilter) || assTabs[0])[2];
    return (
      <>
        <div className="filters">
          <div className="filter-tabs" style={{ marginBottom: 0 }}>
            {assTabs.map(([k, label, arr]) => (
              <button
                type="button"
                key={k}
                className={"filter-tab " + (subFilter === k ? "active" : "")}
                onClick={() => setSubFilter(k)}
              >
                {label} <span>{arr.length}</span>
              </button>
            ))}
          </div>
          {manager && (
            <button className="btn" onClick={newAssessment}>
              <Plus size={17} />
              Jadwalkan Asesmen
            </button>
          )}
        </div>
        <div className="card">
          <Table
            headers={[
              "Karyawan / kompetensi",
              "Jadwal dan asesor",
              "Status",
              "Hasil",
              "Tindakan",
            ]}
            rows={asses.map((a) => [
              <span key={a.id}>
                <strong>{a.employee_name}</strong>
                <br />
                {a.competency_code} · {a.competency_name}
              </span>,
              <span key="time">
                {a.scheduled_date || "Belum ditetapkan"}
                <br />
                <span className="muted">{a.assessor_name}</span>
              </span>,
              <Pill value={a.status} />,
              a.level ? "Level " + a.level : "Belum disahkan",
              <div className="actions">
                {a.employee === user!.id && a.status !== "approved" && (
                  <button
                    className="btn secondary"
                    onClick={() =>
                      open({
                        kind: "form",
                        title: "Kirim bukti asesmen",
                        endpoint: "assessments/" + a.id + "/evidence/",
                        multipart: true,
                        fields: [
                          {
                            name: "evidence",
                            label: "Uraian bukti dan referensi pekerjaan / WO",
                            type: "textarea",
                            required: true,
                            value: a.evidence,
                          },
                          {
                            name: "evidence_file",
                            label: "Berkas bukti opsional",
                            type: "file",
                          },
                        ],
                      })
                    }
                  >
                    Unggah Bukti
                  </button>
                )}
                {a.assessor === user!.user_id && a.status === "submitted" && (
                  <button
                    className="btn"
                    onClick={() =>
                      open({
                        kind: "approveAssessment",
                        title: "Penilaian Asesmen Praktik",
                        assessment: a,
                      })
                    }
                  >
                    Nilai Praktik
                  </button>
                )}
                <button
                  className="btn ghost"
                  onClick={() =>
                    open({
                      kind: "detail",
                      title: "Detail Asesmen",
                      body:
                        "Bukti: " +
                        (a.evidence || "Belum dikirim") +
                        "\n\nCatatan: " +
                        (a.notes || "Belum ada"),
                      download: a.has_evidence_file
                        ? "/api/assessments/" + a.id + "/download/"
                        : undefined,
                    })
                  }
                >
                  Detail
                </button>
              </div>,
            ])}
          />
        </div>
      </>
    );
  }

  function plansView() {
    return (
      <>
        {manager && (
          <button
            className="btn"
            style={{ marginBottom: 20 }}
            onClick={newPlan}
          >
            <Plus size={17} />
            Tambah Rencana
          </button>
        )}
        <div className="card">
          <Table
            headers={[
              "Karyawan",
              "Kompetensi / sasaran",
              "Tenggat",
              "Status",
              "Tindakan",
            ]}
            rows={filtered("plans").map((p) => [
              p.employee_name,
              <span key={p.id}>
                <strong>{p.competency_code}</strong>
                <br />
                {p.goal}
              </span>,
              p.due_date || "Belum ditetapkan",
              <Pill value={p.status} />,
              manager && p.status === "proposed" ? (
                <button
                  className="btn secondary"
                  disabled={busy}
                  onClick={() =>
                    run(
                      () => api("plans/" + p.id + "/approve/", "POST", {}),
                      "Rencana disahkan. Pelatihan pendukung ditugaskan bila tersedia.",
                    )
                  }
                >
                  Sahkan Rencana
                </button>
              ) : (
                "Pantau tindak lanjut"
              ),
            ])}
          />
        </div>
      </>
    );
  }

  function hseView() {
    return (
      <>
        <div className="alert">
          Skor dihitung dari observasi yang berlaku setelah validasi. Temuan
          kritis terbuka menahan pengesahan. Pelaporan insiden tidak dikurangi
          skornya. Kriteria versi awal ditetapkan per catatan oleh penilai.
        </div>
        {manager && (
          <button
            className="btn"
            style={{ marginBottom: 20 }}
            onClick={() =>
              open({
                kind: "form",
                title: "Catat observasi HSE",
                endpoint: "hse/",
                fields: [
                  {
                    name: "employee",
                    label: "Karyawan",
                    type: "select",
                    options: employeeOptions,
                    required: true,
                  },
                  {
                    name: "period",
                    label: "Periode (YYYY-MM)",
                    value: new Date().toISOString().slice(0, 7),
                    required: true,
                  },
                  {
                    name: "criterion",
                    label: "Kriteria sesuai jabatan",
                    required: true,
                  },
                  {
                    name: "compliant",
                    label: "Jumlah observasi patuh",
                    type: "number",
                    required: true,
                    value: 0,
                  },
                  {
                    name: "eligible",
                    label: "Jumlah observasi berlaku",
                    type: "number",
                    required: true,
                    value: 0,
                  },
                  {
                    name: "critical_open",
                    label: "Ada temuan kritis terbuka",
                    type: "checkbox",
                  },
                  {
                    name: "evidence",
                    label: "Bukti dan lingkup pengamatan",
                    type: "textarea",
                    required: true,
                  },
                ],
              })
            }
          >
            <Plus size={17} />
            Catat Observasi
          </button>
        )}
        <div className="card">
          <Table
            headers={[
              "Karyawan",
              "Periode / kriteria",
              "Observasi",
              "Skor",
              "Status",
              "Tindakan",
            ]}
            rows={filtered("hse").map((h) => [
              h.employee_name,
              <span key={h.id}>
                {h.period}
                <br />
                {h.criterion}
              </span>,
              h.compliant + " / " + h.eligible,
              h.score === null ? "Belum dapat dihitung" : h.score + "%",
              <Pill
                value={h.critical_open ? "Temuan kritis terbuka" : h.status}
              />,
              manager && h.status !== "validated" ? (
                <button
                  className="btn secondary"
                  disabled={busy}
                  onClick={() =>
                    run(() =>
                      api("hse/" + h.id + "/validate_record/", "POST", {}),
                    )
                  }
                >
                  Validasi
                </button>
              ) : (
                ""
              ),
            ])}
          />
        </div>
      </>
    );
  }

  function kpiView() {
    return (
      <>
        <div className="alert">
          Numerator dan denominator disimpan bersama bukti serta periode. Data
          kosong ditampilkan sebagai belum tersedia. Impor WO tidak langsung
          menetapkan skor KPI atau kompetensi.
        </div>
        {manager && (
          <button
            className="btn"
            style={{ marginBottom: 20 }}
            onClick={() =>
              open({
                kind: "form",
                title: "Input indikator kinerja",
                endpoint: "kpis/",
                fields: [
                  {
                    name: "employee",
                    label: "Karyawan",
                    type: "select",
                    options: employeeOptions,
                    required: true,
                  },
                  {
                    name: "period",
                    label: "Periode (YYYY-MM)",
                    value: new Date().toISOString().slice(0, 7),
                    required: true,
                  },
                  {
                    name: "indicator",
                    label: "Nama indikator",
                    required: true,
                  },
                  { name: "numerator", label: "Numerator", type: "number" },
                  { name: "denominator", label: "Denominator", type: "number" },
                  {
                    name: "target",
                    label: "Target rasio (0–1)",
                    type: "number",
                    value: 0.95,
                  },
                  {
                    name: "source",
                    label: "Sistem sumber",
                    value: "Manual terverifikasi",
                  },
                  {
                    name: "evidence",
                    label: "Bukti dan pengecualian",
                    type: "textarea",
                    required: true,
                  },
                ],
              })
            }
          >
            <Plus size={17} />
            Input Kinerja
          </button>
        )}
        <div className="card">
          <Table
            headers={[
              "Karyawan",
              "Periode / indikator",
              "Data sumber",
              "Realisasi",
              "Status",
              "Tindakan",
            ]}
            rows={filtered("kpis").map((k) => [
              k.employee_name,
              <span key={k.id}>
                {k.period}
                <br />
                {k.indicator}
              </span>,
              k.source +
                " · " +
                (k.numerator ?? "?") +
                " / " +
                (k.denominator ?? "?"),
              k.actual === null ? "Belum tersedia" : k.actual + "%",
              <Pill value={k.status} />,
              manager && k.status !== "validated" ? (
                <button
                  className="btn secondary"
                  disabled={busy}
                  onClick={() =>
                    run(() =>
                      api("kpis/" + k.id + "/validate_record/", "POST", {}),
                    )
                  }
                >
                  Validasi
                </button>
              ) : (
                ""
              ),
            ])}
          />
        </div>
      </>
    );
  }

  function reportsView() {
    return (
      <>
        <div className="card">
          <h2>Laporan pembelajaran</h2>
          <p className="muted">
            Ekspor mencakup peserta, pelatihan, tenggat, kemajuan materi, hasil
            kuis, dan waktu penyelesaian dalam lingkup akses akun.
          </p>
          <a className="btn" href="/api/reports/learning.csv">
            <Download size={17} />
            Unduh Laporan CSV
          </a>
        </div>
        <div className="card" style={{ marginTop: 22 }}>
          <h2>Rekap Work Order CMMS per Karyawan</h2>
          <Table
            headers={[
              "Karyawan / NIK",
              "Lokasi",
              "Total WO",
              "Rincian Status",
              "Tindakan",
            ]}
            rows={filtered("employees")
              .map((e) => ({
                emp: e,
                wos: filtered("workorders").filter((w) =>
                  woHasEmployee(w, e.id),
                ),
              }))
              .sort((a, b) => b.wos.length - a.wos.length)
              .map(({ emp, wos }) => [
                <span key={emp.id}>
                  <strong>{emp.name}</strong>
                  <br />
                  <span className="muted tiny">{emp.nik}</span>
                </span>,
                emp.site,
                <strong>{wos.length} WO</strong>,
                wos.length ? (
                  <div className="actions">
                    {woStatusSummary(wos).map(([st, cnt]) => (
                      <span className="pill gray" key={st}>
                        {st}: {cnt}
                      </span>
                    ))}
                  </div>
                ) : (
                  <span className="muted tiny">Belum ada WO</span>
                ),
                <button
                  type="button"
                  className="btn secondary"
                  disabled={!wos.length}
                  onClick={() => openEmployeeWOs(emp)}
                >
                  Lihat WO ({wos.length})
                </button>,
              ])}
          />
        </div>
        <div className="card" style={{ marginTop: 22 }}>
          <h2>Riwayat hasil kompetensi terverifikasi</h2>
          <Table
            headers={[
              "Karyawan",
              "Kompetensi",
              "Level",
              "Masa tinjau",
              "Status",
            ]}
            rows={filtered("records").map((r) => [
              r.employee_name,
              r.code + " · " + r.competency_name,
              r.level,
              r.valid_until,
              <Pill value={r.valid ? "Berlaku" : "Perlu asesmen ulang"} />,
            ])}
          />
        </div>
      </>
    );
  }

  function adminView() {
    return (
      <>
        <div className="lesson-tabs">
          {[
            ["employees", "Data Karyawan"],
            ["integration", "Integrasi CMMS"],
            ...(admin ? [["ai", "Pengaturan AI"], ["audit", "Jejak Audit"]] : []),
          ].map(([id, label]) => (
            <button
              className={adminTab === id ? "selected" : ""}
              key={id}
              onClick={async () => {
                setAdminTab(id);
                setAiTestResult("");
                setCmmsFeedback(null);
                if (id === "integration") {
                  try {
                    await loadCmmsSettings();
                  } catch (e: any) {
                    setError(e.message);
                  }
                }
                if (id === "ai") {
                  try {
                    await loadAiSettings();
                  } catch (e: any) {
                    setError(e.message);
                  }
                }
                if (id === "audit")
                  try {
                    const a = await api("audit/");
                    setData((d) => ({ ...d, audit: a }));
                  } catch (e: any) {
                    setError(e.message);
                  }
              }}
            >
              {label}
            </button>
          ))}
        </div>
        {adminTab === "employees" ? (
          <>
            {admin && (
              <div className="actions" style={{ marginBottom: 20 }}>
                <button className="btn" onClick={() => quickEmployee()}>
                  <Plus size={17} />
                  Tambah Karyawan
                </button>
                {cmmsConfig?.endpoint_url && cmmsConfig?.has_token && (
                  <button
                    className="btn secondary"
                    disabled={busy}
                    onClick={() =>
                      run(
                        () => api("employees/sync_cmms/", "POST", {}),
                        "Sinkronisasi karyawan dari CMMS selesai.",
                      )
                    }
                  >
                    <RefreshCw size={16} />
                    Sinkronkan Karyawan CMMS
                  </button>
                )}
              </div>
            )}
            <div className="card">
              <Table
                headers={[
                  "Nama / NIK",
                  "Jabatan / bidang",
                  "Lokasi / atasan",
                  "Peran",
                  "WO CMMS",
                  "Status",
                  "Tindakan",
                ]}
                rows={filtered("employees").map((e) => {
                  const empWOs = list("workorders").filter((w) =>
                    woHasEmployee(w, e.id),
                  );
                  return [
                    <span key={e.id}>
                      <strong>{e.name}</strong>
                      <br />
                      <span className="muted">
                        {e.nik} · {e.username}
                      </span>
                    </span>,
                    e.position + " / " + e.field,
                    <span key="site">
                      {e.site}
                      <br />
                      <span className="muted">
                        {e.manager_name || "Atasan belum ditetapkan"}
                      </span>
                    </span>,
                    e.role,
                    empWOs.length ? (
                      <button
                        type="button"
                        className="btn secondary"
                        onClick={() => openEmployeeWOs(e)}
                      >
                        {empWOs.length} WO
                      </button>
                    ) : (
                      <span className="muted small">0 WO</span>
                    ),
                    <Pill value={e.active ? "Aktif" : "Nonaktif"} />,
                    <div className="actions">
                    {admin && (
                      <button
                        className="btn secondary"
                        onClick={() => quickEmployee(e)}
                      >
                        Ubah
                      </button>
                    )}
                    <button
                      className="btn ghost"
                      onClick={async () => {
                        try {
                          const history = await api(
                            "employees/" + e.id + "/history/",
                          );
                          open({
                            kind: "history",
                            title: "Riwayat Penugasan · " + e.name,
                            history,
                          });
                        } catch (err: any) {
                          setError(err.message);
                        }
                      }}
                    >
                      Riwayat
                    </button>
                  </div>,
                  ];
                })}
              />
            </div>
          </>
        ) : adminTab === "integration" ? (
          <>
            <div className="card">
              <div className="card-head">
                <h2>Integrasi API CMMS</h2>
                <span
                  className={
                    "pill " +
                    (cmmsConfig?.endpoint_url &&
                    cmmsConfig?.has_token &&
                    cmmsForm.enabled
                      ? ""
                      : cmmsConfig?.endpoint_url && cmmsConfig?.has_token
                        ? "gray"
                        : "amber")
                  }
                >
                  {cmmsConfig?.endpoint_url &&
                  cmmsConfig?.has_token &&
                  cmmsForm.enabled
                    ? "API terhubung"
                    : cmmsConfig?.endpoint_url && cmmsConfig?.has_token
                      ? "API nonaktif"
                      : "API belum dikonfigurasi"}
                </span>
              </div>
              <p className="muted small">
                Sinkronkan Work Order secara idempoten dari endpoint{" "}
                <span className="code">GET /api/integrations/tera/work-orders</span>{" "}
                menggunakan <span className="code">source_system + external_id</span>{" "}
                dan pencocokan <span className="code">nrp</span> terhadap{" "}
                <span className="code">NIK</span> karyawan. Sinkronisasi tidak
                mengubah skor KPI atau kompetensi secara otomatis.
              </p>
              {admin ? (
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    setCmmsFeedback(null);
                    await run(async () => {
                      const res = await api("cmms-settings/", "PATCH", {
                        source_system: cmmsForm.source_system,
                        endpoint_url: cmmsForm.endpoint_url,
                        employees_endpoint_url: cmmsForm.employees_endpoint_url,
                        auth_type: cmmsForm.auth_type,
                        strict_site: cmmsForm.strict_site,
                        enabled: cmmsForm.enabled,
                        ...(cmmsForm.api_token.trim()
                          ? { api_token: cmmsForm.api_token.trim() }
                          : {}),
                      });
                      setCmmsConfig(res);
                      setCmmsForm((f) => ({ ...f, api_token: "" }));
                    }, "Konfigurasi API CMMS disimpan.");
                  }}
                >
                  <div className="form-grid">
                    <label className="field full">
                      <span>Endpoint URL Work Order CMMS</span>
                      <input
                        type="url"
                        value={cmmsForm.endpoint_url}
                        onChange={(e) =>
                          setCmmsForm((f) => ({
                            ...f,
                            endpoint_url: e.target.value,
                          }))
                        }
                        placeholder="https://domain-cmms/api/integrations/tera/work-orders"
                      />
                    </label>
                    <label className="field full">
                      <span>Endpoint URL Karyawan CMMS (opsional)</span>
                      <input
                        type="url"
                        value={cmmsForm.employees_endpoint_url}
                        onChange={(e) =>
                          setCmmsForm((f) => ({
                            ...f,
                            employees_endpoint_url: e.target.value,
                          }))
                        }
                        placeholder={
                          cmmsConfig?.derived_employees_endpoint_url ||
                          "https://domain-cmms/api/integrations/tera/employees"
                        }
                      />
                      <small className="muted">
                        Kosongkan untuk otomatis memakai path{" "}
                        <span className="code">
                          /api/integrations/tera/employees
                        </span>{" "}
                        dari URL Work Order di atas.
                      </small>
                    </label>
                    <label className="field">
                      <span>Metode Autentikasi</span>
                      <select
                        value={cmmsForm.auth_type}
                        onChange={(e) =>
                          setCmmsForm((f) => ({
                            ...f,
                            auth_type: e.target.value,
                          }))
                        }
                      >
                        <option value="bearer">
                          Authorization: Bearer &lt;token&gt;
                        </option>
                        <option value="x-api-key">
                          X-API-Key: &lt;token&gt;
                        </option>
                      </select>
                    </label>
                    <label className="field">
                      <span>Nama Sistem Sumber</span>
                      <input
                        value={cmmsForm.source_system}
                        onChange={(e) =>
                          setCmmsForm((f) => ({
                            ...f,
                            source_system: e.target.value,
                          }))
                        }
                        placeholder="CMMS"
                      />
                    </label>
                    <label className="field full">
                      <span>Token Sinkronisasi (TERA_SYNC_TOKEN)</span>
                      <div className="input-wrap">
                        <input
                          type={showCmmsToken ? "text" : "password"}
                          value={cmmsForm.api_token}
                          onChange={(e) =>
                            setCmmsForm((f) => ({
                              ...f,
                              api_token: e.target.value,
                            }))
                          }
                          placeholder={
                            cmmsConfig?.has_token
                              ? `Tersimpan (${cmmsConfig.token_masked}) — isi untuk mengganti`
                              : "Masukkan TERA_SYNC_TOKEN dari CMMS"
                          }
                          autoComplete="off"
                        />
                        <button
                          type="button"
                          className="input-toggle"
                          aria-label={
                            showCmmsToken
                              ? "Sembunyikan token"
                              : "Lihat token"
                          }
                          onClick={() => setShowCmmsToken((v) => !v)}
                        >
                          {showCmmsToken ? (
                            <EyeOff size={17} />
                          ) : (
                            <Eye size={17} />
                          )}
                        </button>
                      </div>
                    </label>
                    <label
                      className="check-row full"
                      style={{ borderBottom: 0, paddingLeft: 0 }}
                    >
                      <input
                        type="checkbox"
                        checked={cmmsForm.strict_site}
                        onChange={(e) =>
                          setCmmsForm((f) => ({
                            ...f,
                            strict_site: e.target.checked,
                          }))
                        }
                      />
                      <span>
                        <strong>Validasi kesesuaian lokasi (site)</strong>
                        <br />
                        <span className="muted tiny">
                          Lewati WO jika lokasi dari CMMS berbeda dengan lokasi
                          penugasan karyawan di TERA.
                        </span>
                      </span>
                    </label>
                    <label
                      className="check-row full"
                      style={{ borderBottom: 0, paddingLeft: 0 }}
                    >
                      <input
                        type="checkbox"
                        checked={cmmsForm.enabled}
                        onChange={(e) =>
                          setCmmsForm((f) => ({
                            ...f,
                            enabled: e.target.checked,
                          }))
                        }
                      />
                      <span>
                        <strong>Aktifkan koneksi API CMMS</strong>
                      </span>
                    </label>
                  </div>
                  {cmmsConfig?.last_sync_at && (
                    <div className="tiny muted" style={{ marginTop: 10 }}>
                      Sinkronisasi terakhir:{" "}
                      {new Date(cmmsConfig.last_sync_at).toLocaleString(
                        "id-ID",
                      )}{" "}
                      · {cmmsConfig.last_sync_status}
                    </div>
                  )}
                  {cmmsFeedback && (
                    <div
                      className={
                        "alert" +
                        (cmmsFeedback.kind === "error" ? " error" : "")
                      }
                      style={{ marginTop: 14 }}
                    >
                      {cmmsFeedback.kind === "error" ? (
                        <span>
                          <strong>Gagal:</strong> {cmmsFeedback.message}
                        </span>
                      ) : cmmsFeedback.kind === "test" ? (
                        <span>
                          <strong>Koneksi CMMS berhasil:</strong> sistem{" "}
                          <span className="code">
                            {cmmsFeedback.source_system}
                          </span>
                          , total tersedia{" "}
                          <strong>{cmmsFeedback.total}</strong> Work Order.
                        </span>
                      ) : cmmsFeedback.kind === "employees" ? (
                        <div>
                          <strong>Hasil Sinkronisasi Karyawan:</strong> ditarik{" "}
                          {cmmsFeedback.fetched} karyawan ({cmmsFeedback.created}{" "}
                          baru, {cmmsFeedback.updated} diperbarui,{" "}
                          {cmmsFeedback.skipped} dilewati).
                          {cmmsFeedback.errors?.length > 0 && (
                            <ul style={{ margin: "8px 0 0 18px", padding: 0 }}>
                              {cmmsFeedback.errors.map(
                                (err: string, idx: number) => (
                                  <li key={idx}>{err}</li>
                                ),
                              )}
                            </ul>
                          )}
                        </div>
                      ) : (
                        <div>
                          <strong>Hasil Sinkronisasi:</strong> ditarik{" "}
                          {cmmsFeedback.fetched} WO ({cmmsFeedback.created}{" "}
                          baru, {cmmsFeedback.updated} diperbarui,{" "}
                          {cmmsFeedback.skipped} dilewati).
                          {cmmsFeedback.errors?.length > 0 && (
                            <ul style={{ margin: "8px 0 0 18px", padding: 0 }}>
                              {cmmsFeedback.errors.map(
                                (err: string, idx: number) => (
                                  <li key={idx}>{err}</li>
                                ),
                              )}
                            </ul>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                  <div className="actions" style={{ marginTop: 18 }}>
                    <button className="btn" type="submit" disabled={busy}>
                      <Check size={16} />
                      Simpan Konfigurasi
                    </button>
                    <button
                      type="button"
                      className="btn secondary"
                      disabled={busy}
                      onClick={async () => {
                        setBusy(true);
                        setError("");
                        setCmmsFeedback(null);
                        try {
                          const res = await api("cmms-settings/test/", "POST", {
                            endpoint_url: cmmsForm.endpoint_url,
                            auth_type: cmmsForm.auth_type,
                            ...(cmmsForm.api_token.trim()
                              ? { api_token: cmmsForm.api_token.trim() }
                              : {}),
                          });
                          setCmmsFeedback({ kind: "test", ...res });
                          notify("Koneksi ke API CMMS berhasil.");
                        } catch (err: any) {
                          setCmmsFeedback({
                            kind: "error",
                            message: err.message,
                          });
                          setError(err.message);
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Uji Koneksi API
                    </button>
                    <button
                      type="button"
                      className="btn secondary"
                      disabled={
                        busy ||
                        !cmmsConfig?.endpoint_url ||
                        !cmmsConfig?.has_token ||
                        !cmmsConfig?.enabled
                      }
                      onClick={async () => {
                        setCmmsFeedback(null);
                        setBusy(true);
                        setError("");
                        try {
                          const res = await api(
                            "employees/sync_cmms/",
                            "POST",
                            {},
                          );
                          setCmmsFeedback({ kind: "employees", ...res });
                          await reload();
                          notify("Sinkronisasi karyawan CMMS selesai.");
                        } catch (err: any) {
                          setCmmsFeedback({
                            kind: "error",
                            message: err.message,
                          });
                          setError(err.message);
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      <Users size={15} />
                      Sinkronkan Karyawan
                    </button>
                    <button
                      type="button"
                      className="btn secondary"
                      disabled={
                        busy ||
                        !cmmsConfig?.endpoint_url ||
                        !cmmsConfig?.has_token ||
                        !cmmsConfig?.enabled
                      }
                      onClick={async () => {
                        setCmmsFeedback(null);
                        setBusy(true);
                        setError("");
                        try {
                          const res = await api(
                            "workorders/sync_api/",
                            "POST",
                            { full_sync: false },
                          );
                          setCmmsFeedback({ kind: "sync", ...res });
                          await Promise.all([reload(), loadCmmsSettings()]);
                          notify("Sinkronisasi API CMMS selesai.");
                        } catch (err: any) {
                          setCmmsFeedback({
                            kind: "error",
                            message: err.message,
                          });
                          setError(err.message);
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      <RefreshCw size={15} />
                      Sinkronkan Sekarang
                    </button>
                    <button
                      type="button"
                      className="btn ghost"
                      disabled={
                        busy ||
                        !cmmsConfig?.endpoint_url ||
                        !cmmsConfig?.has_token ||
                        !cmmsConfig?.enabled
                      }
                      onClick={async () => {
                        setCmmsFeedback(null);
                        setBusy(true);
                        setError("");
                        try {
                          const res = await api(
                            "workorders/sync_api/",
                            "POST",
                            { full_sync: true },
                          );
                          setCmmsFeedback({ kind: "sync", ...res });
                          await Promise.all([reload(), loadCmmsSettings()]);
                          notify("Sinkronisasi penuh API CMMS selesai.");
                        } catch (err: any) {
                          setCmmsFeedback({
                            kind: "error",
                            message: err.message,
                          });
                          setError(err.message);
                        } finally {
                          setBusy(false);
                        }
                      }}
                    >
                      Sinkronisasi Penuh
                    </button>
                    {cmmsConfig?.has_token && (
                      <button
                        type="button"
                        className="btn ghost"
                        disabled={busy}
                        onClick={async () => {
                          setCmmsFeedback(null);
                          await run(async () => {
                            const res = await api("cmms-settings/", "PATCH", {
                              clear_token: true,
                            });
                            setCmmsConfig(res);
                            setCmmsForm((f) => ({ ...f, api_token: "" }));
                          }, "Token CMMS dihapus.");
                        }}
                      >
                        Hapus Token
                      </button>
                    )}
                  </div>
                </form>
              ) : (
                <div className="alert">
                  Pengaturan API CMMS dikelola oleh administrator atau HR.
                </div>
              )}
            </div>
            <div className="card" style={{ marginTop: 22 }}>
              <div className="card-head">
                <h2>Impor CSV Manual</h2>
                <span className="pill gray">Alternatif offline</span>
              </div>
              <p className="muted small">
                Kunci unik: sistem sumber + ID WO. NIK harus terdaftar dan
                lokasi harus sesuai penugasan. Impor ulang memperbarui catatan
                yang sama.
              </p>
              <div className="actions">
                <a className="btn secondary" href="/template_cmms.csv" download>
                  <Download size={17} />
                  Template CSV
                </a>
                {admin && (
                  <button
                    className="btn"
                    onClick={() =>
                      open({ kind: "csv", title: "Impor Work Order CMMS" })
                    }
                  >
                    <Upload size={17} />
                    Impor CSV
                  </button>
                )}
              </div>
            </div>
            <div className="card" style={{ marginTop: 22 }}>
              {(() => {
                const baseWOs = filtered("workorders");
                const woStatuses = Array.from(
                  new Set(baseWOs.map((w) => w.status).filter(Boolean)),
                ).sort();
                const empMatchedWOs =
                  woEmpFilter === "all"
                    ? baseWOs
                    : baseWOs.filter((w) =>
                        woHasEmployee(w, Number(woEmpFilter)),
                      );
                const visibleWOs =
                  woStatusFilter === "all"
                    ? empMatchedWOs
                    : empMatchedWOs.filter((w) => w.status === woStatusFilter);
                const summary = woStatusSummary(visibleWOs);
                return (
                  <>
                    <div className="card-head">
                      <h2>Catatan pekerjaan dari CMMS</h2>
                      <span className="pill blue">
                        Total: {visibleWOs.length} WO
                      </span>
                    </div>
                    <div className="filters">
                      <select
                        aria-label="Filter karyawan WO"
                        value={woEmpFilter}
                        onChange={(e) => setWoEmpFilter(e.target.value)}
                        style={{ maxWidth: 280 }}
                      >
                        <option value="all">
                          Semua karyawan ({baseWOs.length} WO)
                        </option>
                        {list("employees")
                          .map((emp) => ({
                            emp,
                            cnt: baseWOs.filter((w) =>
                              woHasEmployee(w, emp.id),
                            ).length,
                          }))
                          .filter((x) => x.cnt > 0)
                          .sort((a, b) => b.cnt - a.cnt)
                          .map(({ emp, cnt }) => (
                            <option key={emp.id} value={String(emp.id)}>
                              {emp.name} · {emp.nik} ({cnt} WO)
                            </option>
                          ))}
                      </select>
                      <select
                        aria-label="Filter status WO"
                        value={woStatusFilter}
                        onChange={(e) => setWoStatusFilter(e.target.value)}
                        style={{ maxWidth: 220 }}
                      >
                        <option value="all">Semua status</option>
                        {woStatuses.map((st) => (
                          <option key={st} value={st}>
                            {st} (
                            {
                              empMatchedWOs.filter((w) => w.status === st)
                                .length
                            }
                            )
                          </option>
                        ))}
                      </select>
                      {summary.length > 0 && (
                        <div className="actions">
                          {summary.map(([st, cnt]) => (
                            <span className="pill gray" key={st}>
                              {st}: {cnt}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                    <Table
                      headers={[
                        "ID WO",
                        "Teknisi terlibat",
                        "Lokasi",
                        "Aset / pekerjaan",
                        "Status",
                        "Tenggat",
                      ]}
                      rows={visibleWOs.map((w) => {
                        const namesList = woDisplayEmployees(w);
                        return [
                          <span key={w.id} className="code">
                            {w.external_id}
                          </span>,
                          <div className="actions" key="emps">
                            {namesList.map((nm: string, idx: number) => (
                              <span
                                className={
                                  "pill " + (idx === 0 ? "blue" : "gray")
                                }
                                key={nm + idx}
                              >
                                {nm}
                              </span>
                            ))}
                          </div>,
                          w.site,
                          (w.asset ? w.asset + " · " : "") + w.title,
                          <Pill key="st" value={w.status} />,
                          w.due_date || "-",
                        ];
                      })}
                    />
                  </>
                );
              })()}
            </div>
          </>
        ) : adminTab === "ai" ? (
          <div className="card">
            <div className="card-head">
              <h2>Pengaturan AI Pemetaan Materi</h2>
              <span
                className={
                  "pill " +
                  (aiConfig?.has_api_key && aiForm.enabled
                    ? ""
                    : aiConfig?.has_api_key
                      ? "gray"
                      : "amber")
                }
              >
                {aiConfig?.has_api_key && aiForm.enabled
                  ? `Aktif · ${aiForm.model}`
                  : aiConfig?.has_api_key
                    ? "Nonaktif"
                    : "API Key belum diisi"}
              </span>
            </div>
            <p className="muted small">
              TERA menggunakan endpoint kompatibel OpenAI dari{" "}
              <strong>Sumopod</strong> dengan model default{" "}
              <span className="code">gpt-6-luna</span> untuk menganalisis dan
              mengusulkan pemetaan materi ke kompetensi. Hasil AI tetap
              memerlukan pengesahan pengelola sebelum materi diterbitkan.
            </p>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                setAiTestResult("");
                await run(async () => {
                  const res = await api("ai-settings/", "PATCH", {
                    provider: aiForm.provider,
                    base_url: aiForm.base_url,
                    model: aiForm.model,
                    enabled: aiForm.enabled,
                    ...(aiForm.api_key.trim()
                      ? { api_key: aiForm.api_key.trim() }
                      : {}),
                  });
                  setAiConfig(res);
                  setAiForm((f) => ({ ...f, api_key: "" }));
                }, "Pengaturan AI Sumopod berhasil disimpan.");
              }}
            >
              <div className="form-grid">
                <label className="field">
                  <span>Provider</span>
                  <select
                    value={aiForm.provider}
                    onChange={(e) =>
                      setAiForm((f) => ({ ...f, provider: e.target.value }))
                    }
                  >
                    <option value="sumopod">
                      Sumopod AI (OpenAI-compatible)
                    </option>
                  </select>
                </label>
                <label className="field">
                  <span>Model AI</span>
                  <input
                    value={aiForm.model}
                    onChange={(e) =>
                      setAiForm((f) => ({ ...f, model: e.target.value }))
                    }
                    placeholder="gpt-6-luna"
                    required
                  />
                </label>
                <label className="field full">
                  <span>API Base URL</span>
                  <input
                    type="url"
                    value={aiForm.base_url}
                    onChange={(e) =>
                      setAiForm((f) => ({ ...f, base_url: e.target.value }))
                    }
                    placeholder="https://ai.sumopod.com/v1"
                    required
                  />
                </label>
                <label className="field full">
                  <span>API Key Sumopod</span>
                  <div className="input-wrap">
                    <input
                      type={showAiKey ? "text" : "password"}
                      value={aiForm.api_key}
                      onChange={(e) =>
                        setAiForm((f) => ({ ...f, api_key: e.target.value }))
                      }
                      placeholder={
                        aiConfig?.has_api_key
                          ? `Tersimpan (${aiConfig.api_key_masked}) — isi untuk mengganti`
                          : "Masukkan API Key Sumopod Anda (sk-...)"
                      }
                      autoComplete="off"
                    />
                    <button
                      type="button"
                      className="input-toggle"
                      aria-label={
                        showAiKey
                          ? "Sembunyikan API Key"
                          : "Lihat API Key"
                      }
                      onClick={() => setShowAiKey((v) => !v)}
                    >
                      {showAiKey ? <EyeOff size={17} /> : <Eye size={17} />}
                    </button>
                  </div>
                  <small className="muted">
                    API Key disimpan di server dan tidak dikirim kembali secara
                    utuh ke browser.
                  </small>
                </label>
                <label
                  className="check-row full"
                  style={{ borderBottom: 0, paddingLeft: 0 }}
                >
                  <input
                    type="checkbox"
                    checked={aiForm.enabled}
                    onChange={(e) =>
                      setAiForm((f) => ({ ...f, enabled: e.target.checked }))
                    }
                  />
                  <span>
                    <strong>Aktifkan pemetaan materi otomatis dengan AI</strong>
                    <br />
                    <span className="muted tiny">
                      Jika dimatikan atau API Key kosong, sistem otomatis
                      menggunakan pencocokan kata kunci lokal.
                    </span>
                  </span>
                </label>
              </div>
              {aiTestResult && (
                <div className="alert" style={{ marginTop: 14 }}>
                  <strong>Hasil Uji Koneksi:</strong> {aiTestResult}
                </div>
              )}
              <div className="actions" style={{ marginTop: 20 }}>
                <button className="btn" type="submit" disabled={busy}>
                  <Check size={16} />
                  {busy ? "Menyimpan..." : "Simpan Pengaturan"}
                </button>
                <button
                  type="button"
                  className="btn secondary"
                  disabled={busy}
                  onClick={async () => {
                    setBusy(true);
                    setError("");
                    setAiTestResult("");
                    try {
                      const res = await api("ai-settings/test/", "POST", {
                        base_url: aiForm.base_url,
                        model: aiForm.model,
                        ...(aiForm.api_key.trim()
                          ? { api_key: aiForm.api_key.trim() }
                          : {}),
                      });
                      setAiTestResult(
                        `Terhubung ke ${res.model}. Balasan: "${res.reply}"`,
                      );
                      notify("Koneksi AI Sumopod berhasil.");
                    } catch (err: any) {
                      setError(err.message);
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Uji Koneksi AI
                </button>
                {aiConfig?.has_api_key && (
                  <button
                    type="button"
                    className="btn ghost"
                    disabled={busy}
                    onClick={async () => {
                      setAiTestResult("");
                      await run(async () => {
                        const res = await api("ai-settings/", "PATCH", {
                          clear_api_key: true,
                        });
                        setAiConfig(res);
                        setAiForm((f) => ({ ...f, api_key: "" }));
                      }, "API Key berhasil dihapus.");
                    }}
                  >
                    Hapus API Key
                  </button>
                )}
              </div>
            </form>
          </div>
        ) : (
          <div className="card">
            <Table
              headers={["Waktu", "Pengguna", "Tindakan", "Objek"]}
              rows={filtered("audit").map((a) => [
                new Date(a.created_at).toLocaleString("id-ID"),
                a.actor_name,
                a.action,
                a.object_type + " #" + a.object_id,
              ])}
            />
          </div>
        )}
      </>
    );
  }

  function learnModal() {
    const c = modal!.course as Row;
    const current =
      list("enrollments").find((e) => e.id === modal!.enrollment?.id) ||
      modal!.enrollment;
    const lesson = c.lessons?.[lessonIndex];
    const lessonDone =
      lesson && current?.completed_lessons?.includes(String(lesson.id));
    return (
      <>
        <div className="split-title" style={{ justifyContent: "space-between" }}>
          <span className="muted small">{c.title}</span>
          {current && (
            <span className="pill">
              {current.progress}% selesai · Modul {lessonIndex + 1}/
              {c.lessons.length}
            </span>
          )}
        </div>
        {current && <Progress value={current.progress} />}
        <div className="lesson-tabs">
          {c.lessons.map((l: Row, i: number) => (
            <button
              type="button"
              className={lessonIndex === i ? "selected" : ""}
              key={l.id}
              onClick={() => setLessonIndex(i)}
            >
              {current?.completed_lessons?.includes(String(l.id)) ? "✓ " : ""}
              {l.title}
            </button>
          ))}
        </div>
        {lesson && (
          <>
            <h3>{lesson.title}</h3>
            <div className="reading">{lesson.body}</div>
            <div className="actions">
              {lesson.url && (
                <a
                  className="btn secondary"
                  href={lesson.url}
                  target="_blank"
                  rel="noreferrer"
                >
                  <ExternalLink size={16} />
                  Buka Sumber Pembelajaran
                </a>
              )}
              <button
                type="button"
                className={lessonDone ? "btn secondary" : "btn"}
                disabled={busy || !current || !!lessonDone}
                onClick={() =>
                  run(
                    () =>
                      api("enrollments/" + current.id + "/lesson/", "POST", {
                        lesson_id: String(lesson.id),
                      }),
                    "Materi ditandai sudah dibaca.",
                  )
                }
              >
                <Check size={17} />
                {lessonDone ? "Sudah Dibaca" : "Tandai Sudah Dibaca"}
              </button>
            </div>
          </>
        )}
        {c.materials?.length > 0 && (
          <div style={{ marginTop: 22 }}>
            <h3>Berkas Pelatihan</h3>
            <div className="actions">
              {c.materials.map((id: number) => {
                const m = list("materials").find((x) => x.id === id);
                return m?.file_name ? (
                  <a
                    className="btn secondary"
                    key={id}
                    href={"/api/materials/" + id + "/download/"}
                  >
                    <Download size={16} />
                    {m.title}
                  </a>
                ) : m?.source_url ? (
                  <a
                    className="btn secondary"
                    key={id}
                    href={m.source_url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <Link2 size={16} />
                    {m.title}
                  </a>
                ) : null;
              })}
            </div>
          </div>
        )}
        {c.quiz_questions.length > 0 && (
          <div style={{ marginTop: 28 }}>
            <h2>Kuis Pengetahuan</h2>
            {c.quiz_questions.map((q: Row) => (
              <div className="quiz-item" key={q.id}>
                <strong className="small">{q.question}</strong>
                {q.options.map((o: string, i: number) => (
                  <label
                    className={
                      "quiz-option " + (answers[q.id] === i ? "selected" : "")
                    }
                    key={i}
                  >
                    <input
                      type="radio"
                      name={q.id}
                      checked={answers[q.id] === i}
                      onChange={() => setAnswers((a) => ({ ...a, [q.id]: i }))}
                    />
                    {o}
                  </label>
                ))}
              </div>
            ))}
            <button
              className="btn"
              disabled={
                busy ||
                !current ||
                Object.keys(answers).length !== c.quiz_questions.length
              }
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  const r = await api(
                    "enrollments/" + current.id + "/quiz/",
                    "POST",
                    { answers },
                  );
                  setQuizResult(r);
                  await reload();
                } catch (e: any) {
                  setError(e.message);
                } finally {
                  setBusy(false);
                }
              }}
            >
              Kirim Jawaban
            </button>
            {quizResult && (
              <div className="alert" style={{ marginTop: 18 }}>
                Nilai: <strong>{quizResult.score}</strong> ·{" "}
                {quizResult.passed
                  ? "Lulus kuis"
                  : "Silakan pelajari kembali materi."}
                <br />
                {quizResult.note}
              </div>
            )}
          </div>
        )}
      </>
    );
  }

  function modalContent() {
    if (!modal) return null;
    if (modal.kind === "form")
      return (
        <form onSubmit={formSubmit}>
          <div className="form-grid">
            {modal.fields.map((f: Field) => (
              <FieldInput key={f.name} f={f} />
            ))}
          </div>
          <div className="modal-footer">
            <button
              type="button"
              className="btn secondary"
              onClick={() => setModal(null)}
            >
              Batal
            </button>
            <button className="btn" disabled={busy}>
              {busy ? "Menyimpan..." : "Simpan"}
            </button>
          </div>
        </form>
      );
    if (modal.kind === "detail")
      return (
        <>
          <div className="reading">{modal.body}</div>
          {modal.download && (
            <a href={modal.download} className="btn secondary">
              <Download size={17} />
              Unduh Bukti
            </a>
          )}
        </>
      );
    if (modal.kind === "history") {
      const entries = (modal.history || []) as Row[];
      return entries.length ? (
        <div>
          {entries.map((h, i) => {
            const before = h.data?.before || {};
            const after = h.data?.after || {};
            const labels: Record<string, string> = {
              position: "Jabatan",
              site: "Lokasi",
              field: "Bidang",
              manager_id: "ID Atasan",
            };
            const changes = Object.keys(labels).filter(
              (k) => before[k] !== after[k],
            );
            return (
              <div className="history-item" key={i}>
                <strong>
                  {new Date(h.changed_at).toLocaleString("id-ID")}
                </strong>
                {changes.length ? (
                  changes.map((k) => (
                    <div key={k} className="muted">
                      {labels[k]}: {String(before[k] ?? "-")} →{" "}
                      <strong>{String(after[k] ?? "-")}</strong>
                    </div>
                  ))
                ) : (
                  <div className="muted">Perubahan data penugasan</div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <Empty text="Belum ada perubahan penugasan." />
      );
    }
    if (modal.kind === "employeeWOs") {
      const wos = (modal.wos || []) as Row[];
      const summary = woStatusSummary(wos);
      return (
        <>
          <div className="alert">
            <strong>{modal.employee?.name}</strong> (NIK:{" "}
            <span className="code">{modal.employee?.nik}</span> ·{" "}
            {modal.employee?.site}) mengerjakan total{" "}
            <strong>{wos.length} Work Order</strong>.
            {summary.length > 0 && (
              <div className="actions" style={{ marginTop: 10 }}>
                {summary.map(([st, cnt]) => (
                  <span className="pill gray" key={st}>
                    {st}: {cnt}
                  </span>
                ))}
              </div>
            )}
          </div>
          <Table
            headers={[
              "ID WO",
              "Lokasi",
              "Aset / Pekerjaan",
              "Tim",
              "Status",
              "Tenggat",
            ]}
            rows={wos.map((w) => [
              <span key={w.id} className="code">
                {w.external_id}
              </span>,
              w.site,
              (w.asset ? w.asset + " · " : "") + w.title,
              woDisplayEmployees(w).join(", "),
              <Pill key="st" value={w.status} />,
              w.due_date || "-",
            ])}
          />
        </>
      );
    }
    if (modal.kind === "learn") return learnModal();
    if (modal.kind === "csv")
      return (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            if (
              await run(
                () => api("workorders/import_csv/", "POST", f),
                "Impor CMMS selesai.",
              )
            )
              setModal(null);
          }}
        >
          <p className="small muted">
            Gunakan template resmi. Seluruh impor dibatalkan jika ada baris
            tidak valid.
          </p>
          <label className="field">
            Berkas CSV
            <input name="file" type="file" accept=".csv" required />
          </label>
          <div className="modal-footer">
            <button className="btn" disabled={busy}>
              Impor Data
            </button>
          </div>
        </form>
      );
    if (modal.kind === "review") {
      const m = modal.material;
      return (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            if (
              await run(
                () =>
                  api("materials/" + m.id + "/review/", "POST", {
                    codes: selectedCodes,
                    note: f.get("note"),
                  }),
                "Pemetaan disahkan dan materi diterbitkan.",
              )
            )
              setModal(null);
          }}
        >
          <h3>{m.title}</h3>
          <p className="small muted">{m.extraction_note}</p>
          {m.mappings?.map((x: Row) => (
            <div className="alert" key={x.id}>
              <strong>
                {x.code} · {x.name}
              </strong>
              <br />
              Nilai kecocokan kata: {x.score}
              <br />
              {x.evidence}
            </div>
          ))}
          <label className="field">
            Cari kompetensi
            <input
              value={reviewSearch}
              onChange={(e) => setReviewSearch(e.target.value)}
              placeholder="Kode atau nama kompetensi"
            />
          </label>
          <div style={{ maxHeight: 260, overflowY: "auto", margin: "15px 0" }}>
            {list("competencies")
              .filter((c) =>
                (c.code + " " + c.name)
                  .toLowerCase()
                  .includes(reviewSearch.toLowerCase()),
              )
              .map((c) => (
                <label className="check-row" key={c.id}>
                  <input
                    type="checkbox"
                    checked={selectedCodes.includes(c.code)}
                    onChange={(e) =>
                      setSelectedCodes((codes) =>
                        e.target.checked
                          ? [...codes, c.code]
                          : codes.filter((x) => x !== c.code),
                      )
                    }
                  />
                  <span>
                    <strong>{c.code}</strong> · {c.name}
                  </span>
                </label>
              ))}
          </div>
          <FieldInput
            f={{
              name: "note",
              label: "Dasar pengesahan dan batas cakupan materi",
              type: "textarea",
              required: true,
            }}
          />
          <div className="modal-footer">
            <button className="btn" disabled={busy || !selectedCodes.length}>
              <Check size={17} />
              Sahkan dan Terbitkan
            </button>
          </div>
        </form>
      );
    }
    if (modal.kind === "approveAssessment") {
      const vals = ["knowledge", "practice", "safety"]
        .map((k) => rubricDraft[k])
        .filter((v) => typeof v === "number" && v >= 1);
      const previewLevel = vals.length === 3 ? Math.min(...vals) : null;
      return (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const rubric = Object.fromEntries(
              ["knowledge", "practice", "safety"].map((k) => [
                k,
                Number(f.get(k)),
              ]),
            );
            if (
              await run(
                () =>
                  api(
                    "assessments/" + modal.assessment.id + "/approve/",
                    "POST",
                    { rubric, notes: f.get("notes") },
                  ),
                "Asesmen disahkan dan kompetensi diperbarui.",
              )
            )
              setModal(null);
          }}
        >
          <div className="alert">
            Rubrik pilot menggunakan nilai terendah dari tiga dimensi sebagai
            level akhir. Definisi level, rubrik, dan masa tinjau 365 hari harus
            disahkan perusahaan sebelum produksi.
          </div>
          <div className="reading">{modal.assessment.evidence}</div>
          <div className="form-grid">
            {[
              ["knowledge", "Pengetahuan"],
              ["practice", "Demonstrasi praktik"],
              ["safety", "Penerapan keselamatan"],
            ].map(([name, label]) => (
              <label className="field" key={name}>
                <span>{label} *</span>
                <select
                  name={name}
                  required
                  value={rubricDraft[name] ?? ""}
                  onChange={(e) =>
                    setRubricDraft((d) => ({
                      ...d,
                      [name]: Number(e.target.value),
                    }))
                  }
                >
                  <option value="">Pilih...</option>
                  {[1, 2, 3, 4].map((n) => (
                    <option key={n} value={n}>
                      Level {n}
                    </option>
                  ))}
                </select>
              </label>
            ))}
            <FieldInput
              f={{
                name: "notes",
                label: "Pertimbangan dan catatan asesor",
                type: "textarea",
                required: true,
              }}
            />
          </div>
          {previewLevel !== null && (
            <div className="rubric-preview">
              <span>Perkiraan level akhir (nilai terendah)</span>
              <strong>Level {previewLevel}</strong>
            </div>
          )}
          <div className="modal-footer">
            <button className="btn" disabled={busy}>
              Sahkan Kompetensi
            </button>
          </div>
        </form>
      );
    }
    return null;
  }

  if (boot)
    return (
      <div className="loading" style={{ minHeight: "100vh", justifyContent: "center" }}>
        <div className="spinner" aria-hidden="true" />
        <span>Memuat TERA...</span>
      </div>
    );
  if (!user)
    return (
      <div className="login-wrap">
        <section className="login-intro">
          <div>
            <Brand />
            <h1>
              Belajar terarah.
              <br />
              Kompetensi teruji.
            </h1>
            <p>
              Satu ruang untuk pembelajaran, pengembangan kompetensi, dan
              kesiapan kerja karyawan.
            </p>
            <div className="login-highlights">
              <div className="login-highlight">
                <BookOpen size={18} />
                <span>
                  Materi pelatihan terkurasi dengan pelacakan kemajuan belajar
                  dan kuis pengetahuan.
                </span>
              </div>
              <div className="login-highlight">
                <Award size={18} />
                <span>
                  Asesmen praktik berbasis bukti dan rubrik terpisah dari
                  penyelesaian kelas.
                </span>
              </div>
              <div className="login-highlight">
                <ShieldCheck size={18} />
                <span>
                  Pemantauan standar SOM, observasi HSE, dan indikator kinerja
                  dalam satu sistem.
                </span>
              </div>
            </div>
          </div>
          <div className="actions small" style={{ marginTop: 32, color: "#94a3b8" }}>
            <ShieldCheck size={18} color="#818cf8" /> Tekind Employee Readiness
            &amp; Advancement
          </div>
        </section>
        <section className="login-panel">
          <form className="login-box" onSubmit={loginSubmit}>
            <div className="placeholder-icon" style={{ marginBottom: 20 }}>
              <LockKeyhole size={22} />
            </div>
            <h1>Selamat datang</h1>
            <p className="muted small" style={{ marginBottom: 22 }}>
              Masuk menggunakan akun yang disiapkan pengelola TERA.
            </p>
            {error && (
              <div className="alert error" role="alert">
                {error}
              </div>
            )}
            <label className="field">
              Username
              <input
                name="username"
                autoComplete="username"
                placeholder="Contoh: admin, manager, karyawan"
                required
                autoFocus
              />
            </label>
            <label className="field">
              Kata sandi
              <div className="input-wrap">
                <input
                  name="password"
                  type={showPass ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Masukkan kata sandi"
                  required
                />
                <button
                  type="button"
                  className="input-toggle"
                  aria-label={
                    showPass ? "Sembunyikan kata sandi" : "Lihat kata sandi"
                  }
                  onClick={() => setShowPass((v) => !v)}
                >
                  {showPass ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </label>
            <button className="btn" disabled={busy}>
              {busy ? "Memeriksa akun..." : "Masuk ke TERA"}
              {!busy && <ArrowRight size={16} />}
            </button>
            <p className="tiny muted" style={{ marginTop: 18, marginBottom: 0 }}>
              Akun awal dan kata sandi tersedia pada hasil penyiapan lokal.
              Hubungi administrator untuk memperoleh akses.
            </p>
          </form>
        </section>
      </div>
    );
  const navKeys = Object.keys(names).filter((k) =>
    manager
      ? true
      : user.role === "assessor"
        ? !["materials", "admin", "reports"].includes(k)
        : !["materials", "reports", "admin"].includes(k),
  );
  const pageTitle =
    page === "dashboard"
      ? manager
        ? "Beranda Pengelola"
        : "Selamat datang, " + user.name.split(" ")[0]
      : !manager &&
          ["competencies", "assessments", "hse", "kpis"].includes(page)
        ? names[page] + " Saya"
        : names[page];
  return (
    <div className="shell">
      {mobile && (
        <div
          className="sidebar-backdrop"
          aria-hidden="true"
          onClick={() => setMobile(false)}
        />
      )}
      <aside className={"sidebar " + (mobile ? "open" : "")}>
        <Brand />
        <nav aria-label="Menu utama">
          {navKeys.map((k) => {
            const I = icons[k];
            return (
              <button
                key={k}
                className={"nav-item " + (page === k ? "active" : "")}
                aria-current={page === k ? "page" : undefined}
                onClick={() => go(k)}
              >
                <I size={20} />
                {!manager &&
                ["competencies", "assessments", "hse", "kpis"].includes(k)
                  ? names[k] + " Saya"
                  : names[k]}
              </button>
            );
          })}
        </nav>
        <div className="sidebar-bottom">
          <img
            className="jaya-logo"
            src="/jaya.png"
            alt="Jaya Teknik Indonesia"
          />
          <div className="profile">
            <div className="avatar">
              {user.name
                .split(" ")
                .map((x: string) => x[0])
                .slice(0, 2)
                .join("")}
            </div>
            <div className="grow">
              <strong className="small">{user.name}</strong>
              <small>{user.position}</small>
            </div>
            <button className="logout" aria-label="Keluar" onClick={signout}>
              <LogOut size={19} />
            </button>
          </div>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <button
            className="mobile-toggle"
            aria-label="Buka menu"
            onClick={() => setMobile(!mobile)}
          >
            <Menu size={22} />
          </button>
          <label className="top-search">
            <Search size={18} color="var(--color-text-muted)" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Cari pelatihan, kompetensi, atau data..."
              aria-label="Cari data pada halaman"
            />
            {search && (
              <button
                type="button"
                className="search-clear"
                aria-label="Hapus pencarian"
                onClick={() => setSearch("")}
              >
                <X size={13} />
              </button>
            )}
          </label>
          <div className="top-end">
            {manager && (
              <select
                className="location"
                value={site}
                onChange={(e) => setSite(e.target.value)}
                aria-label="Filter lokasi"
              >
                <option value="">Semua lokasi</option>
                {Array.from(new Set(list("employees").map((e) => e.site))).map(
                  (s) => (
                    <option key={s}>{s}</option>
                  ),
                )}
              </select>
            )}
            {admin && (
              <button
                className="btn ghost"
                aria-label="Pengaturan AI"
                title="Pengaturan AI"
                onClick={() => {
                  loadAiSettings().catch((e) => setError(e.message));
                  setAdminTab("ai");
                  go("admin");
                }}
              >
                <Settings size={19} />
              </button>
            )}
            <button
              className="btn ghost notif-btn"
              aria-label="Lihat tugas asesmen"
              onClick={() => go("assessments")}
            >
              <Bell size={20} />
              {(dash.counts?.pending_assessments || 0) > 0 && (
                <span className="notif-badge">
                  {dash.counts.pending_assessments}
                </span>
              )}
            </button>
            <button
              className="user-chip"
              aria-label="Ganti kata sandi"
              onClick={() =>
                open({
                  kind: "form",
                  title: "Ganti Kata Sandi",
                  endpoint: "auth/password/",
                  fields: [
                    {
                      name: "old_password",
                      label: "Kata sandi lama",
                      type: "password",
                      required: true,
                    },
                    {
                      name: "new_password",
                      label: "Kata sandi baru",
                      type: "password",
                      required: true,
                      help: "Minimal 10 karakter, berbeda dari data akun.",
                    },
                  ],
                })
              }
            >
              <span className="avatar">
                {user.name
                  .split(" ")
                  .map((x: string) => x[0])
                  .slice(0, 2)
                  .join("")}
              </span>
              <span className="user-chip-meta">
                <strong>{user.name.split(" ")[0]}</strong>
                <span>{user.role}</span>
              </span>
              <KeyRound
                size={14}
                color="var(--color-text-muted)"
                style={{ marginLeft: 2 }}
              />
            </button>
          </div>
        </header>
        <div className="content">
          <div className="page-head">
            <div>
              <h1>{pageTitle}</h1>
              <div className="muted small">
                {page === "dashboard"
                  ? manager
                    ? "Pantau pembelajaran dan pengembangan kompetensi tim."
                    : user.position +
                      " · " +
                      user.site +
                      " · Atasan: " +
                      (user.manager_name || "Belum ditetapkan")
                  : "Kelola " +
                    names[page].toLowerCase() +
                    " sesuai lingkup kewenangan akun."}
              </div>
            </div>
            <div className="actions">
              <span className="pill gray">Pilot v0.1 · data demonstrasi</span>
              <button
                className="btn secondary"
                disabled={busy}
                aria-label="Perbarui data"
                onClick={() => run(async () => {}, "Data sudah diperbarui.")}
              >
                <RefreshCw size={16} />
                Perbarui
              </button>
              {manager && page === "dashboard" && (
                <button className="btn" onClick={uploadMaterial}>
                  <Upload size={17} />
                  Unggah Materi
                </button>
              )}
            </div>
          </div>
          {error && !modal && (
            <div className="alert error alert-dismissible" role="alert">
              <span>{error}</span>
              <button
                className="btn ghost"
                onClick={() => setError("")}
                aria-label="Tutup pesan"
              >
                <X size={16} />
              </button>
            </div>
          )}
          {!dash.counts ? (
            <div className="loading">
              <div className="spinner" aria-hidden="true" />
              <span>Memuat data...</span>
            </div>
          ) : page === "dashboard" ? (
            dashboardView()
          ) : page === "learning" || page === "catalog" ? (
            coursesView()
          ) : page === "competencies" ? (
            competenciesView()
          ) : page === "materials" ? (
            materialsView()
          ) : page === "plans" ? (
            plansView()
          ) : page === "assessments" ? (
            assessmentsView()
          ) : page === "hse" ? (
            hseView()
          ) : page === "kpis" ? (
            kpiView()
          ) : page === "reports" ? (
            reportsView()
          ) : (
            adminView()
          )}
          <footer className="footer-note">
            TERA · Tekind Employee Readiness &amp; Advancement · Kompetensi dan
            kewenangan kerja dikelola terpisah.
          </footer>
        </div>
      </main>
      {modal && (
        <div
          className="modal-backdrop"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget && !busy) setModal(null);
          }}
        >
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="modal-title"
          >
            <div className="modal-head">
              <h2 id="modal-title">{modal.title || "Pembelajaran"}</h2>
              <button
                className="btn ghost"
                disabled={busy}
                aria-label="Tutup dialog"
                onClick={() => setModal(null)}
              >
                <X size={21} />
              </button>
            </div>
            {error && (
              <div className="alert error" role="alert">
                {error}
              </div>
            )}
            {modalContent()}
          </section>
        </div>
      )}
      {toast && (
        <div className="toast" role="status" aria-live="polite">
          <CheckCircle2 size={18} color="var(--color-success)" />
          <span>{toast}</span>
        </div>
      )}
    </div>
  );
}
