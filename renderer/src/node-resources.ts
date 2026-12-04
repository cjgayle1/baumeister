import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { decodePng } from './png.ts'
import { loadResources } from './resources.ts'

export function loadNodeResources(assetsRoot: string, states: string[]) {
  function read(path: string): Buffer | null {
    try {
      return readFileSync(join(assetsRoot, path))
    } catch {
      return null
    }
  }

  return loadResources({
    json: async (path) => {
      const bytes = read(path)
      return bytes === null ? null : JSON.parse(bytes.toString('utf8')) as unknown
    },
    image: async (path) => {
      const bytes = read(path)
      return bytes === null ? null : decodePng(bytes)
    },
  }, states)
}
