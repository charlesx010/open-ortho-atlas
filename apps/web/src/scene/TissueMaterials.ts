import * as THREE from 'three';
import type { LayerId } from '../types';

type TissueKind = 'bone' | 'cancellous' | 'cartilage' | 'labrum' | 'ligament' | 'tendon' | 'capsule' | 'bursa' | 'muscle' | 'artery' | 'vein' | 'nerve' | 'fascia' | 'skin' | 'nail' | 'context';

interface TexturePair {
  normalMap: THREE.CanvasTexture;
  roughnessMap: THREE.CanvasTexture;
}

interface TissuePreset {
  colorHex: string;
  roughness: number;
  clearcoat: number;
  clearcoatRoughness: number;
  sheen: number;
  sheenColorHex: string;
  sheenRoughness: number;
  ior: number;
  specularIntensity: number;
  envMapIntensity: number;
  normalScale: number;
  texKind: 'bone' | 'muscle' | 'collagen' | 'wet_organic';
  uvScale: number;
  defaultOpacity: number;
}

const PRESETS: Record<TissueKind, TissuePreset> = {
  bone: {
    colorHex: '#e8dec4',
    roughness: 0.50,
    clearcoat: 0.14,
    clearcoatRoughness: 0.36,
    sheen: 0.0,
    sheenColorHex: '#f5ebd3',
    sheenRoughness: 0.8,
    ior: 1.48,
    specularIntensity: 0.55,
    envMapIntensity: 0.85,
    normalScale: 0.42,
    texKind: 'bone',
    uvScale: 9.0,
    defaultOpacity: 1.0,
  },
  cancellous: {
    colorHex: '#b25b40',
    roughness: 0.86,
    clearcoat: 0.02,
    clearcoatRoughness: 0.65,
    sheen: 0.0,
    sheenColorHex: '#c87255',
    sheenRoughness: 0.9,
    ior: 1.42,
    specularIntensity: 0.3,
    envMapIntensity: 0.5,
    normalScale: 0.95,
    texKind: 'bone',
    uvScale: 24.0,
    defaultOpacity: 1.0,
  },
  context: {
    colorHex: '#ddd4be',
    roughness: 0.62,
    clearcoat: 0.04,
    clearcoatRoughness: 0.5,
    sheen: 0.0,
    sheenColorHex: '#e6decb',
    sheenRoughness: 0.85,
    ior: 1.42,
    specularIntensity: 0.35,
    envMapIntensity: 0.55,
    normalScale: 0.18,
    texKind: 'bone',
    uvScale: 7.0,
    defaultOpacity: 0.34,
  },
  cartilage: {
    colorHex: '#b8d4df',
    roughness: 0.19,
    clearcoat: 0.72,
    clearcoatRoughness: 0.09,
    sheen: 0.12,
    sheenColorHex: '#d8ecf4',
    sheenRoughness: 0.4,
    ior: 1.46,
    specularIntensity: 0.85,
    envMapIntensity: 1.15,
    normalScale: 0.14,
    texKind: 'wet_organic',
    uvScale: 8.0,
    defaultOpacity: 0.96,
  },
  labrum: {
    colorHex: '#d2cbb9',
    roughness: 0.35,
    clearcoat: 0.24,
    clearcoatRoughness: 0.24,
    sheen: 0.15,
    sheenColorHex: '#efe8d8',
    sheenRoughness: 0.55,
    ior: 1.44,
    specularIntensity: 0.6,
    envMapIntensity: 0.9,
    normalScale: 0.32,
    texKind: 'collagen',
    uvScale: 12.0,
    defaultOpacity: 1.0,
  },
  ligament: {
    colorHex: '#eae3d4',
    roughness: 0.36,
    clearcoat: 0.26,
    clearcoatRoughness: 0.22,
    sheen: 0.28,
    sheenColorHex: '#f8f2e4',
    sheenRoughness: 0.48,
    ior: 1.45,
    specularIntensity: 0.68,
    envMapIntensity: 0.95,
    normalScale: 0.52,
    texKind: 'collagen',
    uvScale: 16.0,
    defaultOpacity: 1.0,
  },
  tendon: {
    colorHex: '#f0ead9',
    roughness: 0.31,
    clearcoat: 0.30,
    clearcoatRoughness: 0.19,
    sheen: 0.34,
    sheenColorHex: '#fcf8ec',
    sheenRoughness: 0.42,
    ior: 1.46,
    specularIntensity: 0.72,
    envMapIntensity: 1.0,
    normalScale: 0.58,
    texKind: 'collagen',
    uvScale: 18.0,
    defaultOpacity: 1.0,
  },
  capsule: {
    colorHex: '#ddd5c1',
    roughness: 0.44,
    clearcoat: 0.18,
    clearcoatRoughness: 0.28,
    sheen: 0.16,
    sheenColorHex: '#ede6d3',
    sheenRoughness: 0.6,
    ior: 1.43,
    specularIntensity: 0.52,
    envMapIntensity: 0.8,
    normalScale: 0.38,
    texKind: 'collagen',
    uvScale: 12.0,
    defaultOpacity: 0.72,
  },
  bursa: {
    colorHex: '#9ec3d6',
    roughness: 0.21,
    clearcoat: 0.58,
    clearcoatRoughness: 0.13,
    sheen: 0.1,
    sheenColorHex: '#cbe4f0',
    sheenRoughness: 0.4,
    ior: 1.42,
    specularIntensity: 0.78,
    envMapIntensity: 1.05,
    normalScale: 0.15,
    texKind: 'wet_organic',
    uvScale: 9.0,
    defaultOpacity: 0.42,
  },
  muscle: {
    colorHex: '#8e231e',
    roughness: 0.40,
    clearcoat: 0.42,
    clearcoatRoughness: 0.18,
    sheen: 0.22,
    sheenColorHex: '#c4524a',
    sheenRoughness: 0.55,
    ior: 1.44,
    specularIntensity: 0.65,
    envMapIntensity: 0.92,
    normalScale: 0.72,
    texKind: 'muscle',
    uvScale: 14.0,
    defaultOpacity: 1.0,
  },
  artery: {
    colorHex: '#b8181d',
    roughness: 0.22,
    clearcoat: 0.82,
    clearcoatRoughness: 0.08,
    sheen: 0.12,
    sheenColorHex: '#e6585c',
    sheenRoughness: 0.38,
    ior: 1.46,
    specularIntensity: 0.92,
    envMapIntensity: 1.25,
    normalScale: 0.26,
    texKind: 'wet_organic',
    uvScale: 14.0,
    defaultOpacity: 1.0,
  },
  vein: {
    colorHex: '#23477c',
    roughness: 0.24,
    clearcoat: 0.76,
    clearcoatRoughness: 0.10,
    sheen: 0.12,
    sheenColorHex: '#5982bf',
    sheenRoughness: 0.4,
    ior: 1.46,
    specularIntensity: 0.88,
    envMapIntensity: 1.2,
    normalScale: 0.26,
    texKind: 'wet_organic',
    uvScale: 14.0,
    defaultOpacity: 1.0,
  },
  nerve: {
    colorHex: '#e3bf5a',
    roughness: 0.30,
    clearcoat: 0.44,
    clearcoatRoughness: 0.16,
    sheen: 0.18,
    sheenColorHex: '#f5de93',
    sheenRoughness: 0.45,
    ior: 1.45,
    specularIntensity: 0.72,
    envMapIntensity: 1.0,
    normalScale: 0.38,
    texKind: 'collagen',
    uvScale: 18.0,
    defaultOpacity: 1.0,
  },
  fascia: {
    colorHex: '#e6dfce',
    roughness: 0.36,
    clearcoat: 0.30,
    clearcoatRoughness: 0.22,
    sheen: 0.30,
    sheenColorHex: '#f5f0e4',
    sheenRoughness: 0.5,
    ior: 1.43,
    specularIntensity: 0.62,
    envMapIntensity: 0.88,
    normalScale: 0.34,
    texKind: 'collagen',
    uvScale: 13.0,
    defaultOpacity: 0.58,
  },
  skin: {
    colorHex: '#cfa084',
    roughness: 0.54,
    clearcoat: 0.10,
    clearcoatRoughness: 0.42,
    sheen: 0.18,
    sheenColorHex: '#e6bfa8',
    sheenRoughness: 0.68,
    ior: 1.40,
    specularIntensity: 0.45,
    envMapIntensity: 0.75,
    normalScale: 0.24,
    texKind: 'wet_organic',
    uvScale: 20.0,
    defaultOpacity: 1.0,
  },
  nail: {
    colorHex: '#ebcac0',
    roughness: 0.20,
    clearcoat: 0.56,
    clearcoatRoughness: 0.11,
    sheen: 0.0,
    sheenColorHex: '#ffffff',
    sheenRoughness: 0.5,
    ior: 1.50,
    specularIntensity: 0.8,
    envMapIntensity: 1.1,
    normalScale: 0.10,
    texKind: 'collagen',
    uvScale: 12.0,
    defaultOpacity: 1.0,
  },
};

