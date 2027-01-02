import * as THREE from 'three';
import type { LayerId, VisualStyle } from '../types';

export type TissueKind =
  | 'bone'
  | 'cancellous'
  | 'cartilage'
  | 'labrum'
  | 'ligament'
  | 'tendon'
  | 'capsule'
  | 'bursa'
  | 'muscle'
  | 'artery'
  | 'vein'
  | 'nerve'
  | 'fascia'
  | 'skin'
  | 'nail'
  | 'context';

type TexKind =
  | 'bone'
  | 'cartilage'
  | 'collagen'
  | 'muscle'
  | 'artery'
  | 'vein'
  | 'nerve'
  | 'skin';

interface TexturePair {
  albedoHeightMap: THREE.CanvasTexture;
  roughnessMap: THREE.CanvasTexture;
}

export interface BakedHeroMaps {
  albedo: THREE.Texture;
  normal: THREE.Texture;
  roughness: THREE.Texture;
}

interface TissuePreset {
  colorHex: string;
  creviceHex: string;
  ridgeHex: string;
  sssHex: string;
  sssStrength: number;
  rimHex: string;
  rimStrength: number;
  roughness: number;
  clearcoat: number;
  clearcoatRoughness: number;
  sheen: number;
  sheenColorHex: string;
  sheenRoughness: number;
  ior: number;
  specularIntensity: number;
  envMapIntensity: number;
  bumpStrength: number;
  triScale: number;
  texKind: TexKind;
  defaultOpacity: number;
}

