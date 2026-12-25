export const attrs = {
  imd_band: "Phân vị IMD",
  highest_education: "Trình độ học vấn",
  age_band: "Độ tuổi",
  gender: "Giới tính",
  disability: "Khuyết tật",
}
export type Attr = keyof typeof attrs
export type Mode = "unconstrained" | "equal_opportunity" | "demographic_parity"
export type Reasons = [string, number][]
type Course = {
  module: string
  score: number
  y: number
  cluster: string
  reasons: Reasons
  clicks: number
  days: number
  submitted: number
  due: number
}
type Groups = Record<Attr, string>
export type Cohort = {
  week: number
  schema: 1
  students: { id: string; term: string; groups: Groups; courses: Course[] }[]
  group_base_rates: Record<Attr, Record<string, number>>
}
export type Student = Course & { id: string; groups: Groups; modules: string[] }
export type Policy = { attr: Attr; budget: number; mode: Mode; alpha: number }
export type Outcome = { ids: string[]; precision: number; recall: number; tpr: number; dp: number }

export function students(data: Cohort, term: string, mod: string): Student[] {
  const rows: Student[] = []
  for (const person of data.students) {
    if (person.term !== term) continue
    const courses = person.courses.filter((c) => mod === "all" || c.module === mod)
    if (!courses.length) continue
    const peak = courses.reduce((a, b) => (a.score >= b.score ? a : b))
    rows.push({
      ...peak,
      id: person.id,
      groups: person.groups,
      modules: courses.map((c) => c.module),
      y: Math.max(...courses.map((c) => c.y)),
    })
  }
  return rows
}

// Match Python's stable sort, largest-remainder rounding and within-group order.
export function localAllocation(rows: Student[], rates: Record<string, number>, config: Policy): Outcome {
  const { budget, mode, attr } = config
  const alpha = mode === "unconstrained" ? 0 : config.alpha
  const slots = Math.floor((budget / 100) * rows.length)
  const order = rows.slice().sort((a, b) => b.score - a.score)
  const initial = new Set(order.slice(0, slots).map((r) => r.id))
  const buckets = new Map<string, Student[]>()
  for (const r of order) {
    const key = r.groups[attr]
    if (!buckets.has(key)) buckets.set(key, [])
    buckets.get(key)!.push(r)
  }
  const groups = [...buckets.keys()].sort().map((key) => {
    const members = buckets.get(key)!
    const weight = members.length * (mode === "equal_opportunity" ? rates[key] : 1)
    return {
      members,
      weight: Math.max(weight, 1e-6),
      base: members.filter((r) => initial.has(r.id)).length,
      n: 0,
      rest: 0,
    }
  })
  const total = groups.reduce((s, g) => s + g.weight, 0)
  let remaining = slots
  for (const g of groups) {
    const exact = Math.min(g.members.length, (1 - alpha) * g.base + alpha * (slots * (g.weight / total)))
    g.n = Math.floor(exact)
    g.rest = exact - g.n
    remaining -= g.n
  }
  for (const g of groups.sort((a, b) => b.rest - a.rest)) {
    if (remaining > 0 && g.n < g.members.length) {
      g.n++
      remaining--
    }
  }
  if (remaining !== 0) throw Error("Không thể phân bổ đúng ngân sách")
  const chosen = new Set(groups.flatMap((g) => g.members.slice(0, g.n).map((m) => m.id)))
  const tprs: number[] = [],
    shares: number[] = []
  let hits = 0,
    positives = 0
  for (const g of groups) {
    const pos = g.members.reduce((v, m) => v + m.y, 0)
    const tp = g.members.slice(0, g.n).reduce((v, m) => v + m.y, 0)
    if (pos) tprs.push(tp / pos)
    shares.push(g.n / g.members.length)
    hits += tp
    positives += pos
  }
  const gap = (a: number[]) => (a.length ? Math.max(...a) - Math.min(...a) : 0)
  return {
    ids: rows.filter((r) => chosen.has(r.id)).map((r) => r.id),
    precision: hits / Math.max(slots, 1),
    recall: hits / Math.max(positives, 1),
    tpr: gap(tprs),
    dp: gap(shares),
  }
}

export async function post<T>(route: string, body: unknown, signal: AbortSignal): Promise<T> {
  const response = await fetch("/api/" + route, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  })
  if (!response.ok) throw Error(String(response.status))
  return response.json()
}
export async function snapshot<T>(name: string): Promise<T> {
  const response = await fetch("/data/" + name + ".json")
  if (!response.ok) throw Error(name)
  const value = await response.json()
  if (value.schema !== 1) throw Error(name)
  return value
}
