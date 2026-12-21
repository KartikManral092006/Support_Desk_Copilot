const KEPT = /[a-z0-9$%]/
const MIN_OVERLAP = 0.8

function normalize(text) {
  let out = ''
  const map = []
  for (let i = 0; i < text.length; i++) {
    const c = text[i].toLowerCase()
    if (c.length === 1 && KEPT.test(c)) {
      out += c
      map.push(i)
    } else if (out && out[out.length - 1] !== ' ') {
      out += ' '
      map.push(i)
    }
  }
  if (out.endsWith(' ')) {
    out = out.slice(0, -1)
    map.pop()
  }
  return { out, map }
}

function longestCommon(a, b) {
  let best = { size: 0, end: 0 }
  let prev = new Array(b.length + 1).fill(0)
  for (let i = 1; i <= a.length; i++) {
    const row = new Array(b.length + 1).fill(0)
    for (let j = 1; j <= b.length; j++) {
      if (a[i - 1] === b[j - 1]) {
        row[j] = prev[j - 1] + 1
        if (row[j] > best.size) best = { size: row[j], end: j }
      }
    }
    prev = row
  }
  return { start: best.end - best.size, size: best.size }
}

export function locate(claim, draft) {
  const claimN = normalize(claim).out
  if (!claimN) return null
  const draftN = normalize(draft)
  let start = draftN.out.indexOf(claimN)
  let size = claimN.length
  if (start < 0) {
    const match = longestCommon(claimN, draftN.out)
    if (match.size / claimN.length < MIN_OVERLAP) return null
    start = match.start
    size = match.size
  }
  while (size > 0 && draftN.out[start] === ' ') {
    start += 1
    size -= 1
  }
  while (size > 0 && draftN.out[start + size - 1] === ' ') size -= 1
  if (size === 0) return null
  return [draftN.map[start], draftN.map[start + size - 1] + 1]
}

export function proofSegments(draft, claims) {
  const placed = []
  claims.forEach((claim, index) => {
    const range = locate(claim, draft)
    if (range && !placed.some(([s, e]) => range[0] < e && s < range[1])) {
      placed.push([range[0], range[1], index + 1])
    }
  })
  placed.sort((a, b) => a[0] - b[0])

  const segments = []
  let cursor = 0
  for (const [start, end, flag] of placed) {
    if (start > cursor) segments.push({ text: draft.slice(cursor, start) })
    segments.push({ text: draft.slice(start, end), flag })
    cursor = end
  }
  if (cursor < draft.length) segments.push({ text: draft.slice(cursor) })
  return { segments, placed: new Set(placed.map((p) => p[2])) }
}
