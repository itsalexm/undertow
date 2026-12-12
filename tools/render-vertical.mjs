// Renders the vertical (9:16) film frame by frame from public/index.html in Chrome, then muxes the soundtrack.
// usage: node tools/render-vertical.mjs [--from 0] [--to 110] [--fps 30] [--stills 5,30,60]
//   video  -> media/undertow-vertical.mp4 (1080x1920, used for posting and as the site's phone backup)
//   stills -> media/stills/t-<t>.jpg
import { chromium } from 'playwright-core'
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const out = join(root, 'media')
const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d }
const fps = Number(arg('fps', 30)), from = Number(arg('from', 0)), to = Number(arg('to', 110))
const W = 1080, H = 1920
mkdirSync(out, { recursive: true })

const browser = await chromium.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  args: ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'],
})
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 })
page.on('pageerror', e => console.error('page error:', e.message))
await page.goto('file://' + join(root, 'public', 'index.html'))
await page.waitForFunction(() => document.getElementById('start') && !document.getElementById('start').disabled, null, { timeout: 120000 })
const setup = await page.evaluate(([w, h]) => {
  // Never swap to the MP4 while capturing, and render at exactly the output size.
  window.onVideo = 1
  budget = w * h + 1; fit()
  const cap = document.createElement('canvas'); cap.width = w; cap.height = h
  const cx = cap.getContext('2d')
  window.grab = t => {
    drawFilm(t)
    cx.drawImage(document.getElementById('sea'), 0, 0, w, h)
    cx.drawImage(document.getElementById('over'), 0, 0, w, h)
    return cap.toDataURL('image/jpeg', .95).slice(23)
  }
  return { W, H, aspect, gl: document.getElementById('sea').getContext('webgl2').getParameter(0x1F01) }
}, [W, H])
console.log('render', setup)
const grab = async t => Buffer.from(await page.evaluate(t => window.grab(t), t), 'base64')

if (process.argv.includes('--stills')) {
  mkdirSync(join(out, 'stills'), { recursive: true })
  for (const t of arg('stills').split(',').map(Number)) {
    writeFileSync(join(out, 'stills', `t-${t.toFixed(2)}.jpg`), await grab(t))
    console.log('still', t)
  }
} else {
  const silent = join(out, 'vertical-silent.mp4')
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', silent], { stdio: ['pipe', 'inherit', 'inherit'] })
  const n = Math.round((to - from) * fps), started = Date.now()
  for (let i = 0; i < n; i++) {
    const buf = await grab(from + i / fps)
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r))
    if (i % 150 === 0) console.log(`${i}/${n}  ${((Date.now() - started) / 1000).toFixed(0)}s`)
  }
  ff.stdin.end()
  await new Promise(r => ff.on('close', r))
  const audio = join(root, 'public', 'undertow.m4a')
  const run = a => new Promise((ok, no) => spawn('ffmpeg', a, { stdio: 'inherit' }).on('close', c => c ? no(c) : ok()))
  // Master for posting: high bitrate 1080x1920.
  await run(['-y', '-v', 'error', '-i', silent, '-ss', String(from), '-i', audio, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'medium',
    '-crf', '18', '-maxrate', '14M', '-bufsize', '28M', '-profile:v', 'high', '-c:a', 'copy', '-shortest', '-movflags', '+faststart', join(out, 'undertow-vertical.mp4')])
  console.log('done in', ((Date.now() - started) / 1000).toFixed(0), 's')
}
await browser.close()
