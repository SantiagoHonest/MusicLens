/** Real-interface scenarios of the research laboratory (identity, sessions, mentor flows). Requires `make fixtures`. */
import { expect, test, type Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { resolve } from 'node:path'

const AUDIO = resolve(import.meta.dirname, '../../../fixtures/generated/aba/mix.wav')

test.skip(!existsSync(AUDIO), 'Run `make fixtures` first')
test.setTimeout(60_000)

async function importWithoutContext(page: Page): Promise<string> {
  await page.goto('/')
  await page.getByRole('button', { name: 'Importar canción' }).first().click()
  await page.getByTestId('file-input').setInputFiles(AUDIO)
  await page.getByText('Ligero').click()
  await page.getByRole('button', { name: 'Importar y analizar' }).click()
  await expect(page).toHaveURL(/\/song\//)
  return page.url().split('/song/')[1]!.split(/[?#]/)[0]!
}

test('scenario A: import first, identify the work afterwards without touching the analysis', async ({ page, request }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  const projectId = await importWithoutContext(page)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })
  const before = await (await request.get(`/api/v1/projects/${projectId}/tracks`)).json()

  await page.getByTestId('open-identity').click()
  await expect(page.getByText('Datos técnicos observados')).toBeVisible()
  await page.getByTestId('identity-work-title').fill('Says')
  await page.getByTestId('identity-artist').fill('Nils Frahm')
  await page.getByLabel('Álbum').fill('Spaces')
  await page.getByLabel('Año').fill('2013')
  await page.getByRole('dialog').getByRole('button', { name: 'Guardar' }).click()

  // The header and the library show the work, and the stored identity records who confirmed it.
  await expect(page.getByTestId('open-identity')).toHaveText('Says')
  const identity = await (await request.get(`/api/v1/projects/${projectId}/identity`)).json()
  expect(identity).toMatchObject({ workTitle: 'Says', album: 'Spaces', year: 2013 })
  expect(identity.provenance.work_title.status).toBe('confirmed')
  expect(identity.observed.importSource).toBe('file')

  // The analysis is the same one: identity never reaches it.
  const after = await (await request.get(`/api/v1/projects/${projectId}/tracks`)).json()
  expect(after).toEqual(before)

  await page.goto('/')
  await expect(page.getByRole('row').filter({ hasText: 'Says' }).first()).toBeVisible()
  expect(errors).toEqual([])
})

const ROOT = resolve(import.meta.dirname, '../../..')

/** Play the mentor: the same MCP tools Claude Code would call, over stdio, against this test's data folder. */
/** The parts of the answers these scenarios read. */
interface MentorReply {
  session: { id: string; context: { id: string }[] }
  investigation: { id: string; origin: string }
  hypothesis: { id: string }
}

function mentor(tool: string, args: Record<string, unknown>): MentorReply {
  try {
    const output = execFileSync(`${ROOT}/.venv/bin/python`, [`${ROOT}/scripts/mentor_call.py`, tool, JSON.stringify(args)], {
      env: { ...process.env, MUSICLENS_DATA_DIR: process.env.E2E_DATA_DIR!, MUSICLENS_PORT: '8799' }, // the test server, never a real app
      encoding: 'utf8',
    })
    return JSON.parse(output) as MentorReply
  } catch (error) {
    // The tool's own message (printed on stdout) is what explains a refused call.
    throw new Error(`${tool} failed: ${(error as { stdout?: string }).stdout ?? String(error)}`)
  }
}

test('scenario B: the mentor prepares the study first, the user records, the investigation continues', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  const prepared = mentor('create_research_session', {
    title: 'Says: desarrollo horizontal', learningGoal: 'Entender cómo crece una idea repetitiva',
    expected: { work_title: 'Says', artist: 'Nils Frahm' },
    context: [{ text: 'El tempo ronda los 110 ppm', kind: 'user', source: 'Lo dice el usuario', limitations: 'De memoria' }],
    questions: ['¿Qué cambia mientras el patrón se repite?'],
  })
  const sessionId = prepared.session.id
  const contextId = prepared.session.context[0]!.id

  // The recording is not there yet: the library shows what is waiting and the user chooses explicitly.
  await page.goto('/')
  const waiting = page.getByTestId('waiting-sessions')
  await expect(waiting).toContainText('Says: desarrollo horizontal')
  await waiting.getByRole('button', { name: 'Importar' }).click()
  await page.getByTestId('file-input').setInputFiles(AUDIO)
  await expect(page.getByTestId('session-picker').locator('select')).toHaveValue(sessionId)
  await expect(page.getByRole('textbox', { name: 'Título', exact: true })).toHaveValue('Says') // prefilled, editable
  await page.getByText('Ligero').click()
  await page.getByRole('button', { name: 'Importar y analizar' }).click()
  await expect(page).toHaveURL(/\/song\//)
  const projectId = page.url().split('/song/')[1]!.split(/[?#]/)[0]!
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })

  // The association is visible in the research tab; the mentor's expectations wait as suggestions.
  await page.getByRole('button', { name: 'Abrir panel de estudio' }).click()
  await page.getByRole('tab', { name: 'Investigar' }).click()
  const panel = page.getByTestId('research-panel')
  await expect(panel).toContainText('Says: desarrollo horizontal')
  await expect(panel).toContainText('En curso')
  await expect(panel).toContainText('Contexto externo')
  await expect(panel).toContainText('no prueba nada sobre el audio')

  // The mentor investigates through MCP: a context-assisted check, then a hypothesis with its evidence.
  const investigation = mentor('request_musical_investigation', {
    projectId, analyzer: 'tempo-check', params: { bpm: 110 }, sessionId, contextRefs: [contextId],
    purpose: '¿Muestra el audio los 110 ppm que se dicen?',
  })
  expect(investigation.investigation.origin).toBe('context-assisted')
  const hypothesis = mentor('create_musical_hypothesis', {
    claim: 'El pulso es estable alrededor de 110 ppm', question: '¿Es estable el pulso?', sessionId,
    start: 5, end: 15, alternatives: ['Hay un rubato leve en B'],
  }).hypothesis
  mentor('attach_hypothesis_evidence', {
    hypothesisId: hypothesis.id, direction: 'supports', kind: 'investigation', ref: investigation.investigation.id,
    note: 'Periodicidad compatible',
  })
  mentor('update_musical_hypothesis', { hypothesisId: hypothesis.id, status: 'partially-supported', reason: 'Solo lectura asistida' })

  const card = panel.getByTestId('hypothesis')
  await expect(card).toContainText('El pulso es estable alrededor de 110 ppm', { timeout: 15_000 })
  await expect(card).toContainText('Parcialmente respaldada')
  await expect(card).toContainText('incluye evidencia asistida por contexto')
  await expect(panel).toContainText('Asistida por contexto')

  if (process.env.SHOTS_DIR) await page.screenshot({ path: `${process.env.SHOTS_DIR}/research-panel.png` })

  // The user listens to the region (their action starts the sound), notes what they hear and reviews.
  await card.getByRole('button', { name: /Escuchar el fragmento/ }).click()
  await expect(page.getByRole('button', { name: 'Pausa' })).toBeVisible()
  await page.getByRole('button', { name: 'Pausa' }).click()
  await card.getByLabel('Tus observaciones').fill('Lo noto más firme en la segunda mitad')
  await card.getByRole('button', { name: 'Anotar' }).click()
  await card.getByRole('button', { name: 'Marcar como revisada por mí' }).click()
  await expect(card).toContainText('Revisada por el usuario')

  // The suggestions the mentor expected reach the identity dialog, to accept or discard.
  await page.getByTestId('open-identity').click()
  const dialog = page.getByRole('dialog', { name: 'Identidad de la obra' })
  await expect(dialog).toContainText('Sugerencias pendientes')
  await dialog.getByRole('button', { name: 'Aceptar' }).first().click()
  await dialog.getByRole('button', { name: 'Guardar' }).click()
  const identity = await (await page.request.get(`/api/v1/projects/${projectId}/identity`)).json()
  expect(identity.provenance.work_title.source).toContain('accepted:')
  expect(errors).toEqual([])
})

interface ValidationReply {
  presented: boolean
  heard: boolean
  auditoryAccess: { access: string }
  hypothesis: { id: string }
}

test('scenario E: the mentor prepares an A/B listening, the user decides when it sounds, and answers', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  const projectId = await importWithoutContext(page)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({ timeout: 90_000 })

  const session = mentor('create_research_session', { title: 'Escucha A/B', projectId }).session
  const hypothesis = mentor('create_musical_hypothesis', {
    claim: 'La segunda sección es más densa', question: '¿Qué cambia entre A y B?', sessionId: session.id, projectId,
    start: 20, end: 30,
  }).hypothesis

  // The mentor prepares the listening: only the question reaches the user, and nothing sounds yet.
  const prepared = mentor('prepare_auditory_validation', {
    hypothesisId: hypothesis.id, question: '¿Cuántas capas oyes en cada fragmento?',
    regions: [{ label: 'A', start: 2, end: 8 }, { label: 'B', start: 22, end: 28 }],
  }) as unknown as ValidationReply
  expect(prepared.presented).toBe(true)
  expect(prepared.heard).toBe(false)
  expect(prepared.auditoryAccess.access).toBe('unknown') // the mentor never declared it, so it cannot claim to have heard

  const scenePanel = page.getByText('¿Cuántas capas oyes en cada fragmento?')
  await expect(scenePanel).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('La segunda sección es más densa')).toHaveCount(0) // the claim is not leaked as the answer
  await expect(page.getByRole('button', { name: 'Pausa' })).toHaveCount(0)

  // The user starts the listening, can stop it, and the steps A and B are in the scene.
  await expect(page.getByRole('listitem').filter({ hasText: /^A/ }).first()).toBeVisible()
  await expect(page.getByRole('listitem').filter({ hasText: /^B/ }).first()).toBeVisible()
  await page.getByRole('button', { name: 'Escuchar', exact: true }).first().click()
  await expect(page.getByRole('button', { name: 'Pausa' })).toBeVisible({ timeout: 10_000 })
  await page.getByRole('button', { name: 'Pausa' }).click()

  // The validation is recorded on the hypothesis; the user's answer is what closes it.
  const stored = mentor('get_musical_hypotheses', { hypothesisId: hypothesis.id }) as unknown as {
    hypotheses: { validations: { kind: string }[] }[]
  }
  expect(stored.hypotheses[0]!.validations[0]!.kind).toBe('auditory-listening')
  expect(errors).toEqual([])
})