const PHOTOREAL_PRESETS: Record<TissueKind, TissuePreset> = {
  bone: {
    colorHex: '#e6dac0',
    creviceHex: '#6e5232',
    ridgeHex: '#f5eedb',
    sssHex: '#e6b88a',
    sssStrength: 0.14,
    rimHex: '#f4ecd8',
    rimStrength: 0.12,
    roughness: 0.46,
    clearcoat: 0.12,
    clearcoatRoughness: 0.34,
    sheen: 0.0,
    sheenColorHex: '#f5ebd3',
    sheenRoughness: 0.8,
    ior: 1.48,
    specularIntensity: 0.56,
    envMapIntensity: 0.85,
    bumpStrength: 0.0022,
    triScale: 9.5,
    texKind: 'bone',
    defaultOpacity: 1.0,
  },
  cancellous: {
    colorHex: '#9c4430',
    creviceHex: '#42160d',
    ridgeHex: '#c86f54',
    sssHex: '#d95b3c',
    sssStrength: 0.10,
    rimHex: '#c86f54',
    rimStrength: 0.08,
    roughness: 0.84,
    clearcoat: 0.02,
    clearcoatRoughness: 0.65,
    sheen: 0.0,
    sheenColorHex: '#c87255',
    sheenRoughness: 0.9,
    ior: 1.42,
    specularIntensity: 0.32,
    envMapIntensity: 0.55,
    bumpStrength: 0.0040,
    triScale: 24.0,
    texKind: 'bone',
    defaultOpacity: 1.0,
  },
  context: {
    colorHex: '#d9ceb6',
    creviceHex: '#9a8e76',
    ridgeHex: '#eae2d0',
    sssHex: '#e0cca8',
    sssStrength: 0.05,
    rimHex: '#eae2d0',
    rimStrength: 0.06,
    roughness: 0.60,
    clearcoat: 0.03,
    clearcoatRoughness: 0.48,
    sheen: 0.0,
    sheenColorHex: '#e6decb',
    sheenRoughness: 0.85,
    ior: 1.42,
    specularIntensity: 0.34,
    envMapIntensity: 0.55,
    bumpStrength: 0.0010,
    triScale: 7.5,
    texKind: 'bone',
    defaultOpacity: 0.34,
  },
  cartilage: {
    colorHex: '#c4dbe3',
    creviceHex: '#688b9c',
    ridgeHex: '#e2f1f5',
    sssHex: '#9ad8f0',
    sssStrength: 0.42,
    rimHex: '#dff2f8',
    rimStrength: 0.24,
    roughness: 0.16,
    clearcoat: 0.74,
    clearcoatRoughness: 0.09,
    sheen: 0.14,
    sheenColorHex: '#e2f1f5',
    sheenRoughness: 0.38,
    ior: 1.46,
    specularIntensity: 0.86,
    envMapIntensity: 1.15,
    bumpStrength: 0.0007,
    triScale: 8.5,
    texKind: 'cartilage',
    defaultOpacity: 0.96,
  },
  labrum: {
    colorHex: '#d7ceba',
    creviceHex: '#7b725e',
    ridgeHex: '#eae3d3',
    sssHex: '#e6d8bc',
    sssStrength: 0.20,
    rimHex: '#efe8d8',
    rimStrength: 0.16,
    roughness: 0.34,
    clearcoat: 0.22,
    clearcoatRoughness: 0.22,
    sheen: 0.18,
    sheenColorHex: '#efe8d8',
    sheenRoughness: 0.52,
    ior: 1.44,
    specularIntensity: 0.60,
    envMapIntensity: 0.88,
    bumpStrength: 0.0016,
    triScale: 12.0,
    texKind: 'collagen',
    defaultOpacity: 1.0,
  },
  ligament: {
    colorHex: '#e8e0cf',
    creviceHex: '#9c917b',
    ridgeHex: '#faf6eb',
    sssHex: '#f5e6c8',
    sssStrength: 0.18,
    rimHex: '#faf6eb',
    rimStrength: 0.22,
    roughness: 0.34,
    clearcoat: 0.24,
    clearcoatRoughness: 0.22,
    sheen: 0.32,
    sheenColorHex: '#faf6eb',
    sheenRoughness: 0.45,
    ior: 1.45,
    specularIntensity: 0.66,
    envMapIntensity: 0.92,
    bumpStrength: 0.0026,
    triScale: 16.0,
    texKind: 'collagen',
    defaultOpacity: 1.0,
  },
  tendon: {
    colorHex: '#efe9da',
    creviceHex: '#9c917b',
    ridgeHex: '#fdfbf3',
    sssHex: '#f5e6c8',
    sssStrength: 0.18,
    rimHex: '#fdfbf3',
    rimStrength: 0.28,
    roughness: 0.30,
    clearcoat: 0.28,
    clearcoatRoughness: 0.19,
    sheen: 0.38,
    sheenColorHex: '#fdfbf3',
    sheenRoughness: 0.40,
    ior: 1.46,
    specularIntensity: 0.72,
    envMapIntensity: 0.98,
    bumpStrength: 0.0028,
    triScale: 19.0,
    texKind: 'collagen',
    defaultOpacity: 1.0,
  },
  capsule: {
    colorHex: '#ddd5c1',
    creviceHex: '#8c826c',
    ridgeHex: '#efe9da',
    sssHex: '#eadbc0',
    sssStrength: 0.16,
    rimHex: '#efe9da',
    rimStrength: 0.16,
    roughness: 0.44,
    clearcoat: 0.16,
    clearcoatRoughness: 0.28,
    sheen: 0.18,
    sheenColorHex: '#ede6d3',
    sheenRoughness: 0.58,
    ior: 1.43,
    specularIntensity: 0.52,
    envMapIntensity: 0.80,
    bumpStrength: 0.0020,
    triScale: 12.0,
    texKind: 'collagen',
    defaultOpacity: 0.72,
  },
  bursa: {
    colorHex: '#a6c7d6',
    creviceHex: '#50788e',
    ridgeHex: '#d6e9f2',
    sssHex: '#9cd2eb',
    sssStrength: 0.30,
    rimHex: '#d6e9f2',
    rimStrength: 0.24,
    roughness: 0.20,
    clearcoat: 0.52,
    clearcoatRoughness: 0.14,
    sheen: 0.12,
    sheenColorHex: '#cbe4f0',
    sheenRoughness: 0.42,
    ior: 1.42,
    specularIntensity: 0.75,
    envMapIntensity: 1.02,
    bumpStrength: 0.0008,
    triScale: 9.0,
    texKind: 'cartilage',
    defaultOpacity: 0.42,
  },
  muscle: {
    colorHex: '#82211e',
    creviceHex: '#320908',
    ridgeHex: '#b85c54',
    sssHex: '#e83b28',
    sssStrength: 0.30,
    rimHex: '#c2837a',
    rimStrength: 0.22,
    roughness: 0.38,
    clearcoat: 0.40,
    clearcoatRoughness: 0.20,
    sheen: 0.24,
    sheenColorHex: '#c8726a',
    sheenRoughness: 0.50,
    ior: 1.44,
    specularIntensity: 0.64,
    envMapIntensity: 0.90,
    bumpStrength: 0.0036,
    triScale: 14.5,
    texKind: 'muscle',
    defaultOpacity: 1.0,
  },
  // Living surgical artery — NO PVC gloss! Warm deep crimson + pinkish adventitia rim + vasa vasorum
  artery: {
    colorHex: '#962026',
    creviceHex: '#3a090c',
    ridgeHex: '#c4635f',
    sssHex: '#ff4030',
    sssStrength: 0.34,
    rimHex: '#d9958c',
    rimStrength: 0.28,
    roughness: 0.32,
    clearcoat: 0.38,
    clearcoatRoughness: 0.24,
    sheen: 0.20,
    sheenColorHex: '#d9958c',
    sheenRoughness: 0.46,
    ior: 1.45,
    specularIntensity: 0.72,
    envMapIntensity: 0.98,
    bumpStrength: 0.0018,
    triScale: 16.0,
    texKind: 'artery',
    defaultOpacity: 1.0,
  },
  // Living surgical vein — desaturated slate-indigo/plum + soft adventitia + wall translucency
  vein: {
    colorHex: '#2e3f66',
    creviceHex: '#13192e',
    ridgeHex: '#5e7199',
    sssHex: '#6d5894',
    sssStrength: 0.28,
    rimHex: '#7d8fb5',
    rimStrength: 0.24,
    roughness: 0.34,
    clearcoat: 0.36,
    clearcoatRoughness: 0.26,
    sheen: 0.18,
    sheenColorHex: '#7d8fb5',
    sheenRoughness: 0.48,
    ior: 1.44,
    specularIntensity: 0.68,
    envMapIntensity: 0.95,
    bumpStrength: 0.0017,
    triScale: 16.0,
    texKind: 'vein',
    defaultOpacity: 1.0,
  },
  nerve: {
    colorHex: '#e0be68',
    creviceHex: '#8a6a24',
    ridgeHex: '#f5dfa0',
    sssHex: '#f7d97e',
    sssStrength: 0.24,
    rimHex: '#f5dfa0',
    rimStrength: 0.22,
    roughness: 0.29,
    clearcoat: 0.38,
    clearcoatRoughness: 0.18,
    sheen: 0.22,
    sheenColorHex: '#f5dfa0',
    sheenRoughness: 0.44,
    ior: 1.45,
    specularIntensity: 0.70,
    envMapIntensity: 0.96,
    bumpStrength: 0.0022,
    triScale: 18.0,
    texKind: 'nerve',
    defaultOpacity: 1.0,
  },
  fascia: {
    colorHex: '#eae3d4',
    creviceHex: '#9e937c',
    ridgeHex: '#f7f3ea',
    sssHex: '#f2e8d4',
    sssStrength: 0.20,
    rimHex: '#f7f3ea',
    rimStrength: 0.24,
    roughness: 0.35,
    clearcoat: 0.28,
    clearcoatRoughness: 0.22,
    sheen: 0.30,
    sheenColorHex: '#f7f3ea',
    sheenRoughness: 0.48,
    ior: 1.43,
    specularIntensity: 0.62,
    envMapIntensity: 0.88,
    bumpStrength: 0.0018,
    triScale: 13.0,
    texKind: 'collagen',
    defaultOpacity: 0.58,
  },
  skin: {
    colorHex: '#cca084',
    creviceHex: '#82503a',
    ridgeHex: '#e4c2ac',
    sssHex: '#ff7854',
    sssStrength: 0.42,
    rimHex: '#e4b39c',
    rimStrength: 0.16,
    roughness: 0.50,
    clearcoat: 0.08,
    clearcoatRoughness: 0.40,
    sheen: 0.20,
    sheenColorHex: '#e6bfa8',
    sheenRoughness: 0.66,
    ior: 1.40,
    specularIntensity: 0.46,
    envMapIntensity: 0.78,
    bumpStrength: 0.0016,
    triScale: 18.0,
    texKind: 'skin',
    defaultOpacity: 1.0,
  },
  nail: {
    colorHex: '#e6bfb3',
    creviceHex: '#ad8478',
    ridgeHex: '#f7dfd6',
    sssHex: '#f5b09a',
    sssStrength: 0.22,
    rimHex: '#f7dfd6',
    rimStrength: 0.18,
    roughness: 0.21,
    clearcoat: 0.50,
    clearcoatRoughness: 0.13,
    sheen: 0.0,
    sheenColorHex: '#ffffff',
    sheenRoughness: 0.5,
    ior: 1.50,
    specularIntensity: 0.78,
    envMapIntensity: 1.08,
    bumpStrength: 0.0006,
    triScale: 14.0,
    texKind: 'collagen',
    defaultOpacity: 1.0,
  },
};

