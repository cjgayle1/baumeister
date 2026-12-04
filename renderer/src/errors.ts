import { SCHEMA } from './job.ts'
import type { ErrorKind, JobFailure } from './job.ts'

export const SILENT = 'the renderer stopped and said nothing'

const CAUSE_DEPTH = 8

export class RenderError extends Error {
  readonly kind: ErrorKind
  readonly view: string | undefined

  constructor(kind: ErrorKind, message: string, view?: string, options?: { cause?: unknown }) {
    super(message, options)
    this.name = 'RenderError'
    this.kind = kind
    this.view = view
  }
}

export function messageOf(thrown: unknown): string {
  const text = textOf(thrown)
  return text === '' ? SILENT : text
}

// Total by construction: whatever it is handed, it returns a failure and never throws, because
// the thing it exists to prevent is a reason that does not arrive.
export function failureOf(thrown: unknown): JobFailure {
  try {
    const known = thrown instanceof RenderError ? thrown : undefined
    const error: JobFailure['error'] = {
      kind: known?.kind ?? 'renderer',
      message: messageOf(thrown),
    }
    if (known?.view !== undefined) error.view = known.view
    const stack = stackOf(thrown, CAUSE_DEPTH)
    if (stack !== undefined) error.stack = stack
    return { schema: SCHEMA, ok: false, error }
  } catch {
    return { schema: SCHEMA, ok: false, error: { kind: 'renderer', message: SILENT } }
  }
}

function textOf(thrown: unknown): string {
  try {
    const message = thrown instanceof Error ? thrown.message : String(thrown)
    return typeof message === 'string' ? message.trim() : ''
  } catch {
    return ''
  }
}

function stackOf(thrown: unknown, depth: number): string | undefined {
  try {
    if (depth <= 0 || !(thrown instanceof Error)) return undefined
    const cause = stackOf(thrown.cause, depth - 1)
    if (cause !== undefined) return cause
    return typeof thrown.stack === 'string' && thrown.stack !== '' ? thrown.stack : undefined
  } catch {
    return undefined
  }
}
