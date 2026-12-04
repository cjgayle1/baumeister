import assert from 'node:assert/strict'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { test } from 'node:test'
import { BACKGROUND, expandHome, renderJob } from '../src/headless.ts'
import type { Camera, ImageBudget, Job, JobResult } from '../src/job.ts'
import { decodePng, type Image } from '../src/png.ts'
import { loadNodeResources } from '../src/node-resources.ts'
import { MIN_SIDE, sideFor } from '../src/view.ts'

const PACKAGE = fileURLToPath(new URL('..', import.meta.url))
const BUDGET_BYTES = 500 * 1024
const HUT_SIDE = 693
const HUT_SIZE: [number, number, number] = [9, 5, 10]
const IMAGE: ImageBudget = { pixels_per_block: 48, max_side: 1024, budget_bytes: BUDGET_BYTES }
const ISO: Camera = { kind: 'iso', azimuth: 45, elevation: 30 }
const TOP: Camera = { kind: 'top', azimuth: 0, elevation: 90 }
const SECTION: Camera = { kind: 'section', azimuth: 0, elevation: 0 }
const MAGENTA: [number, number, number] = [255, 0, 255]
const HALVED_BUDGET = 150000
const BELL_BODY = 'minecraft:entity/bell/bell_body'
const LEGACY_SHEETS = [
  'minecraft:entity/bed/red',
  'minecraft:entity/signs/hanging/oak',
  'minecraft:entity/signs/oak',
]

const FURNISHINGS = [
  'minecraft:red_bed[facing=north,occupied=false,part=foot]',
  'minecraft:oak_sign[rotation=0,waterlogged=false]',
  'minecraft:oak_hanging_sign[attached=false,rotation=0,waterlogged=false]',
  'minecraft:bell[attachment=floor,facing=north,powered=false]',
]

function fixture(name: string): Job {
  return JSON.parse(readFileSync(join(PACKAGE, 'fixtures', name), 'utf8')) as Job
}

const job = fixture('hut_iso_045.job.json')
const cacheIsMissing = !existsSync(join(expandHome(job.assets_root), 'blockstates'))
const message = `asset cache for ${job.drop} is empty; run: uv run baumeister assets fetch`
const required = process.env.BAUMEISTER_REQUIRE_ASSETS !== undefined
const skip = cacheIsMissing && !required ? message : false

function run(which: Job): Promise<JobResult> {
  if (cacheIsMissing) assert.fail(message)
  return renderJob(which, { outDir: mkdtempSync(join(tmpdir(), 'baumeister-render-')) })
}

const cached = new Map<string, Promise<JobResult>>()

function once(name: string): Promise<JobResult> {
  const already = cached.get(name)
  if (already !== undefined) return already
  const result = run(fixture(name))
  cached.set(name, result)
  return result
}

function imageOf(result: JobResult, name: string): Image {
  const view = result.views.find((each) => each.name === name)
  assert.ok(view !== undefined, `no view named ${name} in the result`)
  return decodePng(readFileSync(view.file))
}

function at(image: Image, x: number, y: number): [number, number, number, number] {
  const offset = (y * image.width + x) * 4
  return [
    image.data[offset],
    image.data[offset + 1],
    image.data[offset + 2],
    image.data[offset + 3],
  ]
}

function isBackground(image: Image, offset: number): boolean {
  return (
    image.data[offset] === BACKGROUND.r &&
    image.data[offset + 1] === BACKGROUND.g &&
    image.data[offset + 2] === BACKGROUND.b
  )
}

function backgroundFraction(image: Image): number {
  let seen = 0
  for (let offset = 0; offset < image.data.length; offset += 4) {
    if (isBackground(image, offset)) seen += 1
  }
  return seen / (image.width * image.height)
}

