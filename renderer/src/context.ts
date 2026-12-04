import createContext from 'gl'
import type { StackGLContext } from 'gl'

export type { StackGLContext }

export function createRenderContext(width: number, height: number): StackGLContext {
  const gl = createContext(width, height, { preserveDrawingBuffer: true })
  if (gl === null) {
    throw new Error('no GL context: run this under "xvfb-run -a"')
  }
  return gl
}

export function destroyRenderContext(gl: StackGLContext): void {
  gl.getExtension('STACKGL_destroy_context')?.destroy()
}
