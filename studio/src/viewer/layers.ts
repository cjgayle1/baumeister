import { BlockState, Direction, Renderer, SpecialRenderers, type Cull, type Resources } from "deepslate";
import { orthographic, type Frame, type Mat4, type Size } from "../../../renderer/src/view.ts";

export interface Grid {
  size: Size;
  palette: string[];
  runs: [start: number, count: number, state: number][];
}

const DIRECTIONS = [Direction.UP, Direction.DOWN, Direction.WEST, Direction.EAST, Direction.NORTH, Direction.SOUTH];
const UP = 1;
const TRIANGLES = [0, 1, 2, 0, 2, 3];
const ATTRIBUTES = { vertPos: 3, vertColor: 3, texCoord: 2, texLimit: 4, normal: 3 };
const STRIDE = 15;

class Vertices {
  private floats = new Float32Array(4096);
  private used = 0;

  append(template: Float32Array, x: number, y: number, z: number) {
    if (!template.length) return;
    const end = this.used + template.length;
    if (end > this.floats.length) {
      const larger = new Float32Array(Math.max(end, this.floats.length * 2));
      larger.set(this.floats);
      this.floats = larger;
    }
    this.floats.set(template, this.used);
    for (let at = this.used; at < end; at += STRIDE) {
      this.floats[at] += x;
      this.floats[at + 1] += y;
      this.floats[at + 2] += z;
    }
    this.used = end;
  }

  view() {
    return this.floats.subarray(0, this.used);
  }

  get count() {
    return this.used / STRIDE;
  }
}

class LayerMeshes {
  readonly ends: number[] = [0];
  private readonly cells: Uint16Array | Uint32Array;
  private readonly masks: Uint8Array;
  private readonly states: BlockState[];
  private readonly templates: Map<number, Float32Array>[];
  private readonly opaque: boolean[];
  private readonly selfCulling: boolean[];
  private readonly waterlogged: boolean[];
  private readonly area: number;

  constructor(private readonly grid: Grid, private readonly resources: Resources) {
    const [width, height, length] = grid.size;
    this.area = width * length;
    const volume = this.area * height;
    this.cells = grid.palette.length < 65536 ? new Uint16Array(volume) : new Uint32Array(volume);
    this.masks = new Uint8Array(volume);
    this.states = [BlockState.AIR, ...grid.palette.map((state) => BlockState.parse(state))];
    const flags = this.states.map((state) => resources.getBlockFlags(state.getName()));
    this.opaque = flags.map((flag) => !!flag?.opaque);
    this.selfCulling = flags.map((flag) => !!flag?.self_culling);
    this.waterlogged = this.states.map((state) => state.isWaterlogged());
    this.templates = this.states.map(() => new Map());

    for (const [start, count, state] of grid.runs) this.cells.fill(state + 1, start, start + count);
  }

  build() {
    const vertices = new Vertices();
    for (let y = 0; y < this.grid.size[1]; y++) {
      this.layer(y, vertices, false);
      this.ends.push(vertices.count);
    }
    return vertices.view();
  }

  top(y: number) {
    const vertices = new Vertices();
    this.layer(y, vertices, true);
    return vertices;
  }

  private layer(y: number, vertices: Vertices, opened: boolean) {
    const [width, height, length] = this.grid.size;
    for (let z = 0; z < length; z++) {
      let at = y * this.area + z * width;
      for (let x = 0; x < width; x++, at++) {
        const state = this.cells[at];
        if (!state) continue;
        let mask = this.masks[at] & ~UP;
        if (!opened) {
          const wet = this.waterlogged[state];
          mask = Number(y + 1 < height && this.culled(state, at + this.area, wet, true))
            | (Number(y > 0 && this.culled(state, at - this.area, wet)) << 1)
            | (Number(x > 0 && this.culled(state, at - 1, wet)) << 2)
            | (Number(x + 1 < width && this.culled(state, at + 1, wet)) << 3)
            | (Number(z > 0 && this.culled(state, at - width, wet)) << 4)
            | (Number(z + 1 < length && this.culled(state, at + width, wet)) << 5);
          this.masks[at] = mask;
        }
        vertices.append(this.template(state, mask), x, y, z);
      }
    }
  }