const DIDACTIC_PRESETS: Record<TissueKind, TissuePreset> = {
  ...PHOTOREAL_PRESETS,
  artery: {
    ...PHOTOREAL_PRESETS.artery,
    colorHex: '#c21d22',
    creviceHex: '#59080c',
    ridgeHex: '#e8585c',
    sssHex: '#ff4a40',
    sssStrength: 0.24,
    rimHex: '#ff8a80',
    rimStrength: 0.18,
    roughness: 0.28,
    clearcoat: 0.48,
    clearcoatRoughness: 0.18,
  },
  vein: {
    ...PHOTOREAL_PRESETS.vein,
    colorHex: '#23508e',
    creviceHex: '#0b2042',
    ridgeHex: '#5c8ed6',
    sssHex: '#4f7bd9',
    sssStrength: 0.22,
    rimHex: '#84b0f0',
    rimStrength: 0.18,
    roughness: 0.30,
    clearcoat: 0.44,
    clearcoatRoughness: 0.20,
  },
  nerve: {
    ...PHOTOREAL_PRESETS.nerve,
    colorHex: '#ebc44b',
    creviceHex: '#946e14',
    ridgeHex: '#fff0a6',
    sssHex: '#ffdf70',
    sssStrength: 0.20,
  },
  muscle: {
    ...PHOTOREAL_PRESETS.muscle,
    colorHex: '#9d2b25',
    creviceHex: '#420c0a',
    ridgeHex: '#cc5e56',
  },
  cartilage: {
    ...PHOTOREAL_PRESETS.cartilage,
    colorHex: '#9ecde0',
    creviceHex: '#477a91',
    ridgeHex: '#d9f0fa',
  },
};

