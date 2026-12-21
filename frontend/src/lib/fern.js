const WIDTH = 490
const HEIGHT = 1000
const POINTS = 240000

let url = null
let pending = null

function seeded(seed) {
  let a = seed
  return () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function paint() {
  const canvas = document.createElement('canvas')
  canvas.width = WIDTH
  canvas.height = HEIGHT
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = 'rgb(0 0 0 / 0.3)'
  const random = seeded(20260)
  let x = 0
  let y = 0
  for (let i = 0; i < POINTS; i++) {
    const r = random()
    let nx
    let ny
    if (r < 0.01) {
      nx = 0
      ny = 0.16 * y
    } else if (r < 0.86) {
      nx = 0.85 * x + 0.04 * y
      ny = -0.04 * x + 0.85 * y + 1.6
    } else if (r < 0.93) {
      nx = 0.2 * x - 0.26 * y
      ny = 0.23 * x + 0.22 * y + 1.6
    } else {
      nx = -0.15 * x + 0.28 * y
      ny = 0.26 * x + 0.24 * y + 0.44
    }
    x = nx
    y = ny
    if (i > 20) ctx.fillRect(((x + 2.2) / 4.9) * WIDTH, HEIGHT - (y / 10.05) * HEIGHT, 1.3, 1.3)
  }
  return canvas
}

export function fernMask() {
  if (url) return Promise.resolve(url)
  if (!pending) {
    pending = new Promise((resolve) => {
      const run = () =>
        paint().toBlob((blob) => {
          url = blob ? URL.createObjectURL(blob) : null
          resolve(url)
        })
      if ('requestIdleCallback' in window) window.requestIdleCallback(run, { timeout: 600 })
      else setTimeout(run, 60)
    })
  }
  return pending
}