function meanOfBuild(image: Image): [number, number, number] {
  let red = 0
  let green = 0
  let blue = 0
  let seen = 0
  for (let offset = 0; offset < image.data.length; offset += 4) {
    if (isBackground(image, offset)) continue
    red += image.data[offset]
    green += image.data[offset + 1]
    blue += image.data[offset + 2]
    seen += 1
  }
  assert.ok(seen > 0, 'the picture is entirely background')
  return [Math.round(red / seen), Math.round(green / seen), Math.round(blue / seen)]
}

function holds(image: Image, colour: [number, number, number]): boolean {
  for (let offset = 0; offset < image.data.length; offset += 4) {
    if (
      image.data[offset] === colour[0] &&
      image.data[offset + 1] === colour[1] &&
      image.data[offset + 2] === colour[2]
    ) {
      return true
    }
  }
  return false
}

function furnished(): Job {
  const base = fixture('placeholder.job.json')
  return {
    ...base,
    views: [
      {
        ...base.views[0],
        size: [FURNISHINGS.length, 1, 1],
        palette: ['minecraft:air', ...FURNISHINGS],
        blocks: FURNISHINGS.map(
          (_, at) => [at, 0, 0, at + 1] as [number, number, number, number],
        ),
      },
    ],
  }
}

function nameOf(state: string): string {
  return state.split('[')[0]
}

test('the job writes a png named after its view, sized to the build', { skip }, async () => {
  const result = await once('hut_iso_045.job.json')
  const image = imageOf(result, 'iso_045')
  assert.equal(result.views.length, 1)
  assert.ok(result.views[0].file.endsWith('iso_045.png'))
  assert.ok(existsSync(result.views[0].file))
  assert.deepEqual([image.width, image.height], [HUT_SIDE, HUT_SIDE])
  assert.deepEqual(result.views[0].pixels, [HUT_SIDE, HUT_SIDE])
})

test('the png is inside the per-image byte budget', { skip }, async () => {
  const result = await once('hut_iso_045.job.json')
  assert.ok(
    result.views[0].bytes < BUDGET_BYTES,
    `${result.views[0].bytes} bytes is over the ${BUDGET_BYTES} byte budget`,
  )
  assert.equal(result.views[0].downscales, 0)
})

test('the picture is not blank', { skip }, async () => {
  const image = imageOf(await once('hut_iso_045.job.json'), 'iso_045')
  const fraction = backgroundFraction(image)
  assert.ok(fraction < 0.95, `background covers ${fraction} of the image`)
  assert.ok(fraction > 0.1, `background covers only ${fraction} of the image`)
  const colours = new Set<number>()
  for (let offset = 0; offset < image.data.length; offset += 4) {
    colours.add(
      (image.data[offset] << 16) | (image.data[offset + 1] << 8) | image.data[offset + 2],
    )
  }
  assert.ok(colours.size > 32, `only ${colours.size} distinct colours`)
})

test('the background is the flat opaque colour the ledger fixed', { skip }, async () => {
  const image = imageOf(await once('hut_iso_045.job.json'), 'iso_045')
  assert.deepEqual(at(image, 0, 0), [BACKGROUND.r, BACKGROUND.g, BACKGROUND.b, 255])
  assert.deepEqual(at(image, image.width - 1, image.height - 1), [
    BACKGROUND.r,
    BACKGROUND.g,
    BACKGROUND.b,
    255,
  ])
})

test('every palette entry in the job drew', { skip }, async () => {
  const result = await once('hut_iso_045.job.json')
  assert.deepEqual(result.unrendered, [])
  assert.deepEqual(result.untextured, [])
  assert.equal(result.views[0].placeholders, 0)
})

test('the same job rendered twice on one machine is byte identical', { skip }, async () => {
  const first = await run(fixture('hut_iso_045.job.json'))
  const second = await run(fixture('hut_iso_045.job.json'))
  assert.notEqual(first.views[0].file, second.views[0].file)
  assert.deepEqual(readFileSync(first.views[0].file), readFileSync(second.views[0].file))
})

