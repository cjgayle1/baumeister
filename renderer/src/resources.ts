import {
  BlockDefinition,
  BlockModel,
  BlockState,
  Cull,
  Identifier,
  SpecialRenderers,
  TextureAtlas,
  upperPowerOfTwo,
} from 'deepslate'
import type { BlockFlags, Resources } from 'deepslate'
import type { Untextured } from './job.ts'
import type { Image } from './image.ts'

const TILE = 16

export const PLACEHOLDER_SPRITE = 'baumeister:placeholder'
export const PLACEHOLDER_MODEL = 'baumeister:block/placeholder'
export const PLACEHOLDER_RGB = [255, 0, 255] as const

export const BLANK_SPRITE = 'baumeister:blank'
const ENTITY_PREFIX = 'entity/'

const AIR = 'minecraft:air'
const FACES = ['down', 'up', 'north', 'south', 'west', 'east'] as const

export type LoadedResources = {
  resources: Resources
  unrendered: string[]
  untextured: Untextured[]
  blanked: string[]
  sprites: number
}

type ModelElement = { from: number[]; to: number[]; faces?: Record<string, unknown> }

type RawModel = {
  parent?: string
  textures?: Record<string, unknown>
  elements?: ModelElement[]
}

const spriteOf = (value: unknown): string | undefined =>
  typeof value === 'string' ? value : (value as { sprite?: string } | null)?.sprite

const isFullCube = (elements: ModelElement[]): boolean =>
  elements.length === 1 &&
  String(elements[0].from) === '0,0,0' &&
  String(elements[0].to) === '16,16,16' &&
  Object.keys(elements[0].faces ?? {}).length === 6

function placeholderDefinition(): BlockDefinition {
  return BlockDefinition.fromJson({ variants: { '': { model: PLACEHOLDER_MODEL } } })
}

function placeholderModel(): BlockModel {
  return BlockModel.fromJson({
    textures: { all: PLACEHOLDER_SPRITE },
    elements: [
      {
        from: [0, 0, 0],
        to: [16, 16, 16],
        faces: Object.fromEntries(
          FACES.map((face) => [face, { texture: '#all', cullface: face }]),
        ),
      },
    ],
  })
}

type AssetReader = {
  json(path: string): Promise<unknown>
  image(path: string): Promise<Image | null>
}