export function getPreset(kind: TissueKind, style: VisualStyle): TissuePreset {
  return style === 'didactic' ? DIDACTIC_PRESETS[kind] : PHOTOREAL_PRESETS[kind];
}

// Fast deterministic periodic integer hash in [0..1]
function pHash(ix: number, iy: number, period: number, seed: number): number {
  let x = ((ix % period) + period) % period;
  let y = ((iy % period) + period) % period;
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(seed | 0, 1442695041);
  h = (h ^ (h >>> 13)) | 0;
  h = Math.imul(h, 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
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

function fbmTile(u: number, v: number, basePeriod: number, seed: number, octaves = 3): number {
  let val = 0;
  let amp = 0.56;
  let norm = 0;
  let p = basePeriod;
  for (let o = 0; o < octaves; o++) {
    val += smoothNoise(u, v, p, seed + o * 31) * amp;
    norm += amp;
    p *= 2;
    amp *= 0.5;
  }
  return val / norm;
}

// Tileable Voronoi edge distance in [0..1] (0 = on capillary/ridge web, 1 = cell center)
function voronoiEdge(u: number, v: number, cells: number, seed: number): number {
  const px = u * cells;
  const py = v * cells;
  const cx = Math.floor(px);
  const cy = Math.floor(py);
  let d1 = 99.0;
  let d2 = 99.0;
  for (let oy = -1; oy <= 1; oy++) {
    for (let ox = -1; ox <= 1; ox++) {
      const gx = cx + ox;
      const gy = cy + oy;
      const jx = pHash(gx, gy, cells, seed);
      const jy = pHash(gx, gy, cells, seed + 19);
      const dx = ox + jx - (px - cx);
      const dy = oy + jy - (py - cy);
      const d = Math.sqrt(dx * dx + dy * dy);
      if (d < d1) {
        d2 = d1;
        d1 = d;
      } else if (d < d2) {
        d2 = d;
      }
    }
  }
  return Math.max(0, Math.min(1, d2 - d1));
}

function clamp255(v: number): number {
  return Math.max(0, Math.min(255, Math.round(v)));
}

function buildProceduralPair(kind: TexKind): TexturePair {
  const size = kind === 'cartilage' ? 256 : 512;

  const aCanvas = document.createElement('canvas');
  aCanvas.width = size;
  aCanvas.height = size;
  const aCtx = aCanvas.getContext('2d')!;
  const aImg = aCtx.createImageData(size, size);

  const rCanvas = document.createElement('canvas');
  rCanvas.width = size;
  rCanvas.height = size;
  const rCtx = rCanvas.getContext('2d')!;
  const rImg = rCtx.createImageData(size, size);

  for (let y = 0; y < size; y++) {
    const v = y / size;
    for (let x = 0; x < size; x++) {
      const u = x / size;
      let ar = 1.0;
      let ag = 1.0;
      let ab = 1.0;
      let h = 0.5;
      let rough = 0.5;

      if (kind === 'bone') {
        const macro = fbmTile(u, v, 6, 3, 3);
        const grain = smoothNoise(u, v, 40, 17);
        const pore = voronoiEdge(u, v, 20, 41);
        const pit = pore > 0.42 ? (pore - 0.42) * 0.7 : 0.0;
        const m = 0.86 + 0.18 * macro - pit * 0.16;
        ar = m * 1.02;
        ag = m * (0.99 - 0.04 * (1 - macro));
        ab = m * (0.94 - 0.06 * (1 - macro));
        h = 0.56 * macro + 0.28 * grain - pit * 0.45;
        rough = 0.35 + 0.52 * (1.0 - macro) + pit * 0.3;
      } else if (kind === 'cartilage') {
        const soft = fbmTile(u, v, 5, 11, 3);
        const cell = voronoiEdge(u, v, 10, 29);
        ar = 0.94 + 0.08 * soft;
        ag = 0.97 + 0.05 * soft;
        ab = 0.99 + 0.04 * cell;
        h = 0.65 * soft + 0.35 * cell;
        rough = 0.25 + 0.35 * (1.0 - soft);
      } else if (kind === 'collagen') {
        const warp = smoothNoise(u, v, 6, 13) * 0.045;
        const band = 0.5 + 0.5 * Math.sin((u + warp) * 38.0 * Math.PI * 2);
        const fine = 0.5 + 0.5 * Math.sin((u + warp * 1.3) * 92.0 * Math.PI * 2);
        const sub = fbmTile(u, v, 10, 7, 2);
        const m = 0.88 + 0.15 * band + 0.04 * fine;
        ar = m * 1.01;
        ag = m * 1.0;
        ab = m * 0.97;
        h = 0.52 * band + 0.22 * fine + 0.26 * sub;
        rough = 0.30 + 0.48 * (1.0 - band);
      } else if (kind === 'muscle') {
        const warp = fbmTile(u, v, 4, 23, 2) * 0.07;
        const fiber = 0.5 + 0.5 * Math.sin((u + warp) * 30.0 * Math.PI * 2);
        const fine = 0.5 + 0.5 * Math.sin((u + warp * 1.5) * 76.0 * Math.PI * 2);
        const perim = voronoiEdge(u + warp * 0.5, v * 0.5, 14, 53);
        const perimLine = perim < 0.055 ? (0.055 - perim) / 0.055 : 0.0;
        // Perimysium streaks shift color gently toward pale dusty rose-gray
        const base = 0.78 + 0.32 * fiber + 0.08 * fine;
        ar = base + perimLine * 0.22;
        ag = base * 0.92 + perimLine * 0.36;
        ab = base * 0.90 + perimLine * 0.34;
        h = 0.46 * fiber + 0.22 * fine + 0.20 * perimLine + 0.12 * warp;
        rough = 0.26 + 0.58 * (1.0 - fiber) + perimLine * 0.22;
      } else if (kind === 'artery') {
        const soft = fbmTile(u, v, 6, 37, 3);
        const elastic = 0.5 + 0.5 * Math.sin((v + soft * 0.08) * 26.0 * Math.PI * 2);
        const vv = voronoiEdge(u + soft * 0.06, v + soft * 0.05, 12, 71);
        const cap = vv < 0.06 ? (0.06 - vv) / 0.06 : 0.0;
        // Subtle vasa vasorum capillary web + adventitia tonal variation
        const m = 0.88 + 0.18 * soft - cap * 0.18;
        ar = m * 1.03 - cap * 0.05;
        ag = m * 0.94 + cap * 0.10;
        ab = m * 0.93 + cap * 0.14;
        h = 0.48 * soft + 0.24 * elastic + 0.28 * cap;
        rough = 0.36 + 0.42 * (1.0 - soft) + cap * 0.22;
      } else if (kind === 'vein') {
        const soft = fbmTile(u, v, 6, 47, 3);
        const marble = smoothNoise(u * 1.5, v * 0.7, 10, 61);
        const vv = voronoiEdge(u + soft * 0.05, v + soft * 0.06, 11, 83);
        const cap = vv < 0.065 ? (0.065 - vv) / 0.065 : 0.0;
        const m = 0.84 + 0.22 * soft + 0.08 * marble;
        ar = m * 0.96 + cap * 0.14;
        ag = m * 0.97 + cap * 0.08;
        ab = m * 1.02 - cap * 0.04;
        h = 0.52 * soft + 0.22 * marble + 0.26 * cap;
        rough = 0.34 + 0.44 * (1.0 - marble) + cap * 0.24;
      } else if (kind === 'nerve') {
        const warp = smoothNoise(u, v, 6, 19) * 0.04;
        const fasc = 0.5 + 0.5 * Math.sin((u + warp) * 24.0 * Math.PI * 2);
        // Subtle transverse Bands of Fontana
        const fontana = 0.5 + 0.5 * Math.sin((v + warp * 0.5) * 44.0 * Math.PI * 2);
        const m = 0.88 + 0.14 * fasc + 0.06 * fontana;
        ar = m * 1.02;
        ag = m * 1.00;
        ab = m * 0.92;
        h = 0.48 * fasc + 0.34 * fontana + 0.18 * smoothNoise(u, v, 16, 67);
        rough = 0.32 + 0.46 * (1.0 - fasc);
      } else {
        // Living skin: delicate melanin/capillary mottling + Voronoi micro-pores + Langer lines
        const macro = fbmTile(u, v, 6, 59, 3);
        const capillary = fbmTile(u + 0.13, v + 0.27, 12, 89, 2);
        const pore = voronoiEdge(u, v, 28, 97);
        const poreDip = pore > 0.38 ? (pore - 0.38) * 0.9 : 0.0;
        const langer = 0.5 + 0.5 * Math.sin((u + v * 0.4 + macro * 0.05) * 32.0 * Math.PI * 2);
        const m = 0.90 + 0.14 * macro - poreDip * 0.10;
        ar = m + (capillary - 0.5) * 0.10;
        ag = m - (capillary - 0.5) * 0.04;
        ab = m - (capillary - 0.5) * 0.05;
        h = 0.45 * macro + 0.28 * langer + 0.12 * capillary - poreDip * 0.45;
        rough = 0.44 + 0.40 * (1.0 - langer) + poreDip * 0.20;
      }

      const i = (y * size + x) * 4;
      aImg.data[i] = clamp255(ar * 255);
      aImg.data[i + 1] = clamp255(ag * 255);
      aImg.data[i + 2] = clamp255(ab * 255);
      aImg.data[i + 3] = clamp255(Math.max(0, Math.min(1, h)) * 255);

      const rc = clamp255(Math.max(0, Math.min(1, rough)) * 255);
      rImg.data[i] = rc;
      rImg.data[i + 1] = rc;
      rImg.data[i + 2] = rc;
      rImg.data[i + 3] = 255;
    }
  }
  aCtx.putImageData(aImg, 0, 0);
  rCtx.putImageData(rImg, 0, 0);

  const albedoHeightMap = new THREE.CanvasTexture(aCanvas);
  albedoHeightMap.wrapS = THREE.RepeatWrapping;
  albedoHeightMap.wrapT = THREE.RepeatWrapping;
  albedoHeightMap.anisotropy = 4;
  albedoHeightMap.colorSpace = THREE.SRGBColorSpace;
  albedoHeightMap.needsUpdate = true;

  const roughnessMap = new THREE.CanvasTexture(rCanvas);
  roughnessMap.wrapS = THREE.RepeatWrapping;
  roughnessMap.wrapT = THREE.RepeatWrapping;
  roughnessMap.anisotropy = 4;
  roughnessMap.colorSpace = THREE.NoColorSpace;
  roughnessMap.needsUpdate = true;

  return { albedoHeightMap, roughnessMap };
}

export function classifyTissue(
  layer: LayerId,
  atlasId: string,
  origMat?: THREE.Material,
): TissueKind {
  const al = atlasId.toLowerCase();
  const matName = (origMat?.name || '').toLowerCase();

  if (matName.includes('cancellous')) return 'cancellous';
  // CRITICAL FIX (v3.3): restore all 198 muscular tendons + Achilles tendon!
  if (matName.includes('tendon') || al.startsWith('tendon.') || al.includes('tendon_of_')) {
    return 'tendon';
  }
  // CRITICAL FIX (v3.3): restore spinal dura mater as fibrous pearlescent membrane!
  if (layer === 'L7' && (matName.includes('fascia') || al.includes('dura'))) {
    return 'fascia';
  }

  if (layer === 'L1_contexto') return 'context';
  if (layer === 'L1') return 'bone';
  if (layer === 'L2') {
    if (al.includes('labrum') || al.includes('menisc') || al.includes('annulus') || al.includes('disc')) {
      return 'labrum';
    }
    return 'cartilage';
  }
  if (layer === 'L3') {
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

interface OoaShaderUniforms {
  uTriAlbedo: { value: THREE.Texture };
  uTriRough: { value: THREE.Texture };
  uTriScale: { value: number };
  uBumpStrength: { value: number };
  uCreviceColor: { value: THREE.Color };
  uRidgeColor: { value: THREE.Color };
  uSssColor: { value: THREE.Color };
  uSssStrength: { value: number };
  uRimColor: { value: THREE.Color };
  uRimStrength: { value: number };
}

function attachOoaShader(
  mat: THREE.MeshPhysicalMaterial,
  tex: TexturePair,
  preset: TissuePreset,
  hasVertexColors: boolean,
  isBaked: boolean,
): void {
  const uniforms: OoaShaderUniforms = {
    uTriAlbedo: { value: tex.albedoHeightMap },
    uTriRough: { value: tex.roughnessMap },
    uTriScale: { value: preset.triScale },
    uBumpStrength: { value: preset.bumpStrength },
    uCreviceColor: { value: new THREE.Color(preset.creviceHex) },
    uRidgeColor: { value: new THREE.Color(preset.ridgeHex) },
    uSssColor: { value: new THREE.Color(preset.sssHex) },
    uSssStrength: { value: preset.sssStrength },
    uRimColor: { value: new THREE.Color(preset.rimHex) },
    uRimStrength: { value: preset.rimStrength },
  };
  mat.userData.ooaUniforms = uniforms;
  mat.customProgramCacheKey = () => `ooa_v33_${hasVertexColors ? 1 : 0}_${isBaked ? 1 : 0}`;

  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    // Rest-pose object-space triplanar coordinates (pre-skinning = 0 sliding on articulation!)
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vOoaTriPos;
varying vec3 vOoaTriNorm;`,
      )
      .replace(
        '#include <skinning_vertex>',
        `vOoaTriPos = position;
vOoaTriNorm = length(normal) > 0.001 ? normalize(normal) : vec3(0.0, 1.0, 0.0);
#include <skinning_vertex>`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vOoaTriPos;
varying vec3 vOoaTriNorm;
uniform sampler2D uTriAlbedo;
uniform sampler2D uTriRough;
uniform float uTriScale;
uniform float uBumpStrength;
uniform vec3 uCreviceColor;
uniform vec3 uRidgeColor;
uniform vec3 uSssColor;
uniform float uSssStrength;
uniform vec3 uRimColor;
uniform float uRimStrength;

vec4 ooaSampleTri(sampler2D t, vec3 p, vec3 w) {
  return texture2D(t, p.zy) * w.x + texture2D(t, p.xz) * w.y + texture2D(t, p.xy) * w.z;
}

vec3 ooaPerturbNormal(vec3 surfPos, vec3 surfNorm, float h, float strength) {
  vec3 vSigmaX = dFdx(surfPos);
  vec3 vSigmaY = dFdy(surfPos);
  vec3 vN = normalize(surfNorm);
  vec3 r1 = cross(vSigmaY, vN);
  vec3 r2 = cross(vN, vSigmaX);
  float fDet = dot(vSigmaX, r1);
  if (abs(fDet) < 1e-8) return vN;
  float dHdx = dFdx(h) * strength;
  float dHdy = dFdy(h) * strength;
  vec3 vGrad = sign(fDet) * (dHdx * r1 + dHdy * r2);
  return normalize(abs(fDet) * vN - vGrad);
}`,
      )
      .replace(
        '#include <map_fragment>',
        `float ooaHeight = 0.5;
vec3 ooaTriW = pow(abs(normalize(vOoaTriNorm)), vec3(4.0));
ooaTriW /= max(dot(ooaTriW, vec3(1.0)), 1e-4);
#ifdef USE_MAP
  #include <map_fragment>
#else
  vec4 ooaTa = ooaSampleTri(uTriAlbedo, vOoaTriPos * uTriScale, ooaTriW);
  diffuseColor.rgb *= ooaTa.rgb;
  ooaHeight = ooaTa.a;
#endif`,
      )
      .replace(
        '#include <color_fragment>',
        `vec3 ooaPhys = vec3(1.0, 0.5, 0.15);
#if defined( USE_COLOR_ALPHA ) || defined( USE_COLOR )
  ooaPhys = vColor.rgb;
#endif
float ooaAo = mix(0.28, 1.0, clamp(ooaPhys.r, 0.0, 1.0));
diffuseColor.rgb = mix(uCreviceColor, diffuseColor.rgb, ooaAo);
float ooaCav = smoothstep(0.49, 0.18, ooaPhys.g);
float ooaRdg = smoothstep(0.53, 0.85, ooaPhys.g);
diffuseColor.rgb = mix(diffuseColor.rgb, uCreviceColor * 0.92, ooaCav * 0.48);
diffuseColor.rgb = mix(diffuseColor.rgb, uRidgeColor, ooaRdg * 0.28);`,
      )
      .replace(
        '#include <roughnessmap_fragment>',
        `#ifdef USE_ROUGHNESSMAP
  #include <roughnessmap_fragment>
#else
  float roughnessFactor = roughness;
  float ooaTr = ooaSampleTri(uTriRough, vOoaTriPos * uTriScale, ooaTriW).g;
  roughnessFactor = clamp(roughness * mix(0.76, 1.24, ooaTr), 0.05, 1.0);
#endif`,
      )
      .replace(
        '#include <normal_fragment_maps>',
        `#ifdef USE_NORMALMAP_TANGENTSPACE
  #include <normal_fragment_maps>
#else
  normal = ooaPerturbNormal(-vViewPosition, normal, ooaHeight, uBumpStrength * 1.35);
#endif`,
      )
      .replace(
        '#include <lights_fragment_end>',
        `#include <lights_fragment_end>
float ooaNdv = saturate(dot(normalize(normal), normalize(vViewPosition)));
float ooaRim = pow(1.0 - ooaNdv, 2.6);
float ooaThin = clamp(ooaPhys.b, 0.0, 1.0);
float ooaSssMask = (0.28 + 0.72 * ooaThin) * (0.25 + 0.75 * ooaRim);
reflectedLight.directDiffuse += uSssColor * (uSssStrength * ooaSssMask * 0.62);
reflectedLight.indirectDiffuse += uRimColor * (uRimStrength * ooaRim * 0.52);`,
      );
  };
}

export class TissueMaterialLibrary {
  private textures: Record<TexKind, TexturePair>;

  constructor() {
    this.textures = {
      bone: buildProceduralPair('bone'),
      cartilage: buildProceduralPair('cartilage'),
      collagen: buildProceduralPair('collagen'),
      muscle: buildProceduralPair('muscle'),
      artery: buildProceduralPair('artery'),
      vein: buildProceduralPair('vein'),
      nerve: buildProceduralPair('nerve'),
      skin: buildProceduralPair('skin'),
    };
  }

  public upgradeToPhotorealMaterial(
    origMat: THREE.Material | undefined,
    layer: LayerId,
    atlasId: string,
    hasVertexColors: boolean,
    style: VisualStyle = 'photoreal',
  ): { material: THREE.MeshPhysicalMaterial; kind: TissueKind } {
    const kind = classifyTissue(layer, atlasId, origMat);
    const p = getPreset(kind, style);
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
      vertexColors: hasVertexColors,
      side: THREE.DoubleSide,
      opacity,
      transparent: opacity < 0.985,
      depthWrite: opacity >= 0.94,
    });

    attachOoaShader(mat, tex, p, hasVertexColors, false);
    return { material: mat, kind };
  }

  public applyStyleToMaterial(
    mat: THREE.MeshPhysicalMaterial,
    kind: TissueKind,
    style: VisualStyle,
    isBaked: boolean,
  ): THREE.Color {
    const p = getPreset(kind, style);
    // Keep neutral white base multiplier when baked 2K albedo map supplies color
    mat.color.set(isBaked && style === 'photoreal' ? '#ffffff' : p.colorHex);
    mat.roughness = isBaked ? 1.0 : p.roughness;
    mat.clearcoat = p.clearcoat;
    mat.clearcoatRoughness = p.clearcoatRoughness;
    mat.sheen = p.sheen;
    mat.sheenColor.set(p.sheenColorHex);
    mat.sheenRoughness = p.sheenRoughness;
    mat.ior = p.ior;
    mat.specularIntensity = p.specularIntensity;
    mat.envMapIntensity = p.envMapIntensity;

    const u = mat.userData.ooaUniforms as OoaShaderUniforms | undefined;
    if (u) {
      u.uTriScale.value = p.triScale;
      u.uBumpStrength.value = p.bumpStrength;
      u.uCreviceColor.value.set(p.creviceHex);
      u.uRidgeColor.value.set(p.ridgeHex);
      u.uSssColor.value.set(p.sssHex);
      u.uSssStrength.value = p.sssStrength;
      u.uRimColor.value.set(p.rimHex);
      u.uRimStrength.value = p.rimStrength;
    }
    return mat.color.clone();
  }

  public setBakedMapsOnMaterial(
    mat: THREE.MeshPhysicalMaterial,
    kind: TissueKind,
    style: VisualStyle,
    hasVertexColors: boolean,
    baked: BakedHeroMaps | null,
  ): THREE.Color {
    const p = getPreset(kind, style);
    const tex = this.textures[p.texKind];
    const isBaked = baked !== null;
    if (baked) {
      mat.map = baked.albedo;
      mat.normalMap = baked.normal;
      mat.normalScale.set(1.0, 1.0);
      mat.roughnessMap = baked.roughness;
      mat.roughness = 1.0;
      mat.color.set(style === 'photoreal' ? '#ffffff' : p.colorHex);
    } else {
      mat.map = null;
      mat.normalMap = null;
      mat.roughnessMap = null;
      mat.roughness = p.roughness;
      mat.color.set(p.colorHex);
    }
    attachOoaShader(mat, tex, p, hasVertexColors, isBaked);
    mat.needsUpdate = true;
    return mat.color.clone();
  }

  public dispose(): void {
    for (const pair of Object.values(this.textures)) {
      pair.albedoHeightMap.dispose();
      pair.roughnessMap.dispose();
    }
  }
}
