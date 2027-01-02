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
  albedoMap: THREE.CanvasTexture;
  normalRoughMap: THREE.CanvasTexture;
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
  normalStrength: number;
  curvStrength: number;
  triScale: number;
  texKind: TexKind;
  defaultOpacity: number;
  xrayDensity: number;
  xrayTintHex: string;
}

const PHOTOREAL_PRESETS: Record<TissueKind, TissuePreset> = {
  bone: {
    colorHex: '#e6dac0',
    creviceHex: '#6e5232',
    ridgeHex: '#f5eedb',
    sssHex: '#e6b88a',
    sssStrength: 0.12,
    rimHex: '#f4ecd8',
    rimStrength: 0.10,
    roughness: 0.48,
    clearcoat: 0.10,
    clearcoatRoughness: 0.36,
    sheen: 0.0,
    sheenColorHex: '#f5ebd3',
    sheenRoughness: 0.8,
    ior: 1.48,
    specularIntensity: 0.52,
    envMapIntensity: 0.82,
    normalStrength: 0.22,
    curvStrength: 0.22,
    triScale: 5.5,
    texKind: 'bone',
    defaultOpacity: 1.0,
    xrayDensity: 1.0,
    xrayTintHex: '#dceeff',
  },
  cancellous: {
    colorHex: '#9c4430',
    creviceHex: '#42160d',
    ridgeHex: '#c86f54',
    sssHex: '#d95b3c',
    sssStrength: 0.08,
    rimHex: '#c86f54',
    rimStrength: 0.06,
    roughness: 0.84,
    clearcoat: 0.02,
    clearcoatRoughness: 0.65,
    sheen: 0.0,
    sheenColorHex: '#c87255',
    sheenRoughness: 0.9,
    ior: 1.42,
    specularIntensity: 0.30,
    envMapIntensity: 0.54,
    normalStrength: 0.42,
    curvStrength: 0.22,
    triScale: 14.0,
    texKind: 'bone',
    defaultOpacity: 1.0,
    xrayDensity: 1.0,
    xrayTintHex: '#dceeff',
  },
  context: {
    colorHex: '#d9ceb6',
    creviceHex: '#9a8e76',
    ridgeHex: '#eae2d0',
    sssHex: '#e0cca8',
    sssStrength: 0.04,
    rimHex: '#eae2d0',
    rimStrength: 0.05,
    roughness: 0.62,
    clearcoat: 0.03,
    clearcoatRoughness: 0.48,
    sheen: 0.0,
    sheenColorHex: '#e6decb',
    sheenRoughness: 0.85,
    ior: 1.42,
    specularIntensity: 0.32,
    envMapIntensity: 0.52,
    normalStrength: 0.08,
    curvStrength: 0.0,
    triScale: 5.0,
    texKind: 'bone',
    defaultOpacity: 0.34,
    xrayDensity: 0.45,
    xrayTintHex: '#a9c6e0',
  },
  cartilage: {
    colorHex: '#c4dbe3',
    creviceHex: '#688b9c',
    ridgeHex: '#e2f1f5',
    sssHex: '#9ad8f0',
    sssStrength: 0.36,
    rimHex: '#dff2f8',
    rimStrength: 0.22,
    roughness: 0.16,
    clearcoat: 0.72,
    clearcoatRoughness: 0.09,
    sheen: 0.14,
    sheenColorHex: '#e2f1f5',
    sheenRoughness: 0.38,
    ior: 1.46,
    specularIntensity: 0.84,
    envMapIntensity: 1.12,
    normalStrength: 0.06,
    curvStrength: 0.0,
    triScale: 4.5,
    texKind: 'cartilage',
    defaultOpacity: 0.96,
    xrayDensity: 0.22,
    xrayTintHex: '#7ba7c7',
  },
  labrum: {
    colorHex: '#d7ceba',
    creviceHex: '#7b725e',
    ridgeHex: '#eae3d3',
    sssHex: '#e6d8bc',
    sssStrength: 0.18,
    rimHex: '#efe8d8',
    rimStrength: 0.14,
    roughness: 0.34,
    clearcoat: 0.20,
    clearcoatRoughness: 0.24,
    sheen: 0.16,
    sheenColorHex: '#efe8d8',
    sheenRoughness: 0.52,
    ior: 1.44,
    specularIntensity: 0.58,
    envMapIntensity: 0.86,
    normalStrength: 0.14,
    curvStrength: 0.15,
    triScale: 7.5,
    texKind: 'collagen',
    defaultOpacity: 1.0,
    xrayDensity: 0.22,
    xrayTintHex: '#7ba7c7',
  },
  ligament: {
    colorHex: '#e8e0cf',
    creviceHex: '#9c917b',
    ridgeHex: '#faf6eb',
    sssHex: '#f5e6c8',
    sssStrength: 0.16,
    rimHex: '#faf6eb',
    rimStrength: 0.20,
    roughness: 0.34,
    clearcoat: 0.22,
    clearcoatRoughness: 0.22,
    sheen: 0.30,
    sheenColorHex: '#faf6eb',
    sheenRoughness: 0.45,
    ior: 1.45,
    specularIntensity: 0.64,
    envMapIntensity: 0.90,
    normalStrength: 0.24,
    curvStrength: 0.15,
    triScale: 9.0,
    texKind: 'collagen',
    defaultOpacity: 1.0,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  tendon: {
    colorHex: '#efe9da',
    creviceHex: '#9c917b',
    ridgeHex: '#fdfbf3',
    sssHex: '#f5e6c8',
    sssStrength: 0.16,
    rimHex: '#fdfbf3',
    rimStrength: 0.24,
    roughness: 0.30,
    clearcoat: 0.26,
    clearcoatRoughness: 0.20,
    sheen: 0.36,
    sheenColorHex: '#fdfbf3',
    sheenRoughness: 0.40,
    ior: 1.46,
    specularIntensity: 0.70,
    envMapIntensity: 0.96,
    normalStrength: 0.26,
    curvStrength: 0.15,
    triScale: 9.5,
    texKind: 'collagen',
    defaultOpacity: 1.0,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  capsule: {
    colorHex: '#ddd5c1',
    creviceHex: '#8c826c',
    ridgeHex: '#efe9da',
    sssHex: '#eadbc0',
    sssStrength: 0.14,
    rimHex: '#efe9da',
    rimStrength: 0.14,
    roughness: 0.44,
    clearcoat: 0.14,
    clearcoatRoughness: 0.28,
    sheen: 0.16,
    sheenColorHex: '#ede6d3',
    sheenRoughness: 0.58,
    ior: 1.43,
    specularIntensity: 0.50,
    envMapIntensity: 0.78,
    normalStrength: 0.14,
    curvStrength: 0.15,
    triScale: 7.0,
    texKind: 'collagen',
    defaultOpacity: 0.72,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  bursa: {
    colorHex: '#a6c7d6',
    creviceHex: '#50788e',
    ridgeHex: '#d6e9f2',
    sssHex: '#9cd2eb',
    sssStrength: 0.26,
    rimHex: '#d6e9f2',
    rimStrength: 0.20,
    roughness: 0.20,
    clearcoat: 0.50,
    clearcoatRoughness: 0.14,
    sheen: 0.12,
    sheenColorHex: '#cbe4f0',
    sheenRoughness: 0.42,
    ior: 1.42,
    specularIntensity: 0.72,
    envMapIntensity: 1.00,
    normalStrength: 0.06,
    curvStrength: 0.0,
    triScale: 5.0,
    texKind: 'cartilage',
    defaultOpacity: 0.42,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  muscle: {
    colorHex: '#82211e',
    creviceHex: '#320908',
    ridgeHex: '#b85c54',
    sssHex: '#e83b28',
    sssStrength: 0.26,
    rimHex: '#c2837a',
    rimStrength: 0.20,
    roughness: 0.38,
    clearcoat: 0.38,
    clearcoatRoughness: 0.20,
    sheen: 0.22,
    sheenColorHex: '#c8726a',
    sheenRoughness: 0.50,
    ior: 1.44,
    specularIntensity: 0.62,
    envMapIntensity: 0.88,
    normalStrength: 0.30,
    curvStrength: 0.15,
    triScale: 8.5,
    texKind: 'muscle',
    defaultOpacity: 1.0,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  // Smooth organic living artery — NO Voronoi scales, NO PVC glare!
  artery: {
    colorHex: '#962026',
    creviceHex: '#3a090c',
    ridgeHex: '#c4635f',
    sssHex: '#ff4030',
    sssStrength: 0.30,
    rimHex: '#d9958c',
    rimStrength: 0.26,
    roughness: 0.32,
    clearcoat: 0.36,
    clearcoatRoughness: 0.24,
    sheen: 0.20,
    sheenColorHex: '#d9958c',
    sheenRoughness: 0.48,
    ior: 1.45,
    specularIntensity: 0.70,
    envMapIntensity: 0.96,
    normalStrength: 0.10,
    curvStrength: 0.0,
    triScale: 6.0,
    texKind: 'artery',
    defaultOpacity: 1.0,
    xrayDensity: 0.78,
    xrayTintHex: '#ff6254',
  },
  // Smooth organic living vein — desaturated slate-indigo/plum + soft adventitia
  vein: {
    colorHex: '#2e3f66',
    creviceHex: '#13192e',
    ridgeHex: '#5e7199',
    sssHex: '#6d5894',
    sssStrength: 0.24,
    rimHex: '#7d8fb5',
    rimStrength: 0.22,
    roughness: 0.34,
    clearcoat: 0.34,
    clearcoatRoughness: 0.26,
    sheen: 0.18,
    sheenColorHex: '#7d8fb5',
    sheenRoughness: 0.48,
    ior: 1.44,
    specularIntensity: 0.66,
    envMapIntensity: 0.92,
    normalStrength: 0.10,
    curvStrength: 0.0,
    triScale: 6.0,
    texKind: 'vein',
    defaultOpacity: 1.0,
    xrayDensity: 0.68,
    xrayTintHex: '#5ca8ff',
  },
  nerve: {
    colorHex: '#e0be68',
    creviceHex: '#8a6a24',
    ridgeHex: '#f5dfa0',
    sssHex: '#f7d97e',
    sssStrength: 0.22,
    rimHex: '#f5dfa0',
    rimStrength: 0.20,
    roughness: 0.29,
    clearcoat: 0.36,
    clearcoatRoughness: 0.19,
    sheen: 0.20,
    sheenColorHex: '#f5dfa0',
    sheenRoughness: 0.44,
    ior: 1.45,
    specularIntensity: 0.68,
    envMapIntensity: 0.94,
    normalStrength: 0.16,
    curvStrength: 0.15,
    triScale: 8.5,
    texKind: 'nerve',
    defaultOpacity: 1.0,
    xrayDensity: 0.70,
    xrayTintHex: '#ffd65a',
  },
  fascia: {
    colorHex: '#eae3d4',
    creviceHex: '#9e937c',
    ridgeHex: '#f7f3ea',
    sssHex: '#f2e8d4',
    sssStrength: 0.18,
    rimHex: '#f7f3ea',
    rimStrength: 0.22,
    roughness: 0.35,
    clearcoat: 0.26,
    clearcoatRoughness: 0.22,
    sheen: 0.28,
    sheenColorHex: '#f7f3ea',
    sheenRoughness: 0.48,
    ior: 1.43,
    specularIntensity: 0.60,
    envMapIntensity: 0.86,
    normalStrength: 0.14,
    curvStrength: 0.15,
    triScale: 7.5,
    texKind: 'collagen',
    defaultOpacity: 0.58,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  skin: {
    colorHex: '#cca084',
    creviceHex: '#82503a',
    ridgeHex: '#e4c2ac',
    sssHex: '#ff7854',
    sssStrength: 0.36,
    rimHex: '#e4b39c',
    rimStrength: 0.14,
    roughness: 0.50,
    clearcoat: 0.08,
    clearcoatRoughness: 0.40,
    sheen: 0.18,
    sheenColorHex: '#e6bfa8',
    sheenRoughness: 0.66,
    ior: 1.40,
    specularIntensity: 0.44,
    envMapIntensity: 0.76,
    normalStrength: 0.09,
    curvStrength: 0.0,
    triScale: 7.0,
    texKind: 'skin',
    defaultOpacity: 1.0,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
  },
  nail: {
    colorHex: '#e6bfb3',
    creviceHex: '#ad8478',
    ridgeHex: '#f7dfd6',
    sssHex: '#f5b09a',
    sssStrength: 0.20,
    rimHex: '#f7dfd6',
    rimStrength: 0.16,
    roughness: 0.21,
    clearcoat: 0.48,
    clearcoatRoughness: 0.13,
    sheen: 0.0,
    sheenColorHex: '#ffffff',
    sheenRoughness: 0.5,
    ior: 1.50,
    specularIntensity: 0.76,
    envMapIntensity: 1.06,
    normalStrength: 0.05,
    curvStrength: 0.0,
    triScale: 6.0,
    texKind: 'collagen',
    defaultOpacity: 1.0,
    xrayDensity: 0.12,
    xrayTintHex: '#7394b0',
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
    sssStrength: 0.20,
    rimHex: '#ff8a80',
    rimStrength: 0.16,
    roughness: 0.28,
    clearcoat: 0.46,
    clearcoatRoughness: 0.18,
  },
  vein: {
    ...PHOTOREAL_PRESETS.vein,
    colorHex: '#23508e',
    creviceHex: '#0b2042',
    ridgeHex: '#5c8ed6',
    sssHex: '#4f7bd9',
    sssStrength: 0.18,
    rimHex: '#84b0f0',
    rimStrength: 0.16,
    roughness: 0.30,
    clearcoat: 0.42,
    clearcoatRoughness: 0.20,
  },
  nerve: {
    ...PHOTOREAL_PRESETS.nerve,
    colorHex: '#ebc44b',
    creviceHex: '#946e14',
    ridgeHex: '#fff0a6',
    sssHex: '#ffdf70',
    sssStrength: 0.18,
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
function pHash(ix: number, iy: number, periodX: number, periodY: number, seed: number): number {
  const x = ((ix % periodX) + periodX) % periodX;
  const y = ((iy % periodY) + periodY) % periodY;
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263) + Math.imul(seed | 0, 1442695041);
  h = (h ^ (h >>> 13)) | 0;
  h = Math.imul(h, 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

function smoothNoiseAniso(
  u: number,
  v: number,
  periodX: number,
  periodY: number,
  seed: number,
): number {
  const x = u * periodX;
  const y = v * periodY;
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const sx = fx * fx * (3 - 2 * fx);
  const sy = fy * fy * (3 - 2 * fy);
  const a = pHash(ix, iy, periodX, periodY, seed);
  const b = pHash(ix + 1, iy, periodX, periodY, seed);
  const c = pHash(ix, iy + 1, periodX, periodY, seed);
  const d = pHash(ix + 1, iy + 1, periodX, periodY, seed);
  return a + (b - a) * sx + (c - a) * sy + (a - b - c + d) * sx * sy;
}

function fbmAniso(
  u: number,
  v: number,
  basePX: number,
  basePY: number,
  seed: number,
  octaves = 3,
): number {
  let val = 0;
  let amp = 0.56;
  let norm = 0;
  let px = basePX;
  let py = basePY;
  for (let o = 0; o < octaves; o++) {
    val += smoothNoiseAniso(u, v, px, py, seed + o * 37) * amp;
    norm += amp;
    px *= 2;
    py *= 2;
    amp *= 0.5;
  }
  return val / norm;
}

function clamp255(v: number): number {
  return Math.max(0, Math.min(255, Math.round(v)));
}

/**
 * Generates smooth, seamless, Voronoi-free anatomical PBR pairs:
 * - albedoMap (sRGB): subtle organic tonal variation (+/- 3–6%)
 * - normalRoughMap (NoColorSpace): RGB = Sobel 3x3 tangent-space normal from Gaussian-smoothed height, A = roughness
 */
function buildProceduralPair(kind: TexKind): TexturePair {
  const size = kind === 'cartilage' ? 256 : 512;

  const aCanvas = document.createElement('canvas');
  aCanvas.width = size;
  aCanvas.height = size;
  const aCtx = aCanvas.getContext('2d')!;
  const aImg = aCtx.createImageData(size, size);

  const nrCanvas = document.createElement('canvas');
  nrCanvas.width = size;
  nrCanvas.height = size;
  const nrCtx = nrCanvas.getContext('2d')!;
  const nrImg = nrCtx.createImageData(size, size);

  const rawH = new Float32Array(size * size);
  const roughArr = new Float32Array(size * size);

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
        // Macro mineral mottling + gentle longitudinal Haversian striation (+/-6%)
        const macro = fbmAniso(u, v, 4, 4, 3, 3);
        const havers = fbmAniso(u, v, 14, 4, 17, 3);
        const fine = smoothNoiseAniso(u, v, 32, 32, 41);
        const m = 0.94 + 0.08 * macro + 0.04 * (havers - 0.5);
        ar = m * 1.01;
        ag = m * (1.0 - 0.015 * (1.0 - macro));
        ab = m * (0.985 - 0.025 * (1.0 - macro));
        h = 0.42 * macro + 0.36 * havers + 0.22 * fine;
        rough = 0.40 + 0.28 * (1.0 - macro) + 0.10 * (1.0 - havers);
      } else if (kind === 'cartilage') {
        // Almost mirror-smooth wet hyaline porcelain (+/-3%)
        const soft = fbmAniso(u, v, 3, 3, 11, 2);
        const micro = smoothNoiseAniso(u, v, 12, 12, 29);
        const m = 0.97 + 0.05 * soft;
        ar = m * 0.99;
        ag = m * 1.0;
        ab = m * 1.015;
        h = 0.72 * soft + 0.28 * micro;
        rough = 0.35 + 0.22 * (1.0 - soft);
      } else if (kind === 'collagen') {
        // Longitudinal collagen bundles via anisotropic domain-warped fBm (+/-6%)
        const warp = (fbmAniso(u, v, 3, 2, 13, 2) - 0.5) * 0.025;
        const bundle = fbmAniso(u + warp, v, 18, 4, 23, 3);
        const fine = smoothNoiseAniso(u + warp * 1.4, v, 42, 8, 53);
        const m = 0.94 + 0.10 * bundle + 0.03 * (fine - 0.5);
        ar = m * 1.005;
        ag = m;
        ab = m * 0.985;
        h = 0.62 * bundle + 0.38 * fine;
        rough = 0.34 + 0.32 * (1.0 - bundle);
      } else if (kind === 'muscle') {
        // Smooth organic muscle fascicles + subtle fBm perimysium streaks (ZERO Voronoi!)
        const warp = (fbmAniso(u, v, 3, 2, 23, 2) - 0.5) * 0.035;
        const fasc = fbmAniso(u + warp, v, 18, 3, 31, 3);
        const fine = fbmAniso(u + warp * 1.3, v, 38, 6, 47, 2);
        const ridgeSrc = fbmAniso(u + warp * 0.7, v, 8, 2, 71, 2);
        const perim = Math.max(0.0, 1.0 - Math.abs(ridgeSrc - 0.5) * 16.0);
        const perimSoft = perim * perim * 0.45;
        const m = 0.89 + 0.18 * fasc + 0.05 * (fine - 0.5);
        ar = m + perimSoft * 0.14;
        ag = m * 0.95 + perimSoft * 0.24;
        ab = m * 0.93 + perimSoft * 0.22;
        h = 0.54 * fasc + 0.30 * fine + 0.16 * perimSoft;
        rough = 0.30 + 0.38 * (1.0 - fasc) + perimSoft * 0.12;
      } else if (kind === 'artery') {
        // Smooth moist organic arterial wall (low-freq fBm +/-5%, subtle longitudinal grain, NO scales/rings!)
        const soft = fbmAniso(u, v, 4, 4, 37, 3);
        const longi = fbmAniso(u, v, 10, 3, 61, 2);
        const m = 0.95 + 0.08 * soft + 0.03 * (longi - 0.5);
        ar = m * 1.015;
        ag = m * 0.975;
        ab = m * 0.97;
        h = 0.60 * soft + 0.40 * longi;
        rough = 0.38 + 0.24 * (1.0 - soft);
      } else if (kind === 'vein') {
        // Smooth moist organic venous wall (+/-5%, soft mottling, NO scales/rings!)
        const soft = fbmAniso(u, v, 4, 4, 47, 3);
        const longi = fbmAniso(u, v, 9, 3, 73, 2);
        const m = 0.94 + 0.09 * soft + 0.03 * (longi - 0.5);
        ar = m * 0.985;
        ag = m * 0.99;
        ab = m * 1.015;
        h = 0.62 * soft + 0.38 * longi;
        rough = 0.38 + 0.26 * (1.0 - soft);
      } else if (kind === 'nerve') {
        // Soft longitudinal nerve fascicles (+/-5%)
        const warp = (fbmAniso(u, v, 3, 2, 19, 2) - 0.5) * 0.022;
        const fasc = fbmAniso(u + warp, v, 16, 4, 67, 3);
        const m = 0.95 + 0.09 * fasc;
        ar = m * 1.01;
        ag = m;
        ab = m * 0.96;
        h = 0.70 * fasc + 0.30 * smoothNoiseAniso(u, v, 28, 8, 83);
        rough = 0.36 + 0.26 * (1.0 - fasc);
      } else {
        // Smooth natural living skin (delicate subsurface mottling + ultra-fine micro-grain +/-3.5%, NO Voronoi pores!)
        const macro = fbmAniso(u, v, 4, 4, 59, 3);
        const warm = fbmAniso(u + 0.17, v + 0.29, 7, 7, 89, 2);
        const grain = smoothNoiseAniso(u, v, 48, 48, 97);
        const m = 0.965 + 0.055 * macro + 0.015 * (grain - 0.5);
        ar = m + (warm - 0.5) * 0.035;
        ag = m - (warm - 0.5) * 0.014;
        ab = m - (warm - 0.5) * 0.018;
        h = 0.56 * macro + 0.18 * warm + 0.26 * grain;
        rough = 0.44 + 0.22 * (1.0 - macro);
      }

      const idx = y * size + x;
      rawH[idx] = h;
      roughArr[idx] = Math.max(0.08, Math.min(0.95, rough));

      const pi = idx * 4;
      aImg.data[pi] = clamp255(ar * 255);
      aImg.data[pi + 1] = clamp255(ag * 255);
      aImg.data[pi + 2] = clamp255(ab * 255);
      aImg.data[pi + 3] = 255;
    }
  }

  // 1-pass periodic 3x3 Gaussian blur on heightfield for silky-smooth normal derivation
  const smoothH = new Float32Array(size * size);
  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) % size;
    const yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      smoothH[y * size + x] =
        (rawH[ym * size + xm] + 2 * rawH[ym * size + x] + rawH[ym * size + xp] +
          2 * rawH[y * size + xm] + 4 * rawH[y * size + x] + 2 * rawH[y * size + xp] +
          rawH[yp * size + xm] + 2 * rawH[yp * size + x] + rawH[yp * size + xp]) / 16.0;
    }
  }

  // Periodic Sobel 3x3 tangent-space normal map in RGB + roughness in A
  const slopeGain = kind === 'muscle' || kind === 'collagen' ? 3.2 : kind === 'bone' ? 2.4 : 1.8;
  for (let y = 0; y < size; y++) {
    const ym = (y - 1 + size) % size;
    const yp = (y + 1) % size;
    for (let x = 0; x < size; x++) {
      const xm = (x - 1 + size) % size;
      const xp = (x + 1) % size;
      const tl = smoothH[ym * size + xm];
      const tc = smoothH[ym * size + x];
      const tr = smoothH[ym * size + xp];
      const ml = smoothH[y * size + xm];
      const mr = smoothH[y * size + xp];
      const bl = smoothH[yp * size + xm];
      const bc = smoothH[yp * size + x];
      const br = smoothH[yp * size + xp];

      const dx = (tr + 2 * mr + br - (tl + 2 * ml + bl)) * slopeGain;
      const dy = (bl + 2 * bc + br - (tl + 2 * tc + tr)) * slopeGain;
      let nx = -dx;
      let ny = -dy;
      let nz = 1.0;
      const len = Math.sqrt(nx * nx + ny * ny + nz * nz);
      nx /= len;
      ny /= len;
      nz /= len;

      const idx = y * size + x;
      const pi = idx * 4;
      nrImg.data[pi] = clamp255((nx * 0.5 + 0.5) * 255);
      nrImg.data[pi + 1] = clamp255((ny * 0.5 + 0.5) * 255);
      nrImg.data[pi + 2] = clamp255((nz * 0.5 + 0.5) * 255);
      nrImg.data[pi + 3] = clamp255(roughArr[idx] * 255);
    }
  }

  aCtx.putImageData(aImg, 0, 0);
  nrCtx.putImageData(nrImg, 0, 0);

  const albedoMap = new THREE.CanvasTexture(aCanvas);
  albedoMap.flipY = false;
  albedoMap.wrapS = THREE.RepeatWrapping;
  albedoMap.wrapT = THREE.RepeatWrapping;
  albedoMap.anisotropy = 4;
  albedoMap.colorSpace = THREE.SRGBColorSpace;
  albedoMap.needsUpdate = true;

  const normalRoughMap = new THREE.CanvasTexture(nrCanvas);
  normalRoughMap.flipY = false;
  normalRoughMap.wrapS = THREE.RepeatWrapping;
  normalRoughMap.wrapT = THREE.RepeatWrapping;
  normalRoughMap.anisotropy = 4;
  normalRoughMap.colorSpace = THREE.NoColorSpace;
  normalRoughMap.needsUpdate = true;

  return { albedoMap, normalRoughMap };
}

export function classifyTissue(
  layer: LayerId,
  atlasId: string,
  origMat?: THREE.Material,
): TissueKind {
  const al = atlasId.toLowerCase();
  const matName = (origMat?.name || '').toLowerCase();

  if (matName.includes('cancellous')) return 'cancellous';
  // Restore all 198 muscular tendons + Achilles tendon!
  if (matName.includes('tendon') || al.startsWith('tendon.') || al.includes('tendon_of_')) {
    return 'tendon';
  }
  // Restore spinal dura mater as fibrous pearlescent membrane!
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
  uTriNormRough: { value: THREE.Texture };
  uTriScale: { value: number };
  uNormalStrength: { value: number };
  uCurvStrength: { value: number };
  uCreviceColor: { value: THREE.Color };
  uRidgeColor: { value: THREE.Color };
  uSssColor: { value: THREE.Color };
  uSssStrength: { value: number };
  uRimColor: { value: THREE.Color };
  uRimStrength: { value: number };
  uXrayMode: { value: number };
  uXrayDensity: { value: number };
  uXrayTint: { value: THREE.Color };
}

function attachOoaShader(
  mat: THREE.MeshPhysicalMaterial,
  tex: TexturePair,
  preset: TissuePreset,
  hasVertexColors: boolean,
  isBaked: boolean,
  style: VisualStyle,
): void {
  const uniforms: OoaShaderUniforms = {
    uTriAlbedo: { value: tex.albedoMap },
    uTriNormRough: { value: tex.normalRoughMap },
    uTriScale: { value: preset.triScale },
    uNormalStrength: { value: preset.normalStrength },
    uCurvStrength: { value: preset.curvStrength },
    uCreviceColor: { value: new THREE.Color(preset.creviceHex) },
    uRidgeColor: { value: new THREE.Color(preset.ridgeHex) },
    uSssColor: { value: new THREE.Color(preset.sssHex) },
    uSssStrength: { value: preset.sssStrength },
    uRimColor: { value: new THREE.Color(preset.rimHex) },
    uRimStrength: { value: preset.rimStrength },
    uXrayMode: { value: style === 'xray' ? 1.0 : 0.0 },
    uXrayDensity: { value: preset.xrayDensity },
    uXrayTint: { value: new THREE.Color(preset.xrayTintHex) },
  };
  mat.userData.ooaUniforms = uniforms;
  mat.customProgramCacheKey = () => `ooa_v34_${hasVertexColors ? 1 : 0}_${isBaked ? 1 : 0}`;

  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    // Pre-skinning rest-pose triplanar coords + skinned view-space basis axes (ZERO dFdx/dFdy!)
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vOoaTriPos;
varying vec3 vOoaTriNorm;
varying vec3 vOoaAxisX;
varying vec3 vOoaAxisY;
varying vec3 vOoaAxisZ;

vec3 ooaSafeNorm(vec3 v, vec3 fb) {
  float l = length(v);
  return l > 1e-5 ? v / l : fb;
}`,
      )
      .replace(
        '#include <skinnormal_vertex>',
        `#include <skinnormal_vertex>
vOoaTriPos = position;
vOoaTriNorm = ooaSafeNorm(normal, vec3(0.0, 1.0, 0.0));
#ifdef USE_SKINNING
  mat3 ooaSkM = mat3(skinMatrix);
  vOoaAxisX = ooaSafeNorm(normalMatrix * (ooaSkM * vec3(1.0, 0.0, 0.0)), vec3(1.0, 0.0, 0.0));
  vOoaAxisY = ooaSafeNorm(normalMatrix * (ooaSkM * vec3(0.0, 1.0, 0.0)), vec3(0.0, 1.0, 0.0));
  vOoaAxisZ = ooaSafeNorm(normalMatrix * (ooaSkM * vec3(0.0, 0.0, 1.0)), vec3(0.0, 0.0, 1.0));
#else
  vOoaAxisX = ooaSafeNorm(normalMatrix * vec3(1.0, 0.0, 0.0), vec3(1.0, 0.0, 0.0));
  vOoaAxisY = ooaSafeNorm(normalMatrix * vec3(0.0, 1.0, 0.0), vec3(0.0, 1.0, 0.0));
  vOoaAxisZ = ooaSafeNorm(normalMatrix * vec3(0.0, 0.0, 1.0), vec3(0.0, 0.0, 1.0));
#endif`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vOoaTriPos;
varying vec3 vOoaTriNorm;
varying vec3 vOoaAxisX;
varying vec3 vOoaAxisY;
varying vec3 vOoaAxisZ;
uniform sampler2D uTriAlbedo;
uniform sampler2D uTriNormRough;
uniform float uTriScale;
uniform float uNormalStrength;
uniform float uCurvStrength;
uniform vec3 uCreviceColor;
uniform vec3 uRidgeColor;
uniform vec3 uSssColor;
uniform float uSssStrength;
uniform vec3 uRimColor;
uniform float uRimStrength;
uniform float uXrayMode;
uniform float uXrayDensity;
uniform vec3 uXrayTint;`,
      )
      .replace(
        '#include <map_fragment>',
        `vec3 ooaP = vOoaTriPos * uTriScale;
vec3 ooaN0 = normalize(vOoaTriNorm);
vec3 ooaTriW = pow(abs(ooaN0), vec3(6.0));
ooaTriW /= max(dot(ooaTriW, vec3(1.0)), 1e-4);
vec2 ooaUvX = vec2(ooaP.z, ooaP.y);
vec2 ooaUvY = vec2(ooaP.x, ooaP.z);
vec2 ooaUvZ = vec2(ooaP.x, ooaP.y);
vec4 ooaNrX = vec4(0.5, 0.5, 1.0, 0.5);
vec4 ooaNrY = vec4(0.5, 0.5, 1.0, 0.5);
vec4 ooaNrZ = vec4(0.5, 0.5, 1.0, 0.5);
#ifdef USE_MAP
  #include <map_fragment>
#else
  vec3 ooaAlb = texture2D(uTriAlbedo, ooaUvX).rgb * ooaTriW.x
              + texture2D(uTriAlbedo, ooaUvY * 0.5).rgb * ooaTriW.y
              + texture2D(uTriAlbedo, ooaUvZ).rgb * ooaTriW.z;
  diffuseColor.rgb *= ooaAlb;
  ooaNrX = texture2D(uTriNormRough, ooaUvX);
  ooaNrY = texture2D(uTriNormRough, ooaUvY * 0.5);
  ooaNrZ = texture2D(uTriNormRough, ooaUvZ);
#endif`,
      )
      .replace(
        '#include <color_fragment>',
        `vec3 ooaPhys = vec3(1.0, 0.5, 0.15);
#if defined( USE_COLOR_ALPHA ) || defined( USE_COLOR )
  ooaPhys = vColor.rgb;
#endif
float ooaAo = mix(0.36, 1.0, clamp(ooaPhys.r, 0.0, 1.0));
diffuseColor.rgb = mix(uCreviceColor, diffuseColor.rgb, ooaAo);
if (uCurvStrength > 0.001) {
  float ooaCav = smoothstep(0.47, 0.20, ooaPhys.g);
  float ooaRdg = smoothstep(0.55, 0.84, ooaPhys.g);
  diffuseColor.rgb = mix(diffuseColor.rgb, uCreviceColor * 0.94, ooaCav * uCurvStrength);
  diffuseColor.rgb = mix(diffuseColor.rgb, uRidgeColor, ooaRdg * uCurvStrength * 0.65);
}`,
      )
      .replace(
        '#include <roughnessmap_fragment>',
        `#ifdef USE_ROUGHNESSMAP
  #include <roughnessmap_fragment>
#else
  float roughnessFactor = roughness;
  float ooaTr = ooaNrX.a * ooaTriW.x + ooaNrY.a * ooaTriW.y + ooaNrZ.a * ooaTriW.z;
  roughnessFactor = clamp(roughness * mix(0.84, 1.16, ooaTr), 0.05, 1.0);
#endif`,
      )
      .replace(
        '#include <normal_fragment_maps>',
        `#ifdef USE_NORMALMAP_TANGENTSPACE
  #include <normal_fragment_maps>
#else
  vec2 ooaGx = ooaNrX.rg * 2.0 - 1.0;
  vec2 ooaGy = ooaNrY.rg * 2.0 - 1.0;
  vec2 ooaGz = ooaNrZ.rg * 2.0 - 1.0;
  vec3 ooaPert = (ooaGx.x * vOoaAxisZ + ooaGx.y * vOoaAxisY) * ooaTriW.x
               + (ooaGy.x * vOoaAxisX + ooaGy.y * vOoaAxisZ) * ooaTriW.y
               + (ooaGz.x * vOoaAxisX + ooaGz.y * vOoaAxisY) * ooaTriW.z;
  vec3 ooaN = normalize(normal);
  ooaPert -= ooaN * dot(ooaPert, ooaN);
  normal = normalize(ooaN + ooaPert * uNormalStrength);
#endif`,
      )
      .replace(
        '#include <lights_fragment_end>',
        `#include <lights_fragment_end>
if (uXrayMode < 0.5) {
  float ooaNdv = saturate(dot(normalize(normal), normalize(vViewPosition)));
  float ooaRim = pow(1.0 - ooaNdv, 2.7);
  float ooaThin = clamp(ooaPhys.b, 0.0, 1.0);
  float ooaSssMask = (0.28 + 0.72 * ooaThin) * (0.25 + 0.75 * ooaRim);
  reflectedLight.directDiffuse += uSssColor * (uSssStrength * ooaSssMask * 0.50);
  reflectedLight.indirectDiffuse += uRimColor * (uRimStrength * ooaRim * 0.42);
}`,
      )
      .replace(
        '#include <opaque_fragment>',
        `#include <opaque_fragment>
if (uXrayMode > 0.5) {
  float xNdv = saturate(abs(dot(normalize(normal), normalize(vViewPosition))));
  float xEdge = pow(1.0 - xNdv, 1.55);
  float xThick = 1.0 - clamp(ooaPhys.b, 0.0, 1.0);
  float xInt = (0.14 + 0.34 * xThick + 0.88 * xEdge) * uXrayDensity;
  vec3 xCol = uXrayTint * xInt + totalEmissiveRadiance * 0.65;
  float xAlpha = clamp((0.12 + 0.62 * xEdge + 0.18 * xThick) * uXrayDensity * diffuseColor.a, 0.04, 0.88);
  gl_FragColor = vec4(xCol, xAlpha);
}`,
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

    const isXray = style === 'xray';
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
      transparent: isXray || opacity < 0.985,
      depthWrite: isXray ? false : opacity >= 0.94,
      blending: isXray ? THREE.AdditiveBlending : THREE.NormalBlending,
    });

    attachOoaShader(mat, tex, p, hasVertexColors, false, style);
    return { material: mat, kind };
  }

  public applyStyleToMaterial(
    mat: THREE.MeshPhysicalMaterial,
    kind: TissueKind,
    style: VisualStyle,
    isBaked: boolean,
  ): THREE.Color {
    const p = getPreset(kind, style);
    const isXray = style === 'xray';
    // Keep neutral white base multiplier when baked 2K albedo map supplies color
    mat.color.set(isBaked && style === 'photoreal' ? '#ffffff' : p.colorHex);
    mat.roughness = isBaked && style === 'photoreal' ? 1.0 : p.roughness;
    mat.clearcoat = p.clearcoat;
    mat.clearcoatRoughness = p.clearcoatRoughness;
    mat.sheen = p.sheen;
    mat.sheenColor.set(p.sheenColorHex);
    mat.sheenRoughness = p.sheenRoughness;
    mat.ior = p.ior;
    mat.specularIntensity = p.specularIntensity;
    mat.envMapIntensity = p.envMapIntensity;
    mat.blending = isXray ? THREE.AdditiveBlending : THREE.NormalBlending;
    if (isXray) {
      mat.transparent = true;
      mat.depthWrite = false;
    }

    const u = mat.userData.ooaUniforms as OoaShaderUniforms | undefined;
    if (u) {
      u.uTriScale.value = p.triScale;
      u.uNormalStrength.value = p.normalStrength;
      u.uCurvStrength.value = p.curvStrength;
      u.uCreviceColor.value.set(p.creviceHex);
      u.uRidgeColor.value.set(p.ridgeHex);
      u.uSssColor.value.set(p.sssHex);
      u.uSssStrength.value = p.sssStrength;
      u.uRimColor.value.set(p.rimHex);
      u.uRimStrength.value = p.rimStrength;
      u.uXrayMode.value = isXray ? 1.0 : 0.0;
      u.uXrayDensity.value = p.xrayDensity;
      u.uXrayTint.value.set(p.xrayTintHex);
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
    const useBaked = baked !== null && style === 'photoreal';
    const isXray = style === 'xray';
    if (useBaked && baked) {
      mat.map = baked.albedo;
      mat.normalMap = baked.normal;
      mat.normalScale.set(0.45, 0.45);
      mat.roughnessMap = baked.roughness;
      mat.roughness = 1.0;
      mat.color.set('#ffffff');
    } else {
      mat.map = null;
      mat.normalMap = null;
      mat.roughnessMap = null;
      mat.roughness = p.roughness;
      mat.color.set(p.colorHex);
    }
    mat.blending = isXray ? THREE.AdditiveBlending : THREE.NormalBlending;
    if (isXray) {
      mat.transparent = true;
      mat.depthWrite = false;
    }
    attachOoaShader(mat, tex, p, hasVertexColors, useBaked, style);
    mat.needsUpdate = true;
    return mat.color.clone();
  }

  public dispose(): void {
    for (const pair of Object.values(this.textures)) {
      pair.albedoMap.dispose();
      pair.normalRoughMap.dispose();
    }
  }
}