export async function loadResources(reader: AssetReader, states: string[]): Promise<LoadedResources> {
  const rawModels = new Map<string, RawModel | null>()
  async function chain(id: string): Promise<RawModel[]> {
    const seen = new Set<string>()
    const models: RawModel[] = []
    let next: string | undefined = Identifier.parse(id).toString()
    while (next !== undefined && !seen.has(next)) {
      seen.add(next)
      let raw = rawModels.get(next)
      if (raw === undefined) {
        const path = Identifier.parse(next).path
        raw = await reader.json(`models/${path}.json`) as RawModel | null
        rawModels.set(next, raw)
      }
      if (raw === null) break
      models.push(raw)
      next = raw.parent === undefined ? undefined : Identifier.parse(raw.parent).toString()
    }
    return models
  }

  const parsedStates = states.map((state) => BlockState.parse(state))
  const names = new Map(parsedStates.map((state) => [state.getName().toString(), state.getName()]))
  names.delete(AIR)
  const blockstates = await Promise.all([...names].map(async ([key, name]) => {
    const raw = await reader.json(`blockstates/${name.path}.json`)
    return [key, raw === null ? null : BlockDefinition.fromJson(raw)] as const
  }))
  const definitions = new Map(blockstates)
  const flags = new Map<string, BlockFlags>()
  const modelIds = new Set<string>()
  const undrawable = new Set<string>()

  for (const state of parsedStates) {
    const key = state.getName().toString()
    if (key === AIR || undrawable.has(key)) continue
    const variants = definitions.get(key)?.getModelVariants(state.getProperties()) ?? []
    const drawn =
      variants.length === 0
        ? undefined
        : (await chain(variants[0].model)).find((model) => model.elements !== undefined)
    if (drawn === undefined) {
      undrawable.add(key)
      definitions.set(key, placeholderDefinition())
      flags.set(key, { opaque: true })
      modelIds.add(PLACEHOLDER_MODEL)
      continue
    }
    for (const variant of variants) {
      modelIds.add(Identifier.parse(variant.model).toString())
    }
    if (!flags.has(key)) {
      flags.set(key, { opaque: isFullCube(drawn.elements ?? []) })
    }
  }

  const spriteIds = new Set<string>()
  for (const id of modelIds) {
    if (id === PLACEHOLDER_MODEL) {
      spriteIds.add(PLACEHOLDER_SPRITE)
      continue
    }
    for (const model of await chain(id)) {
      for (const value of Object.values(model.textures ?? {})) {
        const sprite = spriteOf(value)
        if (sprite !== undefined && !sprite.startsWith('#')) {
          spriteIds.add(Identifier.parse(sprite).toString())
        }
      }
    }
  }

  const placeholder = placeholderModel()
  const models = new Map<string, BlockModel | null>()
  let atlas = stubAtlas()
  const resources: Resources = {
    getBlockDefinition: (id) => definitions.get(id.toString()) ?? null,
    getBlockModel: (id) => {
      const key = id.toString()
      if (key === PLACEHOLDER_MODEL) return placeholder
      const cached = models.get(key)
      if (cached !== undefined) return cached
      const raw = rawModels.get(key)
      const model = raw == null ? null : BlockModel.fromJson(raw)
      models.set(key, model)
      model?.flatten(resources)
      return model
    },
    getTextureUV: (id) => atlas.getTextureUV(id),
    getTextureAtlas: () => atlas.getTextureAtlas(),
    getPixelSize: () => atlas.getPixelSize(),
    getBlockFlags: (id) => flags.get(id.toString()) ?? null,
    getBlockProperties: () => null,
    getDefaultBlockProperties: () => null,
  }
  placeholder.flatten(resources)

  const asked = probeSprites(states, resources, undrawable)
  const requested = new Set([...asked.values()].flatMap((ids) => [...ids]))
  const sprites = new Map(await Promise.all(
    [...new Set([...spriteIds, ...requested])].sort().map(async (id) => [
      id, syntheticTile(id) ?? await reader.image(`textures/${Identifier.parse(id).path}.png`),
    ] as const),
  ))
  // deepslate can request legacy block entity sprites absent from the pinned drop.
  const blanked = [...requested].filter((id) =>
    !spriteIds.has(id) && !sprites.get(id) && Identifier.parse(id).path.startsWith(ENTITY_PREFIX),
  ).sort()

  const built = buildAtlas(sprites, spriteIds, blanked)
  atlas = built.atlas
  return {
    resources,
    unrendered: [...undrawable].sort(),
    untextured: untexturedOf(asked, built.placed),
    blanked,
    sprites: built.sprites,
  }
}

function probeSprites(
  states: string[],
  resources: Resources,
  undrawable: Set<string>,
): Map<string, Set<string>> {
  const asked = new Set<string>()
  const recorder: Resources = {
    ...resources,
    getTextureUV: (id) => {
      asked.add(id.toString())
      return resources.getTextureUV(id)
    },
  }
  const byBlock = new Map<string, Set<string>>()
  for (const state of new Set(states)) {
    const parsed = BlockState.parse(state)
    const name = parsed.getName()
    const key = name.toString()
    if (key === AIR || undrawable.has(key)) continue
    asked.clear()
    try {
      const definition = resources.getBlockDefinition(name)
      definition?.getMesh(name, parsed.getProperties(), recorder, recorder, Cull.none())
      SpecialRenderers.getBlockMesh(parsed, undefined, recorder, Cull.none())
    } catch {
      continue
    }
    const already = byBlock.get(key)
    if (already === undefined) byBlock.set(key, new Set(asked))
    else for (const id of asked) already.add(id)
  }
  return byBlock
}

function untexturedOf(asked: Map<string, Set<string>>, placed: Set<string>): Untextured[] {
  return [...asked]
    .map(([block, ids]) => ({
      block,
      textures: [...ids].filter((id) => !placed.has(id)).sort(),
    }))
    .filter((row) => row.textures.length > 0)
    .sort((one, other) => (one.block < other.block ? -1 : 1))
}

