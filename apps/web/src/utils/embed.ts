/** Turns a pasted link into an embeddable player URL, only for a short list of known providers. */

export interface EmbedSource {
  url: string
  /** Fixed height in px, or null for a 16:9 player. */
  height: number | null
  provider: 'youtube' | 'spotify' | 'soundcloud' | 'archive'
}

const YOUTUBE_HOSTS = new Set(['youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'])
const VIDEO_ID = /^[\w-]{11}$/
const ARCHIVE_ID = /^[\w.-]+$/

/** The link as an https URL, or null when it is not one. Anything else is never opened or embedded. */
export function toHttpsUrl(raw: string): URL | null {
  const text = raw.trim()
  if (!URL.canParse(text)) return null
  const url = new URL(text)
  return url.protocol === 'https:' ? url : null
}

export function toEmbedSource(raw: string): EmbedSource | null {
  const link = toHttpsUrl(raw)
  if (!link) return null
  const host = link.hostname.toLowerCase()
  const parts = link.pathname.split('/').filter(Boolean)

  if (YOUTUBE_HOSTS.has(host)) return youtube(link, parts)
  if (host === 'youtu.be') return youtubeVideo(parts[0])
  if (host === 'open.spotify.com') return spotify(parts)
  if (host === 'soundcloud.com' || host === 'www.soundcloud.com') return soundcloud(link, parts)
  if (host === 'archive.org' || host === 'www.archive.org') return archive(parts)
  return null
}

function youtube(link: URL, parts: string[]): EmbedSource | null {
  if (parts[0] === 'watch') return youtubeVideo(link.searchParams.get('v'))
  if (parts[0] === 'shorts' || parts[0] === 'embed') return youtubeVideo(parts[1])
  return null
}

function youtubeVideo(id: string | null | undefined): EmbedSource | null {
  if (!id || !VIDEO_ID.test(id)) return null
  return { provider: 'youtube', height: null, url: `https://www.youtube-nocookie.com/embed/${id}?rel=0` }
}

function spotify(parts: string[]): EmbedSource | null {
  // Links may start with an international prefix such as "intl-es".
  const [kind, id] = parts[0]?.startsWith('intl-') ? parts.slice(1) : parts
  if (!kind || !id || !['track', 'album', 'playlist', 'episode'].includes(kind) || !/^\w+$/.test(id)) return null
  const compact = kind === 'track' || kind === 'episode'
  return { provider: 'spotify', height: compact ? 152 : 352, url: `https://open.spotify.com/embed/${kind}/${id}` }
}

function soundcloud(link: URL, parts: string[]): EmbedSource | null {
  if (parts.length < 2) return null
  const track = `https://soundcloud.com${link.pathname}`
  return { provider: 'soundcloud', height: 166, url: `https://w.soundcloud.com/player/?url=${encodeURIComponent(track)}` }
}

function archive(parts: string[]): EmbedSource | null {
  const id = parts[1]
  if (parts[0] !== 'details' || !id || !ARCHIVE_ID.test(id)) return null
  return { provider: 'archive', height: 300, url: `https://archive.org/embed/${id}` }
}
