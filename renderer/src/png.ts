import { PNG } from 'pngjs'
import type { Image } from './image.ts'

export type { Image } from './image.ts'

export function decodePng(bytes: Buffer): Image {
  const png = PNG.sync.read(bytes)
  return { width: png.width, height: png.height, data: new Uint8ClampedArray(png.data) }
}

export function encodePng(image: Image): Buffer {
  const png = new PNG({ width: image.width, height: image.height })
  png.data = Buffer.from(image.data.buffer, image.data.byteOffset, image.data.byteLength)
  return PNG.sync.write(png)
}

export function halve(image: Image): Image {
  const width = Math.max(1, image.width >> 1)
  const height = Math.max(1, image.height >> 1)
  const data = new Uint8ClampedArray(width * height * 4)
  for (let row = 0; row < height; row += 1) {
    for (let column = 0; column < width; column += 1) {
      const to = (row * width + column) * 4
      for (let channel = 0; channel < 4; channel += 1) {
        let sum = 0
        for (let dy = 0; dy < 2; dy += 1) {
          for (let dx = 0; dx < 2; dx += 1) {
            sum += image.data[((row * 2 + dy) * image.width + column * 2 + dx) * 4 + channel]
          }
        }
        data[to + channel] = Math.round(sum / 4)
      }
    }
  }
  return { width, height, data }
}