// Fast deterministic periodic hash noise in [0..1]
function pHash(ix: number, iy: number, period: number, seed: number): number {
  const x = ((ix % period) + period) % period;
  const y = ((iy % period) + period) % period;
  const n = Math.sin(x * 127.1 + y * 311.7 + seed * 74.7) * 43758.5453123;
  return n - Math.floor(n);
}

function smoothNoise(u: number, v: number, period: number, seed: number): number {
  const x = u * period;
  const y = v * period;
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const sx = fx * fx * (3 - 2 * fx);
  const sy = fy * fy * (3 - 2 * fy);
  const a = pHash(ix, iy, period, seed);
  const b = pHash(ix + 1, iy, period, seed);
  const c = pHash(ix, iy + 1, period, seed);
  const d = pHash(ix + 1, iy + 1, period, seed);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}

function fbmTile(u: number, v: number, basePeriod: number, seed: number): number {
  let val = 0;
  let amp = 0.55;
  let p = basePeriod;
  for (let o = 0; o < 4; o++) {
    val += smoothNoise(u, v, p, seed + o * 17) * amp;
    p *= 2;
    amp *= 0.5;
  }
  return val;
}

function buildProceduralPair(
  kind: 'bone' | 'muscle' | 'collagen' | 'wet_organic',
  size = 256,
): TexturePair {
  const h = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      let val = 0.5;
      if (kind === 'bone') {
        // Fine periosteal pores + gentle osteon trabecular mottling
        const macro = fbmTile(u, v, 6, 1.3);
        const micro = smoothNoise(u, v, 48, 9.7);
        const pits = smoothNoise(u, v, 64, 21.1);
        val = 0.58 * macro + 0.25 * micro - (pits > 0.78 ? (pits - 0.78) * 1.4 : 0);
      } else if (kind === 'muscle') {
        // Strong directional longitudinal myofibril striations + subtle organic warp
        const warp = fbmTile(u, v, 4, 3.1) * 0.08;
        const stripe = 0.5 + 0.5 * Math.sin(((u + warp) * 28.0) * Math.PI * 2);
        const fine = 0.5 + 0.5 * Math.sin(((u + warp * 1.4) * 64.0) * Math.PI * 2);
        const grain = fbmTile(u, v, 10, 7.2);
        val = 0.48 * stripe + 0.24 * fine + 0.28 * grain;
      } else if (kind === 'collagen') {
        // Silky wavy parallel tendon/ligament/fascicle collagen bands
        const warp = smoothNoise(u, v, 6, 12.5) * 0.05;
        const band = 0.5 + 0.5 * Math.sin(((u + warp) * 36.0) * Math.PI * 2);
        const sub = fbmTile(u, v, 12, 5.4);
        val = 0.62 * band + 0.38 * sub;
      } else {
        // Smooth moist organic tissue (vessels, cartilage, dermis)
        const soft = fbmTile(u, v, 8, 19.2);
        const pore = smoothNoise(u, v, 36, 4.9);
        val = 0.72 * soft + 0.28 * pore;
      }
      h[y * size + x] = Math.max(0, Math.min(1, val));
    }
  }

  // Sobel-derived tangent-space Normal map
  const nCanvas = document.createElement('canvas');
  nCanvas.width = size;
  nCanvas.height = size;
  const nCtx = nCanvas.getContext('2d')!;
  const nImg = nCtx.createImageData(size, size);

  const rCanvas = document.createElement('canvas');
  rCanvas.width = size;
  rCanvas.height = size;
  const rCtx = rCanvas.getContext('2d')!;
  const rImg = rCtx.createImageData(size, size);

  const strength = kind === 'muscle' ? 3.2 : kind === 'collagen' ? 2.4 : kind === 'bone' ? 1.9 : 1.1;

  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) % size;
    const yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      const dx = (h[y * size + xp] - h[y * size + xm]) * strength;
      const dy = (h[yp * size + x] - h[ym * size + x]) * strength;
      let nx = -dx;
      let ny = -dy;
      let nz = 1.0;
      const inv = 1.0 / Math.sqrt(nx * nx + ny * ny + nz * nz);
      nx *= inv;
      ny *= inv;
      nz *= inv;
      const i = (y * size + x) * 4;
      nImg.data[i] = Math.round((nx * 0.5 + 0.5) * 255);
      nImg.data[i + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      nImg.data[i + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      nImg.data[i + 3] = 255;

      // Roughness breakup map centered around 0.85..1.0 so multiplying by mat.roughness creates natural wet-dry glints
      const rv = 0.78 + 0.22 * (1.0 - h[y * size + x]);
      const rc = Math.round(Math.max(0, Math.min(1, rv)) * 255);
      rImg.data[i] = rc;
      rImg.data[i + 1] = rc;
      rImg.data[i + 2] = rc;
      rImg.data[i + 3] = 255;
    }
  }
  nCtx.putImageData(nImg, 0, 0);
  rCtx.putImageData(rImg, 0, 0);

  const normalMap = new THREE.CanvasTexture(nCanvas);
  normalMap.wrapS = THREE.RepeatWrapping;
  normalMap.wrapT = THREE.RepeatWrapping;
  normalMap.anisotropy = 4;
  normalMap.colorSpace = THREE.NoColorSpace;
  normalMap.needsUpdate = true;

  const roughnessMap = new THREE.CanvasTexture(rCanvas);
  roughnessMap.wrapS = THREE.RepeatWrapping;
  roughnessMap.wrapT = THREE.RepeatWrapping;
  roughnessMap.anisotropy = 4;
  roughnessMap.colorSpace = THREE.NoColorSpace;
  roughnessMap.needsUpdate = true;

  return { normalMap, roughnessMap };
}

