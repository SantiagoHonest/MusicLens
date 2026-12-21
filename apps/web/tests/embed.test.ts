import { describe, expect, it } from 'vitest'
import { toEmbedSource, toHttpsUrl } from '@/utils/embed'

describe('toEmbedSource', () => {
  it('embeds YouTube links in every common form', () => {
    const expected = 'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0'
    for (const link of [
      'https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10',
      'https://youtu.be/dQw4w9WgXcQ',
      'https://music.youtube.com/watch?v=dQw4w9WgXcQ',
      'https://www.youtube.com/shorts/dQw4w9WgXcQ',
    ]) {
      expect(toEmbedSource(link)?.url).toBe(expected)
    }
  })

  it('embeds Spotify tracks compactly and albums tall, ignoring the language prefix', () => {
    expect(toEmbedSource('https://open.spotify.com/intl-es/track/4uLU6hMCjMI75M1A2tKUQC?si=x')).toMatchObject({
      url: 'https://open.spotify.com/embed/track/4uLU6hMCjMI75M1A2tKUQC', height: 152,
    })
    expect(toEmbedSource('https://open.spotify.com/album/1DFixLWuPkv3KT3TnV35m3')?.height).toBe(352)
  })

  it('embeds SoundCloud and Internet Archive items', () => {
    expect(toEmbedSource('https://soundcloud.com/artist/song')?.url).toContain('w.soundcloud.com/player/?url=')
    expect(toEmbedSource('https://archive.org/details/some-item_01')?.url).toBe('https://archive.org/embed/some-item_01')
  })

  it('rejects unknown hosts, plain http, malformed ids and non-links', () => {
    for (const link of [
      'https://example.com/song.mp3',
      'http://www.youtube.com/watch?v=dQw4w9WgXcQ',
      'https://www.youtube.com/watch?v=short',
      'https://open.spotify.com/artist/abc',
      'https://evil.com/?u=https://www.youtube.com/watch?v=dQw4w9WgXcQ',
      'javascript:alert(1)',
      'not a link',
      '',
    ]) {
      expect(toEmbedSource(link)).toBeNull()
    }
  })
})

describe('toHttpsUrl', () => {
  it('accepts only https links', () => {
    expect(toHttpsUrl(' https://example.com/a ')?.hostname).toBe('example.com')
    expect(toHttpsUrl('http://example.com')).toBeNull()
    expect(toHttpsUrl('file:///etc/passwd')).toBeNull()
  })
})
