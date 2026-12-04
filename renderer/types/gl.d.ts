declare module 'gl' {
  export type StackGLContext = WebGLRenderingContext & {
    getExtension(name: 'STACKGL_destroy_context'): { destroy(): void } | null
  }
  export default function createContext(
    width: number,
    height: number,
    options?: { preserveDrawingBuffer?: boolean },
  ): StackGLContext | null
}
