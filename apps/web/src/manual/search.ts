/** Manual search: accent and case insensitive, every word must appear, title matches rank first. */
import { GLOSSARY, SECTIONS } from './content'

export interface SearchDoc {
  id: string
  sectionId: string
  title: string
  text: string
}

/** Reads a text by key; lists (steps) come joined. Injected so the index can be built without vue-i18n in tests. */
export type TextOf = (key: string) => string

export function normalize(value: string): string {
  return value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

export function buildIndex(textOf: TextOf): SearchDoc[] {
  const entries = SECTIONS.flatMap((section) => section.entries.map((entry) => {
    const base = `manual.entries.${entry.id}`
    const parts = ['short', ...entry.fields].map((field) => textOf(`${base}.${field}`))
    return { id: entry.id, sectionId: section.id, title: textOf(`${base}.title`), text: parts.join(' ') }
  }))
  const terms = GLOSSARY.map((term) => {
    const base = `manual.glossary.terms.${term}`
    return { id: `glossary.${term}`, sectionId: 'glossary', title: textOf(`${base}.es`), text: `${textOf(`${base}.en`)} ${textOf(`${base}.definition`)}` }
  })
  return [...entries, ...terms]
}

function score(doc: SearchDoc, words: string[]): number {
  const title = normalize(doc.title)
  const text = normalize(doc.text)
  let total = 0
  for (const word of words) {
    if (title.includes(word)) total += title.startsWith(word) ? 4 : 3
    else if (text.includes(word)) total += 1
    else return 0
  }
  return total
}

export function search(docs: SearchDoc[], query: string, limit = 20): SearchDoc[] {
  const words = normalize(query).split(/\s+/).filter((word) => word.length > 1)
  if (!words.length) return []
  return docs
    .map((doc) => ({ doc, value: score(doc, words) }))
    .filter((item) => item.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, limit)
    .map((item) => item.doc)
}