test('Studio receives a pending MCP lesson and reopens it after the client exits',async ({page})=>{
  const projectId=await importWithoutContext(page)
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({timeout:90000})
  const title='¿Cómo cambia el apoyo?'
  mentor('prepare_presentation',{presentation:{projectId,title,region:{start:1,end:3},interactive:{
    variables:{bass:36},example:{notes:[{beat:0,duration:1,pitches:[36,64]}]},
    blocks:[{type:'PianoKeyboard',bind:'bass',audition:true},{type:'TextExplanation',text:'Bajo {bass}'}],
  }}})
  await page.reload()
  await page.getByRole('button',{name:'Studio 1'}).click()
  const studio=page.getByRole('dialog',{name:'MusicLens Studio'})
  await studio.getByText('Guardar',{exact:true}).click()
  await expect(studio.getByText('Guardada')).toBeVisible()
  await page.reload()
  await page.getByRole('button',{name:'Studio',exact:true}).click()
  await studio.getByText('Abrir',{exact:true}).click()
  await expect(studio.getByText(title)).toBeVisible()
  await studio.getByRole('button',{name:'La',exact:true}).click()
  await expect(studio.getByText('Bajo La')).toBeVisible()
  await studio.getByText('Completar experiencia').click()
  await expect(studio.getByText('Guardada')).toBeVisible()
})

