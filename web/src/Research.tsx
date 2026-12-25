import { useState, type ReactNode } from "react"
import { attrs, type Attr } from "./logic.ts"

type Run = {
  week: number
  model: string
  pr_auc: number
  roc_auc: number
  recall_at_20: number
  precision_at_20: number
}
type Point = {
  week: number
  attribute: Attr
  budget: number
  alpha: number
  overall_recall: number
  equal_opportunity_diff: number
  demographic_parity_diff: number
  pareto: boolean
}
export type Summary = {
  labels: Record<string, string>
  main: (Run & { accuracy: number; f1: number; selected: boolean })[]
  ablation: (Run & { stage: string })[]
  lomo: (Run & { held_out: string; stage: string; delta_pr_auc: number; delta_brier: number })[]
  tuning: { week: number; model: string; cv_base: number; cv_tuned: number; base_ap: number; pr_auc: number; rank_base_ap: number; rank_pr_auc: number }[]
  sensitivity: { week: number; target: string; threshold_oof: number | null; f1: number; f1_at_t_star: number; flagged_at_05: number; flagged_at_t_star: number }[]
  stability: { week: number; attribute: Attr; budget: number; alpha: number; tpr_gap_min_n: number | null; weighted_tpr_sd: number; excluded_groups: string | null }[]
  calibration: { week: number; method: string; brier: number; ece: number }[]
  fairness: Point[]
  parity: Point[]
  profiles: {
    week: number
    split: string
    profile: string
    at_risk_rate: number
    n_enrollments: number
  }[]
}
const measures = { pr_auc: "AP", roc_auc: "ROC-AUC", accuracy: "Accuracy", recall_at_20: "Recall@20%" }
const titles = ["Hồ sơ & đăng ký", "Thêm bài tập", "Thêm tương tác", "So với lớp", "PCA & K-Means"]
const fmt = (v: number) => v.toFixed(4).replace(".", ",")
const pct = (v: number) => (v * 100).toFixed(2).replace(".", ",") + "%"
function Pareto({ rows, stability }: { rows: Point[]; stability: Summary["stability"] }) {
  const [attr, pick] = useState<Attr>("imd_band"),
    [budget, set] = useState(0.2),
    [alpha, focus] = useState(0.5)
  const points = rows
    .filter((p) => p.attribute === attr && p.budget === budget)
    .sort((a, b) => a.alpha - b.alpha)
  const current = points.find((p) => p.alpha === alpha)!
  const check = stability.find((r) => r.budget === budget && r.attribute === attr && r.alpha === alpha)!
  const xs = points.map((p) => p.equal_opportunity_diff),
    ys = points.map((p) => p.overall_recall)
  const scale = (v: number, arr: number[]) =>
    (v - Math.min(...arr)) / Math.max(0.00001, Math.max(...arr) - Math.min(...arr))
  const xy = (p: Point) => ({
    x: 83 + 365 * scale(p.equal_opportunity_diff, xs),
    y: 155 - 120 * scale(p.overall_recall, ys),
  })
  const frontier = points
    .filter((p) => p.pareto)
    .sort((a, b) => a.equal_opportunity_diff - b.equal_opportunity_diff)
  return (
    <div className="card pad">
      <h2>Đánh đổi công bằng · CatBoost</h2>
      <div className="flex gap-2 mt-4 flex-wrap">
        <select
          className="pick"
          aria-label="Nhóm Pareto"
          value={attr}
          onChange={(e) => pick(e.target.value as Attr)}
        >
          {Object.entries(attrs).map(([v, t]) => (
            <option key={v} value={v}>
              {t}
            </option>
          ))}
        </select>
        <select
          className="pick"
          aria-label="Ngân sách Pareto"
          value={budget}
          onChange={(e) => set(+e.target.value)}
        >
          <option value="0.15">15%</option>
          <option value="0.2">20%</option>
        </select>
      </div>
      <svg viewBox="0 0 490 210" className="plot">
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <line x1="76" x2="454" y1={155 - 120 * t} y2={155 - 120 * t} stroke="#dae3ed" />
            <text x="68" y={159 - 120 * t} textAnchor="end">
              {pct(Math.min(...ys) + t * (Math.max(...ys) - Math.min(...ys)))}
            </text>
            <text x={83 + t * 365} y="180" textAnchor="middle">
              {pct(Math.min(...xs) + t * (Math.max(...xs) - Math.min(...xs)))}
            </text>
          </g>
        ))}
        <text x="5" y="16">
          Recall
        </text>
        <text x="258" textAnchor="middle" y="206">
          Chênh lệch Recall
        </text>
        <polyline
          points={frontier.map((p) => Object.values(xy(p)).join(",")).join(" ")}
          fill="none"
          stroke="#048875"
          strokeWidth="2"
        />
        {points.map((p) => (
          <circle
            key={p.alpha}
            cx={xy(p).x}
            cy={xy(p).y}
            r={p.alpha === alpha ? 8 : 5}
            stroke={p.alpha === alpha ? "#e78629" : "#007d70"}
            strokeWidth="2"
            fill={p.pareto ? "#007d70" : "white"}
            onClick={() => focus(p.alpha)}
          >
            <title>
              α = {p.alpha} · Recall {pct(p.overall_recall)}
            </title>
          </circle>
        ))}
      </svg>
      <div className="presets">
        {points.map((p) => (
          <button
            key={p.alpha}
            className={p.alpha === alpha ? "chosen" : ""}
            onClick={() => focus(p.alpha)}
          >
            α {p.alpha}
          </button>
        ))}
      </div>
      <p className="mt-3">
        Recall <b>{pct(current.overall_recall)}</b> · Chênh lệch{" "}
        <b>{pct(current.equal_opportunity_diff)}</b>
      </p>
      <p className="hint">
        Chênh Recall khi chỉ tính nhóm có ít nhất 200 lượt là {check.tpr_gap_min_n == null ? "chưa xác định" : pct(check.tpr_gap_min_n)}.
        {" "}Độ lệch chuẩn theo quy mô trên tất cả nhóm là {pct(check.weighted_tpr_sd)}.
        {check.excluded_groups && <> Nhóm nhỏ ({check.excluded_groups}) vẫn được phân suất.</>}
      </p>
      <p className="hint">
        Điểm đặc thuộc biên Pareto. Mỗi đợt tính theo người, phân bổ dựa trên tỷ lệ nguy cơ năm 2013. Trục
        dọc được phóng lớn.
      </p>
    </div>
  )
}
export function Research({
  summary: s,
  week,
  weekControl,
}: {
  summary: Summary
  week: number
  weekControl: ReactNode
}) {
  const [model, choose] = useState("CatBoost"),
    [key, measure] = useState<keyof typeof measures>("pr_auc")
  const byWeek = (r: { week: number }) => r.week === week
  const active = (r: Run) => byWeek(r) && r.model === model
  const list = s.main.filter(byWeek).sort((a, b) => b[key] - a[key])
  const history = s.main.filter((r) => r.model === model)
  const modules = s.lomo.filter(active)
  return (
    <>
      <div className="row title">
        <div>
          <h1>Đối chiếu nghiên cứu</h1>
          <p>Huấn luyện trên năm 2013 · Kiểm thử trên năm 2014</p>
        </div>
        {weekControl}
      </div>
      <div className="card pad">
        <div className="row flex-wrap gap-3">
          <h2>So sánh {list.length} mô hình · Tuần {week}</h2>
          <div className="presets">
            {Object.entries(measures).map(([k, t]) => (
              <button
                key={k}
                className={key === k ? "chosen" : ""}
                onClick={() => measure(k as keyof typeof measures)}
              >
                {t}
              </button>
            ))}
          </div>
        </div>
        <div className="split mt-5">
          <div>
            {list.map((d) => (
              <button
                key={d.model}
                className={"barRow " + (d.model === model ? "on" : "")}
                onClick={() => choose(d.model)}
              >
                <span>{d.model}</span>
                <i>
                  <b style={{ width: d[key] * 100 + "%" }} />
                </i>
                <strong>{fmt(d[key])}</strong>
              </button>
            ))}
          </div>
          <div className="tint">
            <h3>
              {model} · {measures[key]}
            </h3>
            <div className="bars">
              {history.map((r) => (
                <div key={r.week}>
                  <b>{fmt(r[key])}</b>
                  <i
                    style={{ height: r[key] * 110, background: r.week === week ? "#068673" : "#95d4c5" }}
                  />
                  <span>Tuần {r.week}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
        <p className="hint">
          Chọn mô hình ở bảng bên trái để xem diễn biến, Ablation và LOMO. Accuracy dùng ngưỡng 0,5. AP là
          Average Precision.
        </p>
      </div>
      <div className="split mt-4">
        <div className="card pad">
          <h2>Ngưỡng cảnh báo · CatBoost · Tuần {week}</h2>
          <p className="hint">Chọn t* để tối đa F1 trên dự đoán ngoài fold năm 2013. So sánh với ngưỡng 0,5 trên 2014, trước khi giới hạn số suất.</p>
          {s.sensitivity.filter((r) => byWeek(r) && r.threshold_oof != null).map((r) => (
            <div key={r.target} className="band">
              <b>{r.target === "at_risk" ? "Trượt hoặc rút môn" : "Chỉ rút môn"} · t* = {fmt(r.threshold_oof!)}</b>
              {[
                { label: "Ngưỡng 0,5", f1: r.f1, count: r.flagged_at_05, color: "#75899c" },
                { label: "Ngưỡng t*", f1: r.f1_at_t_star, count: r.flagged_at_t_star, color: "#068673" },
              ].map((v) => (
                <div key={v.label} className="groupbar">
                  <div className="row">
                    <span>{v.label} · {v.count.toLocaleString("vi-VN")} cảnh báo</span>
                    <b>F1 {pct(v.f1)}</b>
                  </div>
                  <i><b style={{ width: 100 * v.f1 + "%", background: v.color }} /></i>
                </div>
              ))}
            </div>
          ))}
        </div>
        <div className="card pad">
          <h2>Tinh chỉnh tham số · AP</h2>
          <p className="hint">Sáu cấu hình mỗi mô hình. Chọn bằng AP trung bình của 5 fold theo sinh viên năm 2013. So sánh trước và sau chỉnh trên hai mốc nghiên cứu.</p>
          <div className="overflow-x-auto">
            <table>
              <thead><tr><th>Tuần</th><th>Mô hình</th><th>AP CV 2013</th><th>AP 2014</th><th>Hạng 2014</th></tr></thead>
              <tbody>
                {[...s.tuning].sort((a,b) => a.week - b.week || a.rank_pr_auc - b.rank_pr_auc).map((r) => (
                  <tr key={r.week + r.model} className={week === r.week && r.rank_pr_auc === 1 ? "bg-teal-50" : ""}>
                    <td>{r.week}</td>
                    <td>{r.model}</td>
                    <td>{fmt(r.cv_base)} → {fmt(r.cv_tuned)}</td>
                    <td>{fmt(r.base_ap)} → {fmt(r.pr_auc)}</td>
                    <td>{r.rank_base_ap} → {r.rank_pr_auc}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="card pad">
          <h2>Ablation · {model}</h2>
          <p className="hint">AP khi lần lượt thêm nhóm đặc trưng</p>
          {s.ablation.filter(active).map((r, i) => (
            <div className="row band" key={r.stage}>
              <span>
                <b>{r.stage}</b> · {titles[i]}
              </span>
              <strong>{fmt(r.pr_auc)}</strong>
            </div>
          ))}
          <h2 className="mt-6">Hiệu chuẩn · CatBoost</h2>
          {s.calibration.filter(byWeek).map((d) => (
            <div className="row band" key={d.method}>
              <b>{d.method}</b>
              <span>
                Brier {fmt(d.brier)} · ECE {fmt(d.ece)}
              </span>
            </div>
          ))}
        </div>
        <div className="card pad">
          <h2>LOMO · {model}</h2>
          <p className="hint">
            Giữ lại từng môn của cả hai năm. M4 trừ M3 khi thêm đặc trưng tương đối. AP càng cao và Brier càng thấp càng tốt.
          </p>
          <table>
            <thead>
              <tr>
                <th>Môn</th>
                <th>AP M3</th>
                <th>AP M4</th>
                <th>Δ AP</th>
                <th>Δ Brier</th>
              </tr>
            </thead>
            <tbody>
              {modules
                .filter((r) => r.stage === "M4")
                .map((r) => (
                  <tr className={r.held_out === "GGG" ? "focusrow" : ""} key={r.held_out}>
                    <td>{r.held_out}</td>
                    <td>
                      {fmt(modules.find((p) => p.stage === "M3" && p.held_out === r.held_out)!.pr_auc)}
                    </td>
                    <td>{fmt(r.pr_auc)}</td>
                    <td style={{ color: r.delta_pr_auc > 0 ? "#047960" : "#bc4c36" }}>
                      {r.delta_pr_auc > 0 ? "+" : ""}
                      {fmt(r.delta_pr_auc)}
                    </td>
                    <td style={{ color: r.delta_brier < 0 ? "#047960" : "#bc4c36" }}>
                      {r.delta_brier > 0 ? "+" : ""}{fmt(r.delta_brier)}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <Pareto rows={s.fairness.filter(byWeek)} stability={s.stability.filter(byWeek)} />
        <div className="card pad">
          <h2>Nguy cơ theo cụm hành vi</h2>
          <p className="hint">
            PCA và K-Means học trên năm 2013. Tỷ lệ quan sát trên các lượt đăng ký năm 2014.
          </p>
          {s.profiles
            .filter((r) => byWeek(r) && r.split === "test_2014")
            .map((r) => (
              <div className="groupbar" key={r.profile}>
                <div className="row">
                  <span>
                    {r.profile} · {r.n_enrollments.toLocaleString("vi-VN")} lượt
                  </span>
                  <b>{pct(r.at_risk_rate)}</b>
                </div>
                <i>
                  <b style={{ width: 100 * r.at_risk_rate + "%" }} />
                </i>
              </div>
            ))}
        </div>
      </div>
    </>
  )
}
