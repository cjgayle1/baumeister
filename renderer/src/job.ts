export const SCHEMA = 2

export type Job = {
  schema: 2
  assets_root: string
  drop: string
  out_dir: string
  source?: string
  image: ImageBudget
  views: JobView[]
}

export type ImageBudget = {
  pixels_per_block: number
  max_side: number
  budget_bytes: number
}

export type Camera = { kind: 'iso' | 'top' | 'section'; azimuth: number; elevation: number }

export type JobView = {
  name: string
  camera: Camera
  size: [number, number, number]
  palette: string[]
  blocks: [number, number, number, number][]
}

export type Untextured = {
  block: string
  textures: string[]
}

export type ViewResult = {
  name: string
  file: string
  pixels: [number, number]
  bytes: number
  ms: number
  placeholders: number
  downscales: number
}

export type JobResult = {
  schema: 2
  ok: true
  renderer: string
  deepslate: string
  drop: string
  atlas: { ms: number; sprites: number; builds: number }
  unrendered: string[]
  untextured: Untextured[]
  views: ViewResult[]
  ms: number
}

export type ErrorKind = 'job' | 'assets' | 'view' | 'renderer'

export type JobFailure = {
  schema: 2
  ok: false
  error: {
    kind: ErrorKind
    message: string
    view?: string
    stack?: string
  }
}

export type JobOutcome = JobResult | JobFailure
