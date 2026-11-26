// Shared by every scene: renderer + 2D overlay composited into one frame, easing, text, the submersible.
import * as THREE from './node_modules/three/build/three.module.js'
export { THREE }

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
export const lerp = (a, b, t) => a + (b - a) * t
export const smooth = (t) => { t = clamp(t); return t * t * (3 - 2 * t) }
export const ease = (t) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2 }
export const span = (t, a, b) => clamp((t - a) / (b - a))
// Deterministic random, so every render of a frame is identical.
export function rng(seed = 1) { return () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646 }

export const stage = { W: 3840, H: 2160, renderer: null, out: null, ctx: null, gl: null }

export async function createStage(W, H) {
  stage.W = W; stage.H = H
  const gl = document.createElement('canvas')
  gl.width = W; gl.height = H
  const renderer = new THREE.WebGLRenderer({ canvas: gl, antialias: true, preserveDrawingBuffer: true, powerPreference: 'high-performance' })
  renderer.setPixelRatio(1)
  renderer.setSize(W, H, false)
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.0
  const out = document.createElement('canvas')
  out.width = W; out.height = H
  Object.assign(stage, { renderer, gl, out, ctx: out.getContext('2d') })
  await document.fonts.ready
  const ext = renderer.getContext().getExtension('WEBGL_debug_renderer_info')
  return ext ? renderer.getContext().getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown GPU'
}

// Draw the 3D frame, then the overlay callback, and return the composited JPEG.
export function composite(scene, camera, overlay) {
  const { renderer, ctx, gl, W, H } = stage
  if (scene) renderer.render(scene, camera)
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.globalAlpha = 1
  ctx.fillStyle = '#000'
  ctx.fillRect(0, 0, W, H)
  if (scene) ctx.drawImage(gl, 0, 0)
  if (overlay) { ctx.save(); overlay(ctx, W, H); ctx.restore() }
  return stage.out.toDataURL('image/jpeg', 0.94)
}

export function vignette(ctx, W, H, strength = 0.55) {
  const g = ctx.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 1.0)
  g.addColorStop(0, 'rgba(0,0,0,0)')
  g.addColorStop(1, `rgba(0,0,0,${strength})`)
  ctx.fillStyle = g
  ctx.fillRect(0, 0, W, H)
}

export function grain(ctx, W, H, t, amount = 0.05) {
  // Light film grain: a few thousand random specks, deterministic per frame.
  const r = rng(Math.floor(t * 30) + 7)
  ctx.globalAlpha = amount
  for (let i = 0; i < 2500; i++) {
    ctx.fillStyle = r() > 0.5 ? '#fff' : '#000'
    ctx.fillRect(r() * W, r() * H, 3, 3)
  }
  ctx.globalAlpha = 1
}

export function fade(ctx, W, H, a, color = '0,0,0') {
  if (a <= 0) return
  ctx.fillStyle = `rgba(${color},${clamp(a)})`
  ctx.fillRect(0, 0, W, H)
}

export function text(ctx, str, x, y, { size = 60, weight = 700, color = '#fff', alpha = 1, align = 'center', font = 'Bahnschrift, "Segoe UI", sans-serif', spacing = 0, glow = 0, baseline = 'middle' } = {}) {
  if (alpha <= 0) return
  ctx.save()
  ctx.globalAlpha = clamp(alpha)
  ctx.font = `${weight} ${size}px ${font}`
  ctx.textAlign = align
  ctx.textBaseline = baseline
  if ('letterSpacing' in ctx) ctx.letterSpacing = `${spacing}px`
  if (glow) { ctx.shadowColor = color; ctx.shadowBlur = glow }
  else { ctx.shadowColor = 'rgba(0,0,0,0.75)'; ctx.shadowBlur = size * 0.25; ctx.shadowOffsetY = size * 0.04 }
  ctx.fillStyle = color
  ctx.fillText(str, x, y)
  ctx.restore()
}

