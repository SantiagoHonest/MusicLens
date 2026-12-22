/** HTTP access to the local API. Every change carries the local token. */
import { ref } from 'vue'

export const followStudio = ref(false)
export const layerSpec = ref('')
export const API = '/api/v1'

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

let tokenRequest: Promise<string> | null = null

export function getToken(): Promise<string> {
  tokenRequest ??= fetch(`${API}/token`)
    .then(async (response) => {
      if (!response.ok) throw new ApiError('No se pudo conectar con MusicLens.', response.status)
      return (await response.json()).token as string
    })
    .catch((error) => {
      tokenRequest = null
      throw error
    })
  return tokenRequest
}

export async function readError(response: Response): Promise<ApiError> {
  const body = await response.json().catch(() => null)
  const detail = body?.detail
  const message = Array.isArray(detail) ? detail.map((item) => item.msg).join('. ') : detail
  return new ApiError(message || `La petición falló (${response.status}).`, response.status)
}

async function request(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<Response> {
  const headers: Record<string, string> = {}
  if (layerSpec.value && /^\/projects\/[^/]+\/(tracks|beats|notes|chords|sections|motifs|analyses|rhythm|region)(?:[/?]|$)/.test(path) && (method === 'GET' || path.includes('/analyses/'))) {
    headers['x-musiclens-layers'] = layerSpec.value
  }
  if (method !== 'GET') headers['x-musiclens-token'] = await getToken()
  if (body !== undefined && !(body instanceof FormData)) headers['content-type'] = 'application/json'
  const payload = body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body)
  let response: Response
  try {
    response = await fetch(API + path, { method, headers, body: payload, signal })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('MusicLens no responde. Comprueba que sigue abierto en el terminal.', 0)
  }
  if (!response.ok) throw await readError(response)
  return response
}

async function asJson<T>(response: Promise<Response>): Promise<T> {
  const result = await response
  return (result.status === 204 ? undefined : await result.json()) as T
}

type Query = Record<string, string | number | null | undefined>

function withQuery(path: string, query?: Query): string {
  const entries = Object.entries(query ?? {}).filter(([, value]) => value !== undefined && value !== null && value !== '')
  return entries.length ? `${path}?${new URLSearchParams(entries.map(([key, value]) => [key, String(value)]))}` : path
}

export const api = {
  get: <T>(path: string, query?: Query) => asJson<T>(request('GET', withQuery(path, query))),
  post: <T>(path: string, body: unknown = {}) => asJson<T>(request('POST', path, body)),
  put: <T>(path: string, body: unknown) => asJson<T>(request('PUT', path, body)),
  patch: <T>(path: string, body: unknown) => asJson<T>(request('PATCH', path, body)),
  remove: (path: string) => asJson<void>(request('DELETE', path)),
  raw: (path: string, body: unknown, signal?: AbortSignal) => request('POST', path, body, signal),
}

/** Upload with progress, which fetch does not report. */
export async function upload<T>(path: string, form: FormData, onProgress: (share: number) => void, method = 'POST'): Promise<T> {
  const token = await getToken()
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(method, API + path)
    xhr.setRequestHeader('x-musiclens-token', token)
    xhr.upload.onprogress = (event) => event.lengthComputable && onProgress(event.loaded / event.total)
    xhr.onerror = () => reject(new ApiError('Se interrumpió la copia del archivo.', 0))
    xhr.onload = () => {
      const body = JSON.parse(xhr.responseText || 'null')
      if (xhr.status < 300) resolve(body as T)
      else reject(new ApiError(body?.detail ?? 'No se pudo importar el archivo.', xhr.status))
    }
    xhr.send(form)
  })
}

/** Save a generated file through the browser. */
export async function download(response: Response, name: string): Promise<void> {
  const url = URL.createObjectURL(await response.blob())
  const link = Object.assign(document.createElement('a'), { href: url, download: name })
  link.click()
  URL.revokeObjectURL(url)
}

/** Read `data:` events from a streamed POST response. */
export async function* readEvents<T>(response: Response): AsyncGenerator<T> {
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += value
    const events = buffer.split('\n\n')
    buffer = events.pop() ?? ''
    for (const event of events) {
      if (event.startsWith('data: ')) yield JSON.parse(event.slice(6)) as T
    }
  }
}