function stubAtlas(): TextureAtlas {
  const image: Image = { width: TILE, height: TILE, data: new Uint8ClampedArray(TILE * TILE * 4) }
  drawMissingTexture(image)
  return new TextureAtlas(atlasImage(image), {})
}

function atlasImage(image: Image): ImageData {
  return typeof ImageData === 'undefined'
    ? image as unknown as ImageData
    : new ImageData(new Uint8ClampedArray(image.data), image.width, image.height)
}

function syntheticTile(id: string): Image | null {
  if (id === PLACEHOLDER_SPRITE) return solidTile(PLACEHOLDER_RGB)
  if (id === BLANK_SPRITE) return transparentTile()
  return null
}

function buildAtlas(
  sprites: Map<string, Image | null>,
  modelSprites: Set<string>,
  blanked: string[],
): { atlas: TextureAtlas; sprites: number; placed: Set<string> } {
  const spriteIds = [...sprites].filter(([id, sprite]) => sprite !== null || modelSprites.has(id))
    .map(([id]) => id)
  const ids = blanked.length === 0 ? spriteIds : [...spriteIds, BLANK_SPRITE].sort()
  const side = upperPowerOfTwo(Math.ceil(Math.sqrt(ids.length + 1)))
  const width = side * TILE
  const image: Image = { width, height: width, data: new Uint8ClampedArray(width * width * 4) }
  drawMissingTexture(image)
  const part = 1 / side
  const idMap: Record<string, [number, number, number, number]> = {}
  const placed = new Set<string>()
  let slot = 1
  for (const id of ids) {
    const sprite = id === BLANK_SPRITE ? transparentTile() : sprites.get(id)
    if (!sprite) continue
    const u = slot % side
    const v = Math.floor(slot / side)
    slot += 1
    blit(sprite, image, u * TILE, v * TILE)
    idMap[id] = [part * u, part * v, part * u + part, part * v + part]
    placed.add(id)
  }
  const blank = idMap[BLANK_SPRITE]
  if (blank !== undefined) {
    for (const id of blanked) {
      idMap[id] = blank
      placed.add(id)
    }
  }
  return {
    atlas: new TextureAtlas(atlasImage(image), idMap),
    sprites: slot - 1,
    placed,
  }
}

function transparentTile(): Image {
  return { width: TILE, height: TILE, data: new Uint8ClampedArray(TILE * TILE * 4) }
}

function solidTile(rgb: readonly [number, number, number]): Image {
  const data = new Uint8ClampedArray(TILE * TILE * 4)
  for (let at = 0; at < data.length; at += 4) {
    data[at] = rgb[0]
    data[at + 1] = rgb[1]
    data[at + 2] = rgb[2]
    data[at + 3] = 255
  }
  return { width: TILE, height: TILE, data }
}

function blit(sprite: Image, target: Image, x: number, y: number): void {
  const frame = Math.min(sprite.width, sprite.height)
  for (let row = 0; row < TILE; row += 1) {
    const sourceRow = Math.floor((row * frame) / TILE)
    for (let column = 0; column < TILE; column += 1) {
      const sourceColumn = Math.floor((column * frame) / TILE)
      const from = (sourceRow * sprite.width + sourceColumn) * 4
      const to = ((y + row) * target.width + x + column) * 4
      target.data[to] = sprite.data[from]
      target.data[to + 1] = sprite.data[from + 1]
      target.data[to + 2] = sprite.data[from + 2]
      target.data[to + 3] = sprite.data[from + 3]
    }
  }
}

function drawMissingTexture(image: Image): void {
  for (let row = 0; row < TILE; row += 1) {
    for (let column = 0; column < TILE; column += 1) {
      const magenta = row < TILE / 2 === column < TILE / 2
      const at = (row * image.width + column) * 4
      image.data[at] = magenta ? 255 : 0
      image.data[at + 1] = 0
      image.data[at + 2] = magenta ? 255 : 0
      image.data[at + 3] = 255
    }
  }
}
