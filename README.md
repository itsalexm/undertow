# Stand Back — Undertow

A short film about how fast AI is growing, made entirely in code. Raw WebGL2 and hand-written shaders in one HTML file: no Three.js, no models, no textures.

Live at [undertow.alexmichael.net](https://undertow.alexmichael.net).

- `public/index.html` is the film. Open it in a browser.
- `src/worker.js` is a Cloudflare Worker that serves the site and streams the MP4 fallbacks from R2.
- `audio/` holds the ElevenLabs score and sound effects, and the scripts that generate and mix them.
- `tools/render-vertical.mjs` renders the vertical MP4 frame by frame.

```bash
npm install
npm run dev
```