/**
 * Generates seamless box-projected UVs on meshes that lack `attributes.uv`
 * so procedural anatomical micro-textures map cleanly without stretching.
 */
export function ensureBoxUVs(geometry: THREE.BufferGeometry, uvScale = 10.0): void {
  if (geometry.attributes.uv) return;
  const pos = geometry.attributes.position;
  if (!pos) return;
  if (!geometry.attributes.normal) {
    geometry.computeVertexNormals();
  }
  const nrm = geometry.attributes.normal;
  const count = pos.count;
  const uvs = new Float32Array(count * 2);

  for (let i = 0; i < count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const z = pos.getZ(i);
    const ax = Math.abs(nrm ? nrm.getX(i) : 0);
    const ay = Math.abs(nrm ? nrm.getY(i) : 1);
    const az = Math.abs(nrm ? nrm.getZ(i) : 0);

    if (ax >= ay && ax >= az) {
      uvs[i * 2] = z * uvScale;
      uvs[i * 2 + 1] = y * uvScale;
    } else if (az >= ax && az >= ay) {
      uvs[i * 2] = x * uvScale;
      uvs[i * 2 + 1] = y * uvScale;
    } else {
      uvs[i * 2] = x * uvScale;
      uvs[i * 2 + 1] = z * uvScale;
    }
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
}

function classifyTissue(layer: LayerId, atlasId: string): TissueKind {
  const al = atlasId.toLowerCase();
  if (layer === 'L1_contexto') return 'context';
  if (layer === 'L1') return 'bone';
  if (layer === 'L2') {
    if (al.includes('labrum') || al.includes('menisc') || al.includes('annulus') || al.includes('disc')) {
      return 'labrum';
    }
    return 'cartilage';
  }
  if (layer === 'L3') {
    if (al.includes('tendon')) return 'tendon';
    if (al.includes('capsule') || al.includes('membrane')) return 'capsule';
    if (al.includes('bursa') || al.includes('sheath')) return 'bursa';
    return 'ligament';
  }
  if (layer === 'L4a' || layer === 'L4b') return 'muscle';
  if (layer === 'L5') return 'artery';
  if (layer === 'L6') return 'vein';
  if (layer === 'L7') return 'nerve';
  if (layer === 'L8a') return 'fascia';
  if (layer === 'L8b') {
    if (al.startsWith('nail.')) return 'nail';
    return 'skin';
  }
  return 'bone';
}

export class TissueMaterialLibrary {
  private textures: Record<'bone' | 'muscle' | 'collagen' | 'wet_organic', TexturePair>;

  constructor() {
    this.textures = {
      bone: buildProceduralPair('bone'),
      muscle: buildProceduralPair('muscle'),
      collagen: buildProceduralPair('collagen'),
      wet_organic: buildProceduralPair('wet_organic'),
    };
  }

  public getUvScale(layer: LayerId, atlasId: string): number {
    return PRESETS[classifyTissue(layer, atlasId)].uvScale;
  }

  public upgradeToPhotorealMaterial(
    origMat: THREE.Material | undefined,
    layer: LayerId,
    atlasId: string,
    hasVertexColors: boolean,
  ): THREE.MeshPhysicalMaterial {
    const kind = classifyTissue(layer, atlasId);
    const p = PRESETS[kind];
    const tex = this.textures[p.texKind];

    let opacity = p.defaultOpacity;
    if (origMat instanceof THREE.MeshStandardMaterial && origMat.opacity < 0.99 && kind !== 'context') {
      opacity = Math.min(opacity, origMat.opacity);
    }

    const mat = new THREE.MeshPhysicalMaterial({
      color: new THREE.Color(p.colorHex),
      roughness: p.roughness,
      metalness: 0.0,
      clearcoat: p.clearcoat,
      clearcoatRoughness: p.clearcoatRoughness,
      sheen: p.sheen,
      sheenColor: new THREE.Color(p.sheenColorHex),
      sheenRoughness: p.sheenRoughness,
      ior: p.ior,
      specularIntensity: p.specularIntensity,
      envMapIntensity: p.envMapIntensity,
      normalMap: tex.normalMap,
      normalScale: new THREE.Vector2(p.normalScale, p.normalScale),
      roughnessMap: tex.roughnessMap,
      vertexColors: hasVertexColors,
      side: THREE.DoubleSide,
      opacity,
      transparent: opacity < 0.985,
      depthWrite: opacity >= 0.94,
    });

    if (kind === 'cancellous') {
      mat.color.set(p.colorHex);
    }
    return mat;
  }

  public dispose(): void {
    for (const pair of Object.values(this.textures)) {
      pair.normalMap.dispose();
      pair.roughnessMap.dispose();
    }
  }
}