// A deep-diving submersible: rounded white hull, orange sail, crew sphere with viewports, skids, thrusters, lights.
export function makeSub() {
  const g = new THREE.Group()
  const white = new THREE.MeshStandardMaterial({ color: 0xf2f4f5, roughness: 0.35, metalness: 0.05 })
  const orange = new THREE.MeshStandardMaterial({ color: 0xff6a10, roughness: 0.45, metalness: 0.05 })
  const metal = new THREE.MeshStandardMaterial({ color: 0x9aa3ab, roughness: 0.25, metalness: 0.9 })
  const dark = new THREE.MeshStandardMaterial({ color: 0x22292f, roughness: 0.55, metalness: 0.5 })
  const glass = new THREE.MeshStandardMaterial({ color: 0x0e1a24, roughness: 0.02, metalness: 0.3, emissive: 0x6fb6ff, emissiveIntensity: 0.35 })

  const hull = new THREE.Mesh(new THREE.CapsuleGeometry(1.15, 3.6, 16, 48), white)
  hull.rotation.z = Math.PI / 2
  hull.scale.set(1, 1, 0.92)
  hull.position.y = 0.6
  g.add(hull)
  const sail = new THREE.Mesh(new THREE.CapsuleGeometry(0.45, 1.3, 8, 24), orange)
  sail.rotation.z = Math.PI / 2
  sail.scale.set(1.2, 1, 0.6)
  sail.position.set(-0.3, 1.85, 0)
  g.add(sail)
  const band = new THREE.Mesh(new THREE.CylinderGeometry(1.18, 1.18, 0.35, 48), orange)
  band.rotation.z = Math.PI / 2
  band.position.set(-1.7, 0.6, 0)
  g.add(band)
  const sphere = new THREE.Mesh(new THREE.SphereGeometry(1.0, 48, 32), metal)
  sphere.position.set(1.6, -0.25, 0)
  g.add(sphere)
  for (const z of [-0.38, 0.38]) {
    const port = new THREE.Mesh(new THREE.SphereGeometry(0.2, 24, 16), glass)
    port.position.set(2.5, -0.15, z)
    g.add(port)
  }
  for (const z of [-1.0, 1.0]) {
    const skid = new THREE.Mesh(new THREE.CapsuleGeometry(0.09, 4.2, 6, 12), dark)
    skid.rotation.z = Math.PI / 2
    skid.position.set(0, -1.15, z)
    g.add(skid)
    for (const x of [-1.4, 1.2]) {
      const strut = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1.2, 8), dark)
      strut.position.set(x, -0.6, z * 0.85)
      g.add(strut)
    }
  }
  for (const [x, z] of [[-2.6, 0.9], [-2.6, -0.9], [0.4, 1.35], [0.4, -1.35]]) {
    const th = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.6, 24, 1, true), dark)
    th.rotation.z = Math.PI / 2
    th.position.set(x, 0.25, z)
    g.add(th)
  }
  const arm = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.12, 0.12), metal)
  arm.position.set(2.4, -0.95, 0.55)
  arm.rotation.z = -0.3
  g.add(arm)

  const lamps = []
  for (const z of [-0.85, 0.85]) {
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 12), new THREE.MeshBasicMaterial({ color: 0xfff4d6 }))
    lamp.position.set(2.45, 0.95, z)
    g.add(lamp)
    const spot = new THREE.SpotLight(0xfff1d0, 900, 90, 0.45, 0.6, 1.6)
    spot.position.copy(lamp.position)
    spot.target.position.set(14, -6, z * 2)
    g.add(spot, spot.target)
    lamps.push({ lamp, spot })
  }
  // A downlight under the hull, for when the sub hovers over the seafloor.
  const down = new THREE.SpotLight(0xe8f1ff, 0, 60, 0.75, 0.7, 1.4)
  down.position.set(0.5, -1.2, 0)
  down.target.position.set(1.5, -20, 0)
  g.add(down, down.target)
  g.userData.lamps = lamps
  g.userData.down = down
  g.userData.setLights = (k) => lamps.forEach(({ lamp, spot }) => { spot.intensity = 900 * k; lamp.material.color.setScalar(0.2 + 0.8 * k) })
  return g
}

// A soft round dot texture for particles.
export function dotTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 64
  const x = c.getContext('2d'), g = x.createRadialGradient(32, 32, 0, 32, 32, 32)
  g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.4, 'rgba(255,255,255,0.5)'); g.addColorStop(1, 'rgba(255,255,255,0)')
  x.fillStyle = g; x.fillRect(0, 0, 64, 64)
  return new THREE.CanvasTexture(c)
}

// Volumetric-looking light beams: additive cones in front of the lamps.
export function makeBeams(sub) {
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    uniforms: { uStrength: { value: 0.22 }, uColor: { value: new THREE.Color(0xcfe6ff) } },
    vertexShader: `varying float vY; varying vec3 vN; varying vec3 vV;
      void main(){ vY = position.y; vec4 mv = modelViewMatrix * vec4(position,1.0); vN = normalize(normalMatrix*normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `uniform float uStrength; uniform vec3 uColor; varying float vY; varying vec3 vN; varying vec3 vV;
      void main(){ float along = clamp((vY + 15.0) / 30.0, 0.0, 1.0); float rim = pow(abs(dot(vN, vV)), 1.5);
        gl_FragColor = vec4(uColor, uStrength * along * along * rim); }`,
  })
  const beams = []
  for (const z of [-0.8, 0.8]) {
    const cone = new THREE.Mesh(new THREE.ConeGeometry(6.5, 30, 48, 1, true), mat)
    // Cone tip at the lamp, opening towards +x and slightly down.
    cone.geometry.translate(0, -15, 0)
    cone.position.set(2.45, 0.95, z)
    cone.rotation.z = Math.PI / 2 + 0.38
    sub.add(cone)
    beams.push(cone)
  }
  sub.userData.beamMat = mat
  return beams
}

// Drifting "marine snow": particles around the camera, deterministic for time t.
export function makeSnow(count = 6000, box = 80, seed = 3, size = 0.12) {
  const r = rng(seed)
  const pos = new Float32Array(count * 3)
  const base = new Float32Array(count * 3)
  for (let i = 0; i < count; i++) {
    base[i * 3] = (r() - 0.5) * box
    base[i * 3 + 1] = (r() - 0.5) * box
    base[i * 3 + 2] = (r() - 0.5) * box
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  const mat = new THREE.PointsMaterial({ color: 0xb8d4e6, size, map: dotTexture(), transparent: true, opacity: 0.6, depthWrite: false, sizeAttenuation: true })
  const pts = new THREE.Points(geo, mat)
  pts.userData.update = (t, rise = 1.5, center = new THREE.Vector3()) => {
    for (let i = 0; i < count; i++) {
      const sway = Math.sin(t * 0.4 + i) * 0.3
      let y = base[i * 3 + 1] + t * rise
      y = ((y + box / 2) % box + box) % box - box / 2
      pos[i * 3] = center.x + base[i * 3] + sway
      pos[i * 3 + 1] = center.y + y
      pos[i * 3 + 2] = center.z + base[i * 3 + 2]
    }
    geo.attributes.position.needsUpdate = true
  }
  return pts
}