test('the compass pins which way every named camera faces', { skip }, async () => {
  const result = await once('compass.job.json')
  const top = imageOf(result, 'top')
  const cell = Math.round(top.width / 8)
  const middle = Math.round(top.width / 2)
  const east = at(top, top.width - cell, middle)
  const north = at(top, middle, cell)
  const south = at(top, middle, top.height - cell)

  assert.ok(east[0] > 200 && east[1] > 180 && east[2] < 120, `east edge is ${east}, not gold`)
  assert.ok(north[0] > 90 && north[2] < 60, `north edge is ${north}, not redstone`)
  assert.ok(south[2] > south[0] + 60, `south edge is ${south}, not lapis`)

  const facingNorth = meanOfBuild(imageOf(result, 'sec_z06_s'))
  const facingWest = meanOfBuild(imageOf(result, 'sec_x06_e'))

  assert.ok(
    facingNorth[2] > facingNorth[0] + 40,
    `azimuth 0 shows ${facingNorth}, which is not the lapis edge face on`,
  )
  assert.ok(
    facingWest[0] > facingWest[2] + 40,
    `azimuth 90 shows ${facingWest}, which is not the gold edge face on`,
  )
})

test('a block with no drawable model is a magenta cube and a line in unrendered', { skip }, async () => {
  const result = await once('placeholder.job.json')

  assert.deepEqual(result.unrendered, ['minecraft:chest', 'minecraft:not_a_block'])
  assert.ok(!result.unrendered.includes('minecraft:air'))
  assert.equal(result.views[0].placeholders, 2)
  assert.ok(holds(imageOf(result, 'iso_045'), MAGENTA), 'no pure #FF00FF anywhere in the picture')
})

test('a bed, a sign and a bell draw with their own textures', { skip }, async () => {
  const result = await run(furnished())
  const named = new Set(result.untextured.map((row) => row.block))

  for (const state of FURNISHINGS) {
    const name = nameOf(state)
    assert.ok(!named.has(name), `${name} is on untextured, so something it asks for went missing`)
    assert.ok(!result.unrendered.includes(name), `${name} has no drawable model in this drop`)
  }
})

test('the blank tile covers the legacy sheets and nothing the drop ships', { skip }, async () => {
  const loaded = await loadNodeResources(expandHome(fixture('placeholder.job.json').assets_root), [
    ...FURNISHINGS,
  ])

  assert.deepEqual(loaded.blanked, LEGACY_SHEETS)
  assert.ok(
    !loaded.blanked.includes(BELL_BODY),
    `${BELL_BODY} is blanked, but drop 26.2 ships it and the atlas should hold the picture`,
  )
  assert.deepEqual(loaded.untextured, [])
})

test('a block with no model at all is never also on untextured', { skip }, async () => {
  const result = await once('placeholder.job.json')

  assert.deepEqual(result.untextured, [])
  assert.ok(result.unrendered.includes('minecraft:chest'))
})

test('the lists are sorted, so one job gives one result', { skip }, async () => {
  const result = await run(furnished())
  const blocks = result.untextured.map((row) => row.block)
  const loaded = await loadNodeResources(expandHome(fixture('placeholder.job.json').assets_root), [
    ...FURNISHINGS,
  ])

  assert.deepEqual(blocks, [...blocks].sort())
  for (const row of result.untextured) {
    assert.deepEqual(row.textures, [...row.textures].sort())
  }
  assert.deepEqual(result.unrendered, [...result.unrendered].sort())
  assert.deepEqual(loaded.blanked, [...loaded.blanked].sort())
})

test('the atlas is built once for the whole job', { skip }, async () => {
  const result = await once('compass.job.json')

  assert.equal(result.atlas.builds, 1)
  assert.ok(result.atlas.sprites > 0, 'the atlas holds no sprites')
  assert.equal(result.views.length, 4)
  assert.ok(result.views.every((view) => view.ms >= 0))
  assert.ok(result.ms >= result.atlas.ms)
})

