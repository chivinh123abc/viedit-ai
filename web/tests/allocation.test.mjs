import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { attrs, students, localAllocation } from "../src/logic.ts"

const load = (week) =>
  JSON.parse(
    readFileSync(
      new URL("../public/data/cohort_w" + String(week).padStart(2, "0") + ".json", import.meta.url),
      "utf8",
    ),
  )

test("Course selection, de-duplication and tie order", () => {
  const data = {
    students: Array.from({ length: 10 }, (_, i) => ({
      id: "S" + i,
      term: "2014B",
      groups: { gender: i % 2 ? "M" : "F" },
      courses: [
        { module: "AAA", score: 0.85, y: 0 },
        { module: "CCC", score: 0.5, y: 1 },
      ],
    })),
  }
  const rows = students(data, "2014B", "all")
  assert.equal(rows.length, 10)
  assert.equal(rows[0].y, 1)
  assert.equal(rows[0].module, "AAA")
  assert.equal(students(data, "2014B", "CCC")[0].score, 0.5)
  assert.deepEqual(
    localAllocation(
      rows,
      { F: 0.6, M: 0.4 },
      { attr: "gender", budget: 20, alpha: 0, mode: "unconstrained" },
    ).ids,
    ["S0", "S1"],
  )
})

test("Snapshots match schema and preserve the historical budget", () => {
  const expected = [1243, 1190, 1155, 1121]
  for (const [index, week] of [4, 8, 12, 16].entries()) {
    const data = load(week)
    assert.equal(data.schema, 1)
    assert.equal(data.week, week)
    const keys = new Set()
    for (const s of data.students) {
      assert.match(s.id, /^SV-\d{5}$/)
      assert(!("id_student" in s))
      assert(!keys.has(s.id + s.term))
      keys.add(s.id + s.term)
      for (const c of s.courses) {
        assert(c.score >= 0 && c.score <= 1)
        assert.equal(c.reasons.length, 5)
      }
    }
    const rows = students(data, "2014B", "all")
    const out = localAllocation(rows, data.group_base_rates.imd_band, {
      attr: "imd_band",
      budget: 20,
      alpha: 0,
      mode: "unconstrained",
    })
    assert.equal(out.ids.length, expected[index])
  }
})

test(
  "Python and TypeScript agree for every week, term, group and mode",
  { skip: !process.env.DEMO_API },
  async () => {
    let count = 0
    for (const week of [4, 8, 12, 16]) {
      const data = load(week)
      for (const term of ["2014B", "2014J"]) {
        for (const [i, attr] of Object.keys(attrs).entries()) {
          for (const mode of ["unconstrained", "demographic_parity", "equal_opportunity"]) {
            const module = ["all", "CCC", "GGG", "all", "BBB"][i]
            const config = {
              attr,
              mode,
              budget: [20, 15, 30, 10, 23][i],
              alpha: [0.5, 0.25, 1, 0.75, 0.35][i],
            }
            const rows = students(data, term, module)
            const local = localAllocation(rows, data.group_base_rates[attr], config)
            const r = await fetch("http://127.0.0.1:8015/api/allocate", {
              method: "POST",
              headers: { "content-type": "application/json" },
              body: JSON.stringify({ week, term, module, ...config }),
            })
            assert.equal(r.status, 200)
            const server = await r.json()
            assert.equal(server.ids.length, Math.floor((rows.length * config.budget) / 100))
            assert.deepEqual(local.ids, server.ids)
            for (const key of ["precision", "recall", "tpr", "dp"])
              assert(Math.abs(local[key] - server[key]) < 1e-10, key)
            count++
          }
        }
      }
    }
    assert.equal(count, 120)
  },
)
