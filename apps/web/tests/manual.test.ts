import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { i18n } from '@/i18n'
import { ENTRIES, findEntry, GLOSSARY, SECTIONS, SHORTCUTS } from '@/manual/content'
import { buildIndex, search } from '@/manual/search'

const { t, te, tm, rt } = i18n.global
const SRC = join(__dirname, '..', 'src')
const SHOTS = join(__dirname, '..', 'public', 'manual', 'shots')

function textOf(key: string): string {
  if (!te(key)) return ''
  const value = tm(key) as unknown
  return Array.isArray(value) ? value.map((message) => rt(message)).join(' ') : t(key)
}

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name)
    return statSync(path).isDirectory() ? sourceFiles(path) : /\.(vue|ts)$/.test(name) ? [path] : []
  })
}

describe('manual content', () => {
  it('every section and entry has its texts, and every field it declares', () => {
    for (const section of SECTIONS) {
      expect(te(`manual.sections.${section.id}.title`), section.id).toBe(true)
      for (const entry of section.entries) {
        const base = `manual.entries.${entry.id}`
        expect(te(`${base}.title`) && te(`${base}.short`), entry.id).toBe(true)
        // Guides may have only a body or only steps; labelled fields are required.
        const required = entry.fields.filter((field) => field !== 'steps' && !(entry.kind === 'guide' && field === 'body'))
        for (const field of required) expect(te(`${base}.${field}`), `${entry.id}.${field}`).toBe(true)
        if (entry.kind === 'guide') expect(textOf(`${base}.body`) || textOf(`${base}.steps`), entry.id).not.toBe('')
      }
    }
  })

  it('every chart explains its phenomenon, axes, reading, what to look for and what not to conclude', () => {
    const charts = [...ENTRIES.values()].filter(({ entry }) => entry.kind === 'chart')
    expect(charts.length).toBeGreaterThanOrEqual(24)
    for (const { entry } of charts) {
      for (const field of ['phenomenon', 'axes', 'use', 'interpret', 'lookFor', 'dontConclude', 'listen']) {
        expect(t(`manual.entries.${entry.id}.${field}`).length, `${entry.id}.${field}`).toBeGreaterThan(10)
      }
    }
  })

  it('relations, shortcuts and glossary terms all resolve', () => {
    for (const { entry } of ENTRIES.values()) for (const id of entry.related ?? []) expect(findEntry(id), `${entry.id} → ${id}`).not.toBeNull()
    for (const shortcut of SHORTCUTS) expect(te(`manual.shortcuts.items.${shortcut.id}`), shortcut.id).toBe(true)
    for (const term of GLOSSARY) {
      for (const part of ['es', 'en', 'definition']) expect(te(`manual.glossary.terms.${term}.${part}`), `${term}.${part}`).toBe(true)
    }
  })

  it('every help topic the interface declares exists in the manual', () => {
    const declared = new Set<string>()
    for (const file of sourceFiles(SRC)) {
      for (const match of readFileSync(file, 'utf8').matchAll(/(?:data-help|help)[=:]\s*["']([a-z]+\.[a-z0-9-]+)["']/g)) declared.add(match[1]!)
    }
    expect(declared.size).toBeGreaterThan(10)
    for (const id of declared) expect(findEntry(id), id).not.toBeNull()
  })

  it('every screenshot the manual shows is a real capture on disk', () => {
    const shots = [...ENTRIES.values()].map(({ entry }) => entry.shot).filter(Boolean)
    expect(shots.length).toBeGreaterThan(8)
    for (const shot of shots) expect(existsSync(join(SHOTS, `${shot}.jpg`)), `${shot}.jpg (make manual-shots)`).toBe(true)
  })
})

describe('manual search', () => {
  const index = buildIndex(textOf)

  it('ignores accents and case, and ranks titles first', () => {
    const results = search(index, 'SINCOPA').map((doc) => doc.id)
    expect(results[0]).toBe('glossary.syncopation')
    expect(results).toContain('chart.rhythm')
    expect(search(index, 'bucle')[0]!.id).toBe('control.loop')
  })

  it('needs every word, and returns nothing for noise', () => {
    expect(search(index, 'continuar escucha')[0]!.id).toBe('guide.continue')
    expect(search(index, 'zzzz qqqq')).toEqual([])
    expect(search(index, 'a')).toEqual([])
  })
})
