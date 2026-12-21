import { useReducedMotion } from 'motion/react'
import { useEffect, useRef } from 'react'

const VERTEX = `
attribute vec2 a_pos;
void main() {
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`

const FRAGMENT = `
precision mediump float;
uniform vec2 u_res;
uniform float u_time;
uniform vec2 u_mouse;

const vec3 DEEP = vec3(0.039, 0.098, 0.082);
const vec3 FOREST = vec3(0.110, 0.290, 0.227);
const vec3 FERN = vec3(0.373, 0.682, 0.502);
const vec3 MINT = vec3(0.749, 0.910, 0.804);
const vec3 OCHRE = vec3(0.902, 0.745, 0.373);

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  mat2 r = mat2(0.8, 0.6, -0.6, 0.8);
  for (int i = 0; i < 4; i++) {
    v += a * noise(p);
    p = r * p * 2.02 + 0.13;
    a *= 0.5;
  }
  return v;
}

void main() {
  vec2 uv = gl_FragCoord.xy / u_res.xy;
  vec2 p = uv * vec2(u_res.x / u_res.y, 1.0) * 1.05;
  float t = u_time * 0.05;
  vec2 m = (u_mouse - 0.5) * 0.4;

  vec2 q = vec2(fbm(p + t + m), fbm(p + vec2(5.2, 1.3) - t));
  vec2 r = vec2(fbm(p + 3.2 * q + vec2(1.7, 9.2) + 0.6 * t), fbm(p + 3.2 * q + vec2(8.3, 2.8) - 0.4 * t));
  float f = fbm(p + 3.0 * r);

  vec3 col = mix(DEEP, FOREST, clamp(f * f * 2.6, 0.0, 1.0));
  col = mix(col, FERN, clamp(length(q) * f * 0.9, 0.0, 1.0) * 0.8);
  col = mix(col, MINT, smoothstep(0.7, 1.05, f + r.x * 0.35) * 0.35);
  col = mix(col, OCHRE, smoothstep(0.78, 1.0, r.y * f * 1.7) * 0.45);

  float light = smoothstep(1.2, 0.1, distance(uv, vec2(0.78 + m.x * 0.3, 0.7 + m.y * 0.3)));
  col += FERN * light * 0.12;
  col = mix(col, DEEP, smoothstep(0.66, 0.0, uv.x) * 0.72);
  col *= 0.82 + 0.18 * smoothstep(0.0, 0.45, uv.y);
  col += (hash(gl_FragCoord.xy + fract(u_time)) - 0.5) * 0.03;

  gl_FragColor = vec4(col, 1.0);
}
`

const FRAME_MS = 1000 / 30

function compile(gl, type, source) {
  const shader = gl.createShader(type)
  gl.shaderSource(shader, source)
  gl.compileShader(shader)
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader)
    return null
  }
  return shader
}

export function FluidCanvas({ className }) {
  const ref = useRef(null)
  const reduce = useReducedMotion()

  useEffect(() => {
    const canvas = ref.current
    const gl = canvas?.getContext('webgl', { antialias: false, alpha: false, powerPreference: 'low-power' })
    if (!gl) return undefined

    const vs = compile(gl, gl.VERTEX_SHADER, VERTEX)
    const fs = compile(gl, gl.FRAGMENT_SHADER, FRAGMENT)
    if (!vs || !fs) return undefined
    const program = gl.createProgram()
    gl.attachShader(program, vs)
    gl.attachShader(program, fs)
    gl.linkProgram(program)
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return undefined
    gl.useProgram(program)

    const buffer = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
    const pos = gl.getAttribLocation(program, 'a_pos')
    gl.enableVertexAttribArray(pos)
    gl.vertexAttribPointer(pos, 2, gl.FLOAT, false, 0, 0)

    const uRes = gl.getUniformLocation(program, 'u_res')
    const uTime = gl.getUniformLocation(program, 'u_time')
    const uMouse = gl.getUniformLocation(program, 'u_mouse')

    const mouse = { x: 0.5, y: 0.5, tx: 0.5, ty: 0.5 }
    let visible = true
    let frame = 0
    let last = 0
    const start = performance.now() - 20000

    const resize = () => {
      const scale = Math.min(window.devicePixelRatio || 1, 2) * 0.5
      canvas.width = Math.max(1, Math.round(canvas.clientWidth * scale))
      canvas.height = Math.max(1, Math.round(canvas.clientHeight * scale))
      gl.viewport(0, 0, canvas.width, canvas.height)
    }

    const draw = (now) => {
      mouse.x += (mouse.tx - mouse.x) * 0.04
      mouse.y += (mouse.ty - mouse.y) * 0.04
      gl.uniform2f(uRes, canvas.width, canvas.height)
      gl.uniform1f(uTime, (now - start) / 1000)
      gl.uniform2f(uMouse, mouse.x, mouse.y)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
    }

    const loop = (now) => {
      frame = requestAnimationFrame(loop)
      if (!visible || document.hidden || now - last < FRAME_MS) return
      last = now
      draw(now)
    }

    const sizer = new ResizeObserver(() => {
      resize()
      if (reduce) draw(start + 20000)
    })
    sizer.observe(canvas)
    resize()

    const seen = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
    })
    seen.observe(canvas)

    const onMove = (event) => {
      const box = canvas.getBoundingClientRect()
      mouse.tx = Math.min(Math.max((event.clientX - box.left) / box.width, 0), 1)
      mouse.ty = 1 - Math.min(Math.max((event.clientY - box.top) / box.height, 0), 1)
    }

    if (reduce) {
      draw(start + 20000)
    } else {
      window.addEventListener('pointermove', onMove, { passive: true })
      frame = requestAnimationFrame(loop)
    }

    return () => {
      cancelAnimationFrame(frame)
      sizer.disconnect()
      seen.disconnect()
      window.removeEventListener('pointermove', onMove)
      gl.deleteBuffer(buffer)
      gl.deleteProgram(program)
      gl.deleteShader(vs)
      gl.deleteShader(fs)
    }
  }, [reduce])

  return <canvas ref={ref} className={className} aria-hidden="true" />
}
