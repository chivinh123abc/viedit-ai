import { useEffect, useMemo, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import {
  Activity,
  ArrowDownToLine,
  ArrowUpDown,
  BookOpen,
  CalendarDays,
  ChartNoAxesCombined,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  FlaskConical,
  LayoutDashboard,
  RotateCcw,
  Search,
  SlidersHorizontal,
  UsersRound,
  X,
  UserRound,
  Scale,
  Timer,
  MousePointerClick,
  NotebookPen,
  ChevronDown,
} from "lucide-react"
import "@fontsource-variable/inter"
import "./style.css"
import { attrs, localAllocation, post, snapshot, students } from "./logic.ts"
import type { Cohort, Mode, Outcome, Policy, Reasons, Student, Attr } from "./logic.ts"
import { Research, type Summary } from "./Research.tsx"

const weeks = [4, 8, 12, 16]
const num = (x: number) => x.toLocaleString("vi-VN")
const pc = (x: number, d = 1) => (100 * x).toFixed(d).replace(".", ",") + "%"
const base: Policy = { mode: "unconstrained", budget: 20, attr: "imd_band", alpha: 0.5 }
const modes: Record<Mode, string> = {
  unconstrained: "Ưu tiên nguy cơ cao",
  demographic_parity: "Theo quy mô nhóm",
  equal_opportunity: "Theo nguy cơ của nhóm",
}
const options = Object.entries(attrs)
const pages = [
  ["Cố vấn", LayoutDashboard],
  ["Nghiên cứu", ChartNoAxesCombined],
  ["Mô phỏng", FlaskConical],
] as const

function Week({ week, set }: { week: number; set: (x: number) => void }) {
  return (
    <div className="segment">
      {weeks.map((w) => (
        <button
          className={w === week ? "current" : ""}
          key={w}
          aria-pressed={week === w}
          onClick={() => set(w)}
        >
          Tuần {w}
        </button>
      ))}
    </div>
  )
}
function Select({
  value,
  change,
  items,
  label,
  icon,
}: {
  value: string
  change: (s: string) => void
  items: string[][]
  label: string
  icon?: React.ReactNode
}) {
  return (
    <label className="select">
      {icon}
      <select aria-label={label} value={value} onChange={(e) => change(e.target.value)}>
        {items.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
      <ChevronDown size={15} />
    </label>
  )
}
function Slider({
  title,
  value,
  min = 0,
  max,
  step = 1,
  set,
  unit = "",
  disabled = false,
}: {
  title: string
  value: number
  min?: number
  max: number
  step?: number
  set: (n: number) => void
  unit?: string
  disabled?: boolean
}) {
  return (
    <label className={"slider " + (disabled ? "muted" : "")}>
      <span>
        {title}
        <b>
          {value.toLocaleString("vi-VN")}
          {unit}
        </b>
      </span>
      <input
        aria-label={title}
        type="range"
        min={min}
        max={max}
        step={step}
        disabled={disabled}
        value={value}
        style={{
          background:
            "linear-gradient(to right, var(--primary) " +
            (100 * (value - min)) / (max - min) +
            "%, #e0e7ec 0%)",
        }}
        onChange={(e) => set(+e.target.value)}
      />
      <small>
        <span>
          {min}
          {unit}
        </span>
        <span>
          {max}
          {unit}
        </span>
      </small>
    </label>
  )
}
function Dialog({
  close,
  title,
  children,
}: {
  close: () => void
  title: string
  children: React.ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current!
    d.showModal()
    return () => d.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="sheet">
        <div className="row border-b border-slate-200 pb-5">
          <h2>{title}</h2>
          <button className="icon" onClick={close} aria-label="Đóng">
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
function Effects({ values, labels }: { values: Reasons; labels: Summary["labels"] }) {
  const limit = Math.max(0.001, ...values.map((v) => Math.abs(v[1])))
  return (
    <>
      <h3 className="mt-6">5 yếu tố ảnh hưởng lớn nhất</h3>
      <div className="legend">
        <i /> Tăng nguy cơ <i /> Giảm nguy cơ
      </div>
      {values.map(([k, v]) => (
        <div key={k} className="effect">
          <div className="row">
            {labels[k]}
            <b style={{ color: v > 0 ? "#c44732" : "var(--primary)" }}>
              {v > 0 ? "+" : ""}
              {v.toFixed(3)}
            </b>
          </div>
          <div className="axis">
            <i
              style={{
                background: v > 0 ? "#ea795e" : "#109f89",
                width: (Math.abs(v) * 50) / limit + "%",
                left: v > 0 ? "50%" : "auto",
                right: v > 0 ? "auto" : "50%",
              }}
            />
          </div>
        </div>
      ))}
      <p className="hint">
        SHAP đo đóng góp vào log-odds của dự đoán. Các yếu tố có thể liên quan với nhau và không chứng
        minh quan hệ nhân quả.
      </p>
    </>
  )
}
function StudentView({ s, labels, close }: { s: Student; labels: Summary["labels"]; close: () => void }) {
  const advice =
    s.submitted < s.due
      ? "Hỏi về khó khăn khi nộp bài và cùng lập kế hoạch cho hạn nộp tiếp theo."
      : s.clicks === 0
        ? "Liên hệ để kiểm tra khả năng truy cập học liệu và thống nhất lịch học gần nhất."
        : "Trao đổi về bài làm gần nhất, xác định phần kiến thức cần hỗ trợ và hẹn ngày theo dõi."
  return (
    <Dialog close={close} title="Hồ sơ tư vấn">
      <div className="flex gap-3 items-center mt-6">
        <span className="avatar">
          <UserRound />
        </span>
        <div>
          <h2>{s.id}</h2>
          <p>
            {s.modules.join(" · ")} · {s.cluster}
          </p>
        </div>
      </div>
      <div className="result row">
        <div>
          <b>Nguy cơ dự đoán</b>
          <p>Môn {s.module} · CatBoost</p>
        </div>
        <strong>{pc(s.score)}</strong>
      </div>
      <div className="facts">
        {[
          [MousePointerClick, s.clicks, "Lượt nhấp 14 ngày"],
          [NotebookPen, s.submitted + "/" + s.due, "Bài đã nộp"],
          [Timer, s.days, "Ngày vắng"],
        ].map(([Icon, v, label]) => {
          const I = Icon as typeof Timer
          return (
            <div key={String(label)}>
              <I size={17} />
              <b>{String(v)}</b>
              <small>{String(label)}</small>
            </div>
          )
        })}
      </div>
      <Effects values={s.reasons} labels={labels} />
      <div className="note">
        <h3>Gợi ý cho cố vấn</h3>
        {advice}
      </div>
      <p className="hint">
        Khi học nhiều môn, hồ sơ hiển thị môn có điểm nguy cơ cao nhất trong bộ lọc. Mã sinh viên đã được
        thay thế.
      </p>
    </Dialog>
  )
}
function Gauge({ value, color }: { value: number; color: string }) {
  return (
    <svg width="58" height="58" viewBox="0 0 64 64" aria-hidden="true">
      <circle cx="32" cy="32" r="25" stroke={color} strokeOpacity=".13" fill="none" strokeWidth="7" />
      <circle
        cx="32"
        cy="32"
        r="25"
        stroke={color}
        fill="none"
        strokeWidth="7"
        strokeLinecap="round"
        strokeDasharray={157.08 * value + " 158"}
        transform="rotate(-90 32 32)"
      />
      <circle cx="32" cy="32" r="5" fill={color} opacity=".7" />
    </svg>
  )
}
function Stats({ out, total, budget }: { out: Outcome; total: number; budget: number }) {
  const hits = Math.round(out.precision * out.ids.length)
  return (
    <div className="stats">
      <div className="primary stat">
        <div>
          <h3>Sinh viên ưu tiên</h3>
          <strong>{num(out.ids.length)}</strong>
          <p>
            {budget}% trong {num(total)} sinh viên
          </p>
        </div>
        <UsersRound size={26} />
      </div>
      <div className="stat">
        <div>
          <h3>Precision@K</h3>
          <strong>{pc(out.precision)}</strong>
          <p>{num(hits)} cảnh báo đúng</p>
        </div>
        <Gauge value={out.precision} color="#079980" />
      </div>
      <div className="stat">
        <div>
          <h3>Recall@K</h3>
          <strong>{pc(out.recall)}</strong>
          <p>Tỷ lệ phát hiện ca nguy cơ</p>
        </div>
        <Gauge value={out.recall} color="#5275c9" />
      </div>
      <div className="stat">
        <div>
          <h3>Chênh lệch nhóm</h3>
          <strong>{pc(out.tpr)}</strong>
          <p>TPR Gap · DP Gap {pc(out.dp)}</p>
        </div>
        <Scale size={23} />
      </div>
    </div>
  )
}
function Distribution({ rows, chosen }: { rows: Student[]; chosen: Set<string> }) {
  const bins = Array.from({ length: 20 }, () => ({ all: 0, selected: 0 }))
  for (const s of rows) {
    const b = bins[Math.min(19, Math.floor(s.score * 20))]
    b.all++
    if (chosen.has(s.id)) b.selected++
  }
  const max = Math.max(1, ...bins.map((b) => b.all))
  return (
    <div className="card pad distribution">
      <h3>Phân bố nguy cơ</h3>
      <div className="hist">
        {bins.map((b, i) => (
          <div
            key={i}
            title={
              i * 5 + "–" + (i + 1) * 5 + "% · " + b.all + " sinh viên, " + b.selected + " được chọn"
            }
            style={{ height: (100 * b.all) / max + "%" }}
          >
            <i style={{ height: (100 * b.selected) / Math.max(b.all, 1) + "%" }} />
          </div>
        ))}
      </div>
      <div className="row hint">
        <span>0%</span>
        <span>50%</span>
        <span>100%</span>
      </div>
      <div className="legend">
        <i /> Được chọn <i /> Còn lại
      </div>
    </div>
  )
}
function csv(rows: Student[]) {
  const body = rows.map((r) =>
    [r.id, r.modules.join(" / "), (100 * r.score).toFixed(2), r.cluster, r.clicks].join(","),
  )
  const link = document.createElement("a")
  link.href = URL.createObjectURL(
    new Blob(["\uFEFFMã thay thế,Môn,Nguy cơ (%),Cụm,Lượt nhấp 14 ngày\r\n" + body.join("\r\n")], {
      type: "text/csv;charset=utf-8",
    }),
  )
  link.download = "EduSignal-uu-tien.csv"
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
function Roster({ list, open }: { list: Student[]; open: (s: Student) => void }) {
  const [query, search] = useState(""),
    [page, go] = useState(0),
    [key, sort] = useState<"score" | "id" | "clicks" | "module">("score"),
    [dir, direction] = useState(-1)
  const filtered = list.filter((s) =>
    (s.id + " " + s.modules.join(" ")).toLowerCase().includes(query.toLowerCase().trim()),
  )
  filtered.sort((a, b) => (a[key] === b[key] ? 0 : dir * (a[key] < b[key] ? -1 : 1)))
  const idx = Math.min(page, Math.max(0, Math.ceil(filtered.length / 10) - 1))
  function heading(k: typeof key, title: string) {
    return (
      <th>
        <button
          onClick={() => {
            sort(k)
            direction(k === key ? -dir : k === "id" || k === "module" ? 1 : -1)
            go(0)
          }}
        >
          {title}
          {key === k ? dir === 1 ? " ↑" : " ↓" : <ArrowUpDown size={12} />}
        </button>
      </th>
    )
  }
  return (
    <div className="card roster">
      <div className="row rosterHead">
        <h2>
          Danh sách ưu tiên <span className="pill">{num(filtered.length)}</span>
        </h2>
        <label className="search">
          <Search size={16} />
          <input
            type="search"
            placeholder="Tìm mã sinh viên, môn…"
            aria-label="Tìm sinh viên"
            value={query}
            onChange={(e) => {
              search(e.target.value)
              go(0)
            }}
          />
        </label>
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              {heading("id", "Sinh viên")}
              {heading("module", "Môn học")}
              {heading("score", "Nguy cơ")}
              <th>Hành vi học tập</th>
              {heading("clicks", "Nhấp 14 ngày")}
              <th />
            </tr>
          </thead>
          <tbody>
            {filtered.slice(idx * 10, idx * 10 + 10).map((s) => (
              <tr key={s.id} onClick={() => open(s)}>
                <td>
                  <button className="student">
                    <span className="avatar">
                      <UserRound size={16} />
                    </span>
                    {s.id}
                  </button>
                </td>
                <td title={s.modules.join(", ")}>
                  {s.module}
                  {s.modules.length > 1 && " +" + (s.modules.length - 1)}
                </td>
                <td>
                  <div className={"risk " + (s.score >= 0.8 ? "high" : s.score >= 0.5 ? "mid" : "low")}>
                    <b>{pc(s.score)}</b>
                    <i>
                      <span style={{ width: 100 * s.score + "%" }} />
                    </i>
                  </div>
                </td>
                <td>
                  <span
                    className={
                      "behavior b" +
                      (s.cluster.startsWith("Ít")
                        ? 0
                        : s.cluster.includes("vừa")
                          ? 1
                          : s.cluster.includes("cao")
                            ? 2
                            : 3)
                    }
                  >
                    {s.cluster}
                  </span>
                </td>
                <td>{num(s.clicks)}</td>
                <td>
                  <ChevronRight size={16} color="#85949e" />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!filtered.length && <p className="p-10 text-center">Không tìm thấy sinh viên phù hợp.</p>}
      <div className="row paging">
        <p>
          {filtered.length ? idx * 10 + 1 : 0}–{Math.min(filtered.length, idx * 10 + 10)} /{" "}
          {num(filtered.length)} sinh viên
        </p>
        <div className="flex gap-2 items-center">
          <button className="icon" aria-label="Trang trước" disabled={!idx} onClick={() => go(idx - 1)}>
            <ChevronLeft />
          </button>
          {idx + 1} / {Math.max(1, Math.ceil(filtered.length / 10))}
          <button
            className="icon"
            aria-label="Trang sau"
            disabled={(idx + 1) * 10 >= filtered.length}
            onClick={() => go(idx + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      </div>
    </div>
  )
}

type WeekProps = { week: number; set: (n: number) => void }
type Panel = WeekProps & { summary: Summary }
function Advisor({
  week,
  set,
  summary,
  cohort,
  connection,
}: { cohort: Cohort; connection: (ok: boolean) => void } & Panel) {
  const [term, termSet] = useState("2014B"),
    [mod, modSet] = useState("all")
  const [cfg, config] = useState(base),
    [drawer, show] = useState<Student>()
  const [response, server] = useState<{ key: string; result: Outcome }>()
  const modules = useMemo(
    () =>
      [
        ...new Set(
          cohort.students.filter((p) => p.term === term).flatMap((p) => p.courses.map((c) => c.module)),
        ),
      ].sort(),
    [cohort, term],
  )
  const rows = useMemo(() => students(cohort, term, mod), [cohort, term, mod])
  const request = JSON.stringify({ week: cohort.week, term, module: mod, ...cfg })
  const local = useMemo(
    () => localAllocation(rows, cohort.group_base_rates[cfg.attr], cfg),
    [rows, cohort, cfg],
  )
  useEffect(() => {
    const ctrl = new AbortController()
    const timer = setTimeout(
      () =>
        post<Outcome>("allocate", JSON.parse(request), ctrl.signal)
          .then((result) => {
            if (!ctrl.signal.aborted) {
              server({ key: request, result })
              connection(true)
            }
          })
          .catch(() => {
            if (!ctrl.signal.aborted) {
              server(undefined)
              connection(false)
            }
          }),
      140,
    )
    return () => {
      ctrl.abort()
      clearTimeout(timer)
    }
  }, [request, connection])
  const out = response?.key === request ? response.result : local
  const chosen = new Set(out.ids)
  const list = rows.filter((s) => chosen.has(s.id)).sort((a, b) => b.score - a.score)
  const update = (partial: Partial<Policy>) => config({ ...cfg, ...partial })
  return (
    <>
      <div className="row title">
        <div>
          <h1>Bảng điều khiển cố vấn</h1>
          <p>Ưu tiên sinh viên cần hỗ trợ theo nguy cơ rớt hoặc rút môn.</p>
        </div>
        <button className="btn" onClick={() => csv(list)}>
          <ArrowDownToLine size={17} />
          Xuất danh sách
        </button>
      </div>
      <div className="row filters">
        <Week week={week} set={set} />
        <div className="flex gap-2">
          <Select
            label="Đợt học"
            icon={<CalendarDays />}
            value={term}
            items={["2014B", "2014J"].map((t) => [t, "Đợt " + t])}
            change={(v) => {
              termSet(v)
              modSet("all")
            }}
          />
          <Select
            label="Môn học"
            icon={<BookOpen />}
            value={mod}
            items={[["all", "Tất cả môn học"], ...modules.map((k) => [k, "Môn " + k])]}
            change={modSet}
          />
        </div>
      </div>
      <Stats out={out} total={rows.length} budget={cfg.budget} />
      <div className="workspace">
        <aside className="space-y-4">
          <div className="card pad controls">
            <div className="row">
              <h2 className="flex gap-2 items-center">
                <SlidersHorizontal size={18} />
                Phân bổ tư vấn
              </h2>
              <button aria-label="Đặt lại phân bổ" title="Đặt lại" onClick={() => config(base)}>
                <RotateCcw size={16} />
              </button>
            </div>
            <Slider
              title="Ngân sách"
              value={cfg.budget}
              min={10}
              max={30}
              set={(budget) => update({ budget })}
              unit="%"
            />
            <div className="line" />
            <h3>Phương thức chọn</h3>
            {(Object.keys(modes) as Mode[]).map((mode) => (
              <label key={mode} className="radio">
                <input
                  type="radio"
                  checked={mode === cfg.mode}
                  name="mode"
                  onChange={() => update({ mode })}
                />
                {modes[mode]}
              </label>
            ))}
            <label className="block mt-5 mb-2 font-semibold">Thuộc tính so sánh</label>
            <Select
              value={cfg.attr}
              label="Thuộc tính so sánh"
              change={(a) => update({ attr: a as Attr })}
              items={options}
            />
            <Slider
              title="Mức điều chỉnh α"
              value={cfg.mode === "unconstrained" ? 0 : cfg.alpha}
              max={1}
              step={0.05}
              set={(alpha) => update({ alpha })}
              disabled={cfg.mode === "unconstrained"}
            />
            <p className="hint">
              {cfg.mode === "unconstrained"
                ? "Chọn theo điểm nguy cơ từ cao xuống thấp."
                : cfg.mode === "equal_opportunity"
                  ? "α = 1 chia suất theo số ca ước tính từ tỷ lệ năm 2013."
                  : "α = 1 chia suất theo số người của mỗi nhóm."}
            </p>
          </div>
          <Distribution rows={rows} chosen={chosen} />
        </aside>
        <Roster key={term + mod + cohort.week} list={list} open={show} />
      </div>
      {drawer && <StudentView s={drawer} labels={summary.labels} close={() => show(undefined)} />}
    </>
  )
}
function Simulation({ week, set, summary, connection }: Panel & { connection: (ok: boolean) => void }) {
  const due: Record<number, number> = { 4: 2, 8: 4, 12: 6, 16: 6 }
  const [student, update] = useState({ clicks: 120, days: 2, submitted: 2, grade: 70 })
  const [answer, show] = useState<{ score: number; reasons: Reasons } | null>(),
    [retry, again] = useState(0)
  const submitted = Math.min(student.submitted, due[week])
  useEffect(() => {
    const ctrl = new AbortController()
    show(undefined)
    const timer = setTimeout(
      () =>
        post<{ score: number; reasons: Reasons }>("predict", { week, ...student, submitted }, ctrl.signal)
          .then((r) => {
            if (!ctrl.signal.aborted) {
              show(r)
              connection(true)
            }
          })
          .catch(() => {
            if (!ctrl.signal.aborted) {
              show(null)
              connection(false)
            }
          }),
      240,
    )
    return () => {
      ctrl.abort()
      clearTimeout(timer)
    }
  }, [week, student, submitted, retry, connection])
  return (
    <>
      <div className="row title">
        <div>
          <h1>Mô phỏng hành vi</h1>
          <p>Thay đổi một hồ sơ giả lập để xem dự đoán của CatBoost M4.</p>
        </div>
        <Week week={week} set={set} />
      </div>
      <div className="split">
        <div className="pad card">
          <div className="row">
            <h2>Hồ sơ giả lập</h2>
            <button
              className="icon"
              aria-label="Đặt lại"
              onClick={() => update({ clicks: 120, days: 2, submitted: 2, grade: 70 })}
            >
              <RotateCcw />
            </button>
          </div>
          <div className="presets">
            <button onClick={() => update({ days: 20, clicks: 0, grade: 35, submitted: 0 })}>
              Ngưng hoạt động
            </button>
            <button onClick={() => update({ days: 1, clicks: 220, submitted: due[week], grade: 90 })}>
              Học đều
            </button>
          </div>
          <Slider
            title="Lượt nhấp trong 14 ngày"
            value={student.clicks}
            max={600}
            set={(clicks) =>
              update({
                ...student,
                clicks,
                days: clicks ? Math.min(13, student.days) : Math.max(14, student.days),
              })
            }
          />
          <Slider
            title="Số ngày không tương tác"
            value={student.days}
            max={28}
            set={(days) =>
              update({ ...student, days, clicks: days >= 14 ? 0 : Math.max(1, student.clicks) })
            }
          />
          <Slider
            title="Số bài đã nộp"
            value={submitted}
            max={due[week]}
            set={(submitted) => update({ ...student, submitted })}
          />
          <Slider
            title="Điểm trung bình"
            value={student.grade}
            max={100}
            disabled={!submitted}
            set={(grade) => update({ ...student, grade })}
          />
          <p className="note">
            Dùng lịch môn DDD, đợt 2013B và giá trị phổ biến trong lớp. Giả định các bài đầu tiên được nộp
            đúng hạn, cùng điểm. Hoạt động trước 14 ngày gần nhất được mô phỏng. Đây là dự đoán thử, chưa
            đo tác động can thiệp.
          </p>
        </div>
        <div className="card pad">
          <h2>Kết quả dự đoán</h2>
          {answer === undefined ? (
            <p className="py-8" role="status">
              Đang tính xác suất…
            </p>
          ) : answer === null ? (
            <div className="note">
              Cần API cục bộ để chạy mô hình. Các bảng đã lưu vẫn hoạt động.
              <button className="btn mt-4" onClick={() => again(retry + 1)}>
                Kết nối lại
              </button>
            </div>
          ) : (
            <>
              <div className="result row">
                <div>
                  <b>Nguy cơ rớt hoặc rút môn</b>
                  <p>
                    Tuần {week} · {submitted}/{due[week]} bài
                  </p>
                </div>
                <strong>{pc(answer.score)}</strong>
              </div>
              <Effects values={answer.reasons} labels={summary.labels} />
            </>
          )}
        </div>
      </div>
    </>
  )
}

function App() {
  const [page, navigate] = useState(0),
    [week, setWeek] = useState(8),
    [help, show] = useState(false)
  const [summary, setSummary] = useState<Summary>(),
    [cohort, load] = useState<Cohort>(),
    [failed, fail] = useState(false)
  const [online, connect] = useState<boolean>()
  useEffect(() => {
    snapshot<Summary>("summary")
      .then(setSummary)
      .catch(() => fail(true))
  }, [])
  useEffect(() => {
    let valid = true
    snapshot<Cohort>("cohort_w" + String(week).padStart(2, "0"))
      .then((c) => {
        if (valid) load(c)
      })
      .catch(() => {
        if (valid) fail(true)
      })
    return () => {
      valid = false
    }
  }, [week])
  useEffect(() => {
    const ping = () =>
      fetch("/api/health")
        .then((r) => connect(r.ok))
        .catch(() => connect(false))
    ping()
    const id = setInterval(ping, 15000)
    return () => clearInterval(id)
  }, [])
  const common = summary ? { week, set: setWeek, summary } : undefined
  return (
    <>
      <header>
        <div className="wrap top">
          <div className="brand">
            <i>
              <Activity size={23} strokeWidth={2.6} />
            </i>
            Edu<span>Signal</span>
          </div>
          <nav>
            {pages.map(([title, Icon], i) => (
              <button key={title} className={i === page ? "active" : ""} onClick={() => navigate(i)}>
                <Icon size={17} />
                {title}
              </button>
            ))}
          </nav>
          <div className="status">
            <span className={online ? "live" : "off"}>
              {online === undefined ? "Đang kết nối" : online ? "Đã kết nối" : "Ngoại tuyến"}
            </span>
            <button aria-label="Hướng dẫn" onClick={() => show(true)}>
              <CircleHelp size={20} />
            </button>
            <span className="initial">CV</span>
          </div>
        </div>
      </header>
      <main className="wrap">
        {failed ? (
          <div className="card pad mt-8">
            Thiếu dữ liệu cục bộ. Chạy python -m src.export_demo_data tại thư mục gốc.
            <button className="btn mt-4" onClick={() => location.reload()}>
              Tải lại
            </button>
          </div>
        ) : !common || !cohort ? (
          <p className="p-12 text-center">Đang tải dữ liệu OULAD…</p>
        ) : page === 0 ? (
          <div className={week !== cohort.week ? "opacity-50 pointer-events-none" : ""}>
            <Advisor {...common} cohort={cohort} connection={connect} />
          </div>
        ) : page === 1 ? (
          <Research {...common} weekControl={<Week week={week} set={setWeek} />} />
        ) : (
          <Simulation {...common} connection={connect} />
        )}
        <footer>
          <span>EduSignal · OULAD 2013–2014</span>
          <span>Đánh giá hồi cứu · Mã sinh viên đã được thay thế</span>
        </footer>
      </main>
      {help && (
        <Dialog title="Đọc bảng cố vấn" close={() => show(false)}>
          <h3 className="mt-6">Ai được ưu tiên?</h3>
          <p>
            Trong mỗi đợt, một người nhận tối đa một suất. Khi xét nhiều môn, dùng xác suất cao nhất và
            tính cảnh báo đúng nếu có ít nhất một môn rớt hoặc rút. Chọn riêng một môn để chỉ xét môn đó.
          </p>
          <h3 className="mt-5">Đọc các tỷ lệ</h3>
          <p>
            Precision là tỷ lệ cảnh báo đúng trong số người được chọn. Recall là tỷ lệ ca nguy cơ được
            phát hiện trong toàn bộ ca nguy cơ. TPR Gap và DP Gap là chênh lệch giữa nhóm cao nhất và thấp
            nhất về Recall và tỷ lệ được chọn, tính bằng điểm phần trăm.
          </p>
          <h3 className="mt-5">Dữ liệu và giới hạn</h3>
          <p>
            CatBoost học trên năm 2013, kiểm thử năm 2014. Kết quả thật chỉ dùng để đánh giá. Cần thận
            trọng với nhóm ít người. Chế độ ngoại tuyến tính phân bổ trên trình duyệt. Mô phỏng cần API
            chạy trên máy.
          </p>
        </Dialog>
      )}
    </>
  )
}
createRoot(document.getElementById("root")!).render(<App />)
