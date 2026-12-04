import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { BlockState, Structure } from 'deepslate'
import { createRenderContext, destroyRenderContext } from './context.ts'
import type { StackGLContext } from './context.ts'
import { RenderError, failureOf, messageOf } from './errors.ts'
import { SCHEMA } from './job.ts'
import type { ImageBudget, Job, JobResult, JobView, ViewResult } from './job.ts'
import { encodePng, halve, type Image } from './png.ts'
import { loadNodeResources } from './node-resources.ts'
import type { LoadedResources } from './resources.ts'
import { BACKGROUND, MIN_SIDE, OrthographicStructureRenderer, cameraView, sideFor } from './view.ts'

export { BACKGROUND } from './view.ts'

type PackageJson = { version: string; dependencies: Record<string, string> }

const manifest = JSON.parse(
  readFileSync(new URL('../package.json', import.meta.url), 'utf8'),
) as PackageJson

export async function renderJob(job: Job, options: { outDir?: string } = {}): Promise<JobResult> {
  if (job.schema !== SCHEMA) {
    throw new RenderError(
      'job',
      `job schema ${job.schema} is not ${SCHEMA}: rewrite the job file against src/job.ts`,
    )
  }
  const started = performance.now()
  const assetsRoot = expandHome(job.assets_root)
  if (!existsSync(join(assetsRoot, 'blockstates'))) {
    throw new RenderError(
      'assets',
      `no blockstates under ${assetsRoot}: fill the asset cache with "uv run baumeister assets fetch"`,
    )
  }
  const outDir = resolve(options.outDir ?? job.out_dir)
  mkdirSync(outDir, { recursive: true })
  const atlasStarted = performance.now()
  const loaded = await loadNodeResources(assetsRoot, union(job.views))
  const atlas = {
    ms: Math.round(performance.now() - atlasStarted),
    sprites: loaded.sprites,
    builds: 1,
  }
  const views = job.views.map((view) => renderView(view, loaded, job.image, outDir))
  return {
    schema: SCHEMA,
    ok: true,
    renderer: manifest.version,
    deepslate: manifest.dependencies.deepslate,
    drop: job.drop,
    atlas,
    unrendered: loaded.unrendered,
    untextured: loaded.untextured,
    views,
    ms: Math.round(performance.now() - started),
  }
}

export function expandHome(path: string): string {
  return path.startsWith('~/') ? join(homedir(), path.slice(2)) : path
}

function union(views: JobView[]): string[] {
  return [...new Set(views.flatMap((view) => view.palette))]
}

function placeholdersIn(view: JobView, unrendered: string[]): number {
  const undrawable = new Set(unrendered)
  const magenta = view.palette.map((state) =>
    undrawable.has(BlockState.parse(state).getName().toString()),
  )
  return view.blocks.filter(([, , , index]) => magenta[index]).length
}

function renderView(
  view: JobView,
  loaded: LoadedResources,
  budget: ImageBudget,
  outDir: string,
): ViewResult {
  try {
    const started = performance.now()
    const side = sideFor(view.size, view.camera, budget)
    const structure = new Structure(
      view.size,
      view.palette.map((state) => BlockState.parse(state)),
      view.blocks.map(([x, y, z, state]) => ({
        pos: [x, y, z] as [number, number, number],
        state,
      })),
    )
    const gl = createRenderContext(side, side)
    let image: Image
    try {
      const renderer = new OrthographicStructureRenderer(gl, structure, loaded.resources, {
        useInvisibleBlockBuffer: false,
      })
      const { view: viewMatrix, frame } = cameraView(view.size, view.camera)
      renderer.setFrame(frame)
      gl.clearColor(BACKGROUND.r / 255, BACKGROUND.g / 255, BACKGROUND.b / 255, 1)
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
      renderer.drawStructure(viewMatrix)
      gl.finish()
      image = readImage(gl)
    } finally {
      destroyRenderContext(gl)
    }
    let encoded = encodePng(image)
    let downscales = 0
    while (encoded.length > budget.budget_bytes && image.width > MIN_SIDE) {
      image = halve(image)
      encoded = encodePng(image)
      downscales += 1
    }
    const file = join(outDir, `${view.name}.png`)
    writeFileSync(file, encoded)
    return {
      name: view.name,
      file,
      pixels: [image.width, image.height],
      bytes: encoded.length,
      ms: Math.round(performance.now() - started),
      placeholders: placeholdersIn(view, loaded.unrendered),
      downscales,
    }
  } catch (thrown) {
    throw new RenderError('view', messageOf(thrown), view.name, { cause: thrown })
  }
}

function readImage(gl: StackGLContext): Image {
  const width = gl.drawingBufferWidth
  const height = gl.drawingBufferHeight
  const buffer = new Uint8Array(width * height * 4)
  gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, buffer)
  const data = new Uint8ClampedArray(width * height * 4)
  const stride = width * 4
  for (let row = 0; row < height; row += 1) {
    data.set(buffer.subarray((height - 1 - row) * stride, (height - row) * stride), row * stride)
  }
  return { width, height, data }
}

async function main(argv: string[]): Promise<number> {
  const jobPath = argv[0]
  if (jobPath === undefined) {
    return report(new RenderError('job', 'usage: node src/headless.ts <job file>'), 2)
  }
  try {
    const job = JSON.parse(readFileSync(jobPath, 'utf8')) as Job
    process.stdout.write(`${JSON.stringify(await renderJob(job))}\n`)
    return 0
  } catch (thrown) {
    return report(thrown, 1)
  }
}

function report(thrown: unknown, code: number): number {
  const failure = failureOf(thrown)
  process.stdout.write(`${JSON.stringify(failure)}\n`)
  process.stderr.write(`${failure.error.stack ?? failure.error.message}\n`)
  return code
}

if (process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = await main(process.argv.slice(2))
}