  private culled(state: number, at: number, wet: boolean, up = false) {
    const neighbor = this.cells[at];
    return neighbor !== 0 && (
      (this.selfCulling[neighbor] && this.states[neighbor].getName().equals(this.states[state].getName()))
      || (this.opaque[neighbor] ? !(up && wet) : wet && this.waterlogged[neighbor])
    );
  }

  private template(index: number, mask: number) {
    const cache = this.templates[index];
    const found = cache.get(mask);
    if (found) return found;

    const state = this.states[index];
    const name = state.getName();
    const cull: Cull = {};
    DIRECTIONS.forEach((direction, bit) => { cull[direction] = !!(mask & (1 << bit)); });
    const block = this.resources.getBlockDefinition(name)?.getMesh(
      name, state.getProperties(), this.resources, this.resources, cull,
    );
    const special = SpecialRenderers.getBlockMesh(state, undefined, this.resources, cull);
    const values: number[] = [];
    for (const quad of [...(block?.quads ?? []), ...special.quads]) {
      const normal = quad.normal().components();
      const vertices = quad.vertices();
      for (const corner of TRIANGLES) {
        const { pos, color, texture, textureLimit } = vertices[corner];
        if (!texture || !textureLimit) throw new Error("Missing block texture coordinates");
        values.push(...pos.components(), ...color, ...texture, ...textureLimit, ...normal);
      }
    }
    const template = new Float32Array(values);
    cache.set(mask, template);
    return template;
  }
}

export class LayerRenderer extends Renderer {
  private frame?: Frame;
  private readonly atlas: WebGLTexture;
  private readonly structure: WebGLBuffer;
  private readonly cap: WebGLBuffer;
  private readonly meshes: LayerMeshes;
  private readonly attributes: [number, number][];
  private capCut = 0;
  private capCount = 0;

  constructor(gl: WebGLRenderingContext, grid: Grid, private readonly resources: Resources) {
    super(gl);
    const structure = gl.createBuffer();
    const cap = gl.createBuffer();
    if (!structure || !cap) throw new Error("Couldn’t allocate viewer buffers");
    this.structure = structure;
    this.cap = cap;
    this.atlas = this.createAtlasTexture(resources.getTextureAtlas());
    this.attributes = Object.entries(ATTRIBUTES).map(
      ([name, size]) => [gl.getAttribLocation(this.shaderProgram, name), size],
    );
    this.meshes = new LayerMeshes(grid, resources);
    this.upload(structure, this.meshes.build(), gl.STATIC_DRAW);
  }

  protected override getPerspective() {
    return this.frame ? orthographic(this.frame) : super.getPerspective();
  }

  setFrame(frame: Frame) {
    this.frame = frame;
    this.setViewport(0, 0, this.gl.drawingBufferWidth, this.gl.drawingBufferHeight);
  }

  draw(view: Mat4, cut: number) {
    if (cut === 0) return;
    const full = cut === this.meshes.ends.length - 1;
    this.setShader(this.shaderProgram);
    this.setTexture(this.atlas, this.resources.getPixelSize?.());
    this.prepareDraw(view);
    this.drawBuffer(this.structure, this.meshes.ends[full ? cut : cut - 1]);
    if (full) return;
    // Only the last visible layer changes its geometry when the floor moves.
    if (cut !== this.capCut) {
      const top = this.meshes.top(cut - 1);
      this.upload(this.cap, top.view(), this.gl.DYNAMIC_DRAW);
      this.capCut = cut;
      this.capCount = top.count;
    }
    this.drawBuffer(this.cap, this.capCount);
  }

  private upload(buffer: WebGLBuffer, data: Float32Array, usage: number) {
    this.gl.bindBuffer(this.gl.ARRAY_BUFFER, buffer);
    this.gl.bufferData(this.gl.ARRAY_BUFFER, data, usage);
  }

  private drawBuffer(buffer: WebGLBuffer, count: number) {
    if (!count) return;
    const { gl } = this;
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    let offset = 0;
    for (const [location, size] of this.attributes) {
      gl.vertexAttribPointer(location, size, gl.FLOAT, false, STRIDE * 4, offset * 4);
      gl.enableVertexAttribArray(location);
      offset += size;
    }
    gl.drawArrays(gl.TRIANGLES, 0, count);
  }
}
