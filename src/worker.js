// Static files come from ./public. The MP4s are too big for static assets, so they live in R2
// and are streamed from here with byte-range support, which Safari needs to play video at all.
const VIDEOS = new Set(['undertow.mp4', 'undertow-720.mp4', 'undertow-vertical.mp4'])

export default {
  async fetch(request, env) {
    const key = new URL(request.url).pathname.slice(1)
    if (!VIDEOS.has(key)) return env.ASSETS.fetch(request)
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return new Response(null, { status: 405, headers: { allow: 'GET, HEAD' } })
    }

    const object = request.method === 'HEAD'
      ? await env.MEDIA.head(key)
      : await env.MEDIA.get(key, { range: request.headers, onlyIf: request.headers })
    if (!object) return new Response('Not found', { status: 404 })

    const headers = new Headers()
    object.writeHttpMetadata(headers)
    headers.set('content-type', 'video/mp4')
    headers.set('etag', object.httpEtag)
    headers.set('accept-ranges', 'bytes')
    headers.set('cache-control', 'public, max-age=86400')

    if (request.method === 'HEAD') {
      headers.set('content-length', object.size)
      return new Response(null, { headers })
    }
    // onlyIf failed: the browser's cached copy is still current.
    if (!('body' in object)) return new Response(null, { status: 304, headers })

    const r = object.range
    if (r && request.headers.has('range')) {
      const start = r.suffix !== undefined ? object.size - r.suffix : (r.offset ?? 0)
      const end = r.length !== undefined ? start + r.length - 1 : object.size - 1
      headers.set('content-range', `bytes ${start}-${end}/${object.size}`)
      headers.set('content-length', end - start + 1)
      return new Response(object.body, { status: 206, headers })
    }
    headers.set('content-length', object.size)
    return new Response(object.body, { headers })
  },
}