test('the image side comes from the camera frame and the budget', () => {
  assert.equal(sideFor(HUT_SIZE, ISO, IMAGE), HUT_SIDE)
  assert.equal(sideFor(HUT_SIZE, TOP, IMAGE), 528)
  assert.equal(sideFor(HUT_SIZE, SECTION, IMAGE), 480)
  assert.equal(sideFor(HUT_SIZE, ISO, { ...IMAGE, pixels_per_block: 1000 }), IMAGE.max_side)
  assert.equal(sideFor([1, 1, 1], ISO, { ...IMAGE, pixels_per_block: 1 }), MIN_SIDE)
})

test('two views of one build in one frame overlay pixel for pixel', { skip }, async () => {
  const whole = fixture('hut_iso_045.job.json')
  const clipped: Job = {
    ...whole,
    views: [
      whole.views[0],
      {
        ...whole.views[0],
        name: 'cut',
        blocks: whole.views[0].blocks.filter(([, y]) => y < 4),
      },
    ],
  }
  const result = await run(clipped)

  assert.ok(clipped.views[1].blocks.length < clipped.views[0].blocks.length)
  assert.deepEqual(result.views[0].pixels, result.views[1].pixels)
  assert.notDeepEqual(
    readFileSync(result.views[0].file),
    readFileSync(result.views[1].file),
  )
})

test('an image over the byte budget is halved until it fits', { skip }, async () => {
  const tight = fixture('hut_iso_045.job.json')
  const result = await run({ ...tight, image: { ...tight.image, budget_bytes: HALVED_BUDGET } })
  const view = result.views[0]

  assert.equal(view.downscales, 1)
  assert.ok(view.bytes < HALVED_BUDGET, `${view.bytes} bytes is over the ${HALVED_BUDGET} budget`)
  assert.deepEqual(view.pixels, [HUT_SIDE >> 1, HUT_SIDE >> 1])
})

test('a job pointed at an empty asset cache is refused before anything is drawn', async () => {
  const lost: Job = { ...fixture('hut_iso_045.job.json'), assets_root: '/nowhere/minecraft' }

  await assert.rejects(() => renderJob(lost), /no blockstates under \/nowhere\/minecraft/)
})

test('a job written against the old schema is refused by number', async () => {
  const stale = { ...fixture('hut_iso_045.job.json'), schema: 1 } as unknown as Job

  await assert.rejects(() => renderJob(stale), /schema 1 is not 2/)
})

test('only the context module reaches for the gl binding', () => {
  const importsGl = /from\s*'gl'/
  const sources = ['src', 'test'].flatMap((directory) =>
    readdirSync(join(PACKAGE, directory))
      .filter((name) => name.endsWith('.ts'))
      .map((name) => `${directory}/${name}`),
  )
  const reaching = sources.filter((path) =>
    importsGl.test(readFileSync(join(PACKAGE, path), 'utf8')),
  )
  assert.deepEqual(reaching, ['src/context.ts'])
})

test('a missing primary model uses a placeholder without reading a corrupt secondary model', async () => {
  const assets = mkdtempSync(join(tmpdir(), 'baumeister-models-'))
  mkdirSync(join(assets, 'blockstates'))
  mkdirSync(join(assets, 'models', 'block'), { recursive: true })
  writeFileSync(join(assets, 'blockstates', 'test_block.json'), JSON.stringify({
    multipart: [
      { apply: { model: 'minecraft:block/missing' } },
      { apply: { model: 'minecraft:block/corrupt' } },
    ],
  }))
  writeFileSync(join(assets, 'models', 'block', 'corrupt.json'), '{')
  const base = fixture('placeholder.job.json')
  const result = await renderJob({
    ...base,
    assets_root: assets,
    views: [{
      ...base.views[0],
      size: [1, 1, 1],
      palette: ['minecraft:air', 'minecraft:test_block'],
      blocks: [[0, 0, 0, 1]],
    }],
  }, { outDir: mkdtempSync(join(tmpdir(), 'baumeister-render-')) })
  assert.equal(result.views[0].placeholders, 1)
  assert.ok(holds(imageOf(result, result.views[0].name), MAGENTA))
})