test('Studio compares a mentor revision, accepts a subset and deactivates it',async ({page,request})=>{
  const errors:string[]=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto('/')
  await page.getByRole('button',{name:'Importar canción'}).first().click()
  await page.getByTestId('file-input').setInputFiles(resolve(ROOT,'fixtures/generated/pedagogy/reference.mid'))
  await page.getByText('Ligero').click()
  await page.getByRole('button',{name:'Importar y analizar'}).click()
  await expect(page.getByText(/Analizada|Parcial/).first()).toBeVisible({timeout:90000})
  const projectId=page.url().split('/song/')[1]!.split(/[?#]/)[0]!
  const base='/api/v1/projects/'+projectId
  const tracks=await (await request.get(base+'/tracks')).json() as {key:string;activeSource:string}[]
  const trackKey=tracks.find(t=>t.activeSource && t.key!=='original')!.key
  const path=base+'/notes?track='+encodeURIComponent(trackKey)
  const before=await (await request.get(path)).json()
  mentor('save_analysis_layer',{projectId,draft:{title:'Dos cambios',author:'mentor',operations:[
    {op:'transpose',domain:'notes',trackKey,targets:[before[0].id],semitones:12},
    {op:'remove',domain:'notes',trackKey,targets:[before[1].id]},
  ]}})
  await page.getByRole('button',{name:'Studio',exact:true}).click()
  const studio=page.getByRole('dialog',{name:'MusicLens Studio'})
  await studio.getByText('Comparar',{exact:true}).click()
  await studio.getByText('Superponer').click()
  await expect(studio.locator('svg')).toHaveCount(2)
  await studio.getByText('▶ B · MIDI propuesto').click()
  await expect(studio.getByText('Pausa',{exact:true})).toBeVisible()
  await studio.getByLabel(/Quitar/).uncheck()
  await studio.getByText('Aceptar selección (1)').click()
  await expect(studio.getByText('Desactivar',{exact:true})).toBeVisible()
  await studio.getByText('Desactivar',{exact:true}).click()
  await expect(studio.getByText('Con mis correcciones')).toHaveAttribute('aria-pressed','true')
  expect(await (await request.get(path)).json()).toEqual(before)
  expect(errors).toEqual([])
})
