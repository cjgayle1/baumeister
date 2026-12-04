import { StructureRenderer } from 'deepslate'
import type { Camera, ImageBudget } from './job.ts'

export type Mat4 = Float32Array
export type Size = [number, number, number]
export type Frame = { half: number; near: number; far: number; aspect?: number }

export const MIN_SIDE = 256
export const BACKGROUND = { r: 0xdd, g: 0xe4, b: 0xea } as const

const DEGREES = Math.PI / 180
const MARGIN = 0.5
const NEAR = 0.1

export class OrthographicStructureRenderer extends StructureRenderer {
  private frame: Frame | undefined = undefined

  protected override getPerspective(): Mat4 {
    if (this.frame === undefined) return identity()
    return orthographic(this.frame)
  }

  setFrame(frame: Frame): void {
    this.frame = frame
    this.setViewport(0, 0, this.gl.drawingBufferWidth, this.gl.drawingBufferHeight)
  }
}

export function cameraView(size: Size, camera: Camera): { view: Mat4; frame: Frame } {
  const centre: Size = [size[0] / 2, size[1] / 2, size[2] / 2]
  const radius = Math.hypot(centre[0], centre[1], centre[2])
  const distance = radius + 1
  const view = multiply(
    multiply(translation(0, 0, -distance), rotation(camera)),
    translation(-centre[0], -centre[1], -centre[2]),
  )
  return {
    view,
    frame: { half: frameFor(size, camera), near: NEAR, far: distance + radius + 1 },
  }
}

export function sideFor(size: Size, camera: Camera, image: ImageBudget): number {
  const across = 2 * frameFor(size, camera)
  return Math.min(
    Math.max(Math.round(across * image.pixels_per_block), MIN_SIDE),
    image.max_side,
  )
}

export function frameFor(size: Size, camera: Camera): number {
  const centre: Size = [size[0] / 2, size[1] / 2, size[2] / 2]
  const rotate = rotation(camera)
  let half = 0
  for (const x of [-centre[0], centre[0]]) {
    for (const y of [-centre[1], centre[1]]) {
      for (const z of [-centre[2], centre[2]]) {
        const corner = apply(rotate, x, y, z)
        half = Math.max(half, Math.abs(corner[0]), Math.abs(corner[1]))
      }
    }
  }
  return half + MARGIN
}

function rotation(camera: Camera): Mat4 {
  return multiply(rotationX(camera.elevation * DEGREES), rotationY(-camera.azimuth * DEGREES))
}

export function orthographic(frame: Frame): Mat4 {
  const { half, near, far, aspect = 1 } = frame
  const depth = 1 / (near - far)
  const out = identity()
  out[0] = 1 / (half * Math.max(1, aspect))
  out[5] = 1 / (half * Math.max(1, 1 / aspect))
  out[10] = 2 * depth
  out[14] = (far + near) * depth
  return out
}

function identity(): Mat4 {
  const out = new Float32Array(16)
  out[0] = 1
  out[5] = 1
  out[10] = 1
  out[15] = 1
  return out
}

function translation(x: number, y: number, z: number): Mat4 {
  const out = identity()
  out[12] = x
  out[13] = y
  out[14] = z
  return out
}

function rotationX(radians: number): Mat4 {
  const c = Math.cos(radians)
  const s = Math.sin(radians)
  const out = identity()
  out[5] = c
  out[6] = s
  out[9] = -s
  out[10] = c
  return out
}

function rotationY(radians: number): Mat4 {
  const c = Math.cos(radians)
  const s = Math.sin(radians)
  const out = identity()
  out[0] = c
  out[2] = -s
  out[8] = s
  out[10] = c
  return out
}

function multiply(a: Mat4, b: Mat4): Mat4 {
  const out = new Float32Array(16)
  for (let column = 0; column < 4; column += 1) {
    for (let row = 0; row < 4; row += 1) {
      let sum = 0
      for (let k = 0; k < 4; k += 1) {
        sum += a[k * 4 + row] * b[column * 4 + k]
      }
      out[column * 4 + row] = sum
    }
  }
  return out
}

function apply(m: Mat4, x: number, y: number, z: number): [number, number, number] {
  return [
    m[0] * x + m[4] * y + m[8] * z + m[12],
    m[1] * x + m[5] * y + m[9] * z + m[13],
    m[2] * x + m[6] * y + m[10] * z + m[14],
  ]
}
