import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import {
  TissueMaterialLibrary,
  type BakedHeroMaps,
  type TissueKind,
} from './TissueMaterials';
import type {
  AtlasCatalog,
  ClipAxis,
  LayerId,
  TextureQuality,
  ThemeMode,
  VisualStyle,
} from '../types';

export function blenderToThree(xyz: [number, number, number]): THREE.Vector3 {
  // Blender Z-up (+Z sup, -Y ant, -X lat R) -> glTF/Three.js Y-up (+Y sup, +Z ant, -X lat R)
  return new THREE.Vector3(xyz[0], xyz[2], -xyz[1]);
}

interface MeshRecord {
  mesh: THREE.Mesh;
  atlasId: string;
  layer: LayerId;
  tissueKind: TissueKind;
  hasVertexColors: boolean;
  isHeroBaked: boolean;
  baseMat: THREE.MeshPhysicalMaterial;
  baseOpacity: number;
  baseColor: THREE.Color;
  baseDepthWrite: boolean;
  userHidden: boolean;
  userGhost: number | null; // null = follow layer, else 0..1 opacity
  alertMode: 'none' | 'selected' | 'danger';
}

interface BoneRecord {
  bone: THREE.Bone;
  restQuat: THREE.Quaternion;
  parentRestWorldInv: THREE.Quaternion;
}

export interface EngineCallbacks {
  onSelect: (atlasId: string | null) => void;
  onLoadingChange: (loadingLayers: LayerId[]) => void;
  onLoadError: (msg: string) => void;
  onPoseChange?: (anglesDeg: Record<string, number>) => void;
}

export class AtlasEngine {
  private container: HTMLElement;
  private renderer: THREE.WebGLRenderer;
  private scene: THREE.Scene;
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private loader: GLTFLoader;
  private tissueLib: TissueMaterialLibrary;
  private pmremGenerator: THREE.PMREMGenerator;
  private envRT: THREE.WebGLRenderTarget;
  private keyLight: THREE.DirectionalLight | null = null;
  private themeMode: ThemeMode = 'light';
  private visualStyle: VisualStyle = 'photoreal';
  private textureQuality: TextureQuality = 'standard';
  private heroAtlasCache = new Map<string, BakedHeroMaps>();
  private heroIdsSet = new Set<string>();
  private dockInsetPx = 0;
  private catalog: AtlasCatalog | null = null;
  private callbacks: EngineCallbacks;

  private layerGroups = new Map<LayerId, THREE.Group>();
  private loadingSet = new Set<LayerId>();
  private loadPromises = new Map<LayerId, Promise<void>>();
  private layerVisible = new Map<LayerId, boolean>();
  private layerOpacity = new Map<LayerId, number>();
  private modelsBasePath = './models/upper_limb';
  private loadGeneration = 0;

  private recordsByAtlasId = new Map<string, MeshRecord[]>();
  private allRecords: MeshRecord[] = [];
  private bonesByName = new Map<string, BoneRecord[]>();
  private currentPoseDeg: Record<string, number> = {};
  private poseTween: {
    start: Record<string, number>;
    end: Record<string, number>;
    t: number;
    duration: number;
  } | null = null;
  private poseAnimating = false;
  private poseAnimTime = 0;
  private lastPoseEmit = 0;

  private selectedId: string | null = null;
  private isolatedId: string | null = null;
  private dangerIds = new Set<string>();
  private lastApproachId: string | null = null;

  private incisionGroup = new THREE.Group();
  private landmarkGroup = new THREE.Group();
  private showLandmarks = false;

  private clipPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 10);
  private clipAxis: ClipAxis = 'none';
  private clipPos = 0.5;
  private clipFlip = false;
  private globalBounds = new THREE.Box3(
    new THREE.Vector3(-0.35, -0.82, -0.22),
    new THREE.Vector3(0.28, 0.16, 0.22),
  );

  private rafId = 0;
  private resizeObserver: ResizeObserver;
  private raycaster = new THREE.Raycaster();
  private pointer = new THREE.Vector2();
  private pointerDownPos = { x: 0, y: 0 };

  private camTween: {
    startPos: THREE.Vector3;
    endPos: THREE.Vector3;
    startTarget: THREE.Vector3;
    endTarget: THREE.Vector3;
    t: number;
    duration: number;
  } | null = null;

  private turntable = false;
  private recordingActive = false;
  private lastFrameMs = 0;
  private prevCamPos = new THREE.Vector3();
  private prevCamTarget = new THREE.Vector3();
  private disposed = false;

  constructor(container: HTMLElement, callbacks: EngineCallbacks) {
    this.container = container;
    this.callbacks = callbacks;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#f3ede2');

    const w = Math.max(1, container.clientWidth);
    const h = Math.max(1, container.clientHeight);
    this.camera = new THREE.PerspectiveCamera(42, w / h, 0.01, 20);
    this.camera.position.set(-0.18, -0.25, 1.38);

    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      alpha: true,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(w, h);
    this.renderer.localClippingEnabled = true;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.04;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.needsUpdate = true;
    container.appendChild(this.renderer.domElement);

    // Photorealistic procedural studio IBL environment (0 KB download)
    this.pmremGenerator = new THREE.PMREMGenerator(this.renderer);
    this.pmremGenerator.compileEquirectangularShader();
    const roomEnv = new RoomEnvironment();
    this.envRT = this.pmremGenerator.fromScene(roomEnv, 0.04);
    roomEnv.dispose();
    this.scene.environment = this.envRT.texture;
    this.scene.environmentIntensity = 0.82;

    this.tissueLib = new TissueMaterialLibrary();

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 0.14;
    this.controls.maxDistance = 3.2;
    this.controls.target.set(-0.08, -0.29, 0);
    this.controls.addEventListener('change', this.handleControlsChange);
    this.controls.addEventListener('start', this.handleControlsChange);
    this.controls.update();

    this.setupLights('light');

    this.scene.add(this.incisionGroup);
    this.scene.add(this.landmarkGroup);
    this.landmarkGroup.visible = false;

    this.loader = new GLTFLoader();
    this.loader.setMeshoptDecoder(MeshoptDecoder);

    this.renderer.domElement.addEventListener('pointerdown', this.handlePointerDown);
    this.renderer.domElement.addEventListener('pointerup', this.handlePointerUp);

    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(container);

    this.markShadowsDirty();
  }

  private handleControlsChange = () => {
    this.requestRender();
  };

  public requestRender() {
    if (this.disposed || this.rafId !== 0) return;
    this.rafId = requestAnimationFrame(this.renderFrame);
  }

  private markShadowsDirty() {
    this.renderer.shadowMap.needsUpdate = true;
    this.requestRender();
  }

  public setRecordingActive(active: boolean) {
    this.recordingActive = active;
    if (active) this.requestRender();
  }

  private fitShadowFrustum() {
    if (!this.keyLight) return;
    const ctr = this.globalBounds.getCenter(new THREE.Vector3());
    const size = this.globalBounds.getSize(new THREE.Vector3());
    const r = Math.max(0.35, size.length() * 0.62);
    this.keyLight.target.position.copy(ctr);
    this.keyLight.target.updateMatrixWorld();
    this.keyLight.position.copy(ctr).add(new THREE.Vector3(-1.35, 1.45, 1.85).normalize().multiplyScalar(Math.max(1.8, r * 3.0)));
    const cam = this.keyLight.shadow.camera;
    cam.left = -r;
    cam.right = r;
    cam.top = r;
    cam.bottom = -r;
    cam.near = 0.2;
    cam.far = Math.max(6.0, r * 8.0);
    cam.updateProjectionMatrix();
    this.markShadowsDirty();
  }

  private setupLights(theme: ThemeMode) {
    this.themeMode = theme;
    const oldLights = this.scene.children.filter((c) => c.userData.__isAtlasLight);
    oldLights.forEach((l) => this.scene.remove(l));

    const isDark = theme === 'dark' || theme === 'pitch_black';
    this.scene.environmentIntensity = theme === 'pitch_black' ? 0.72 : isDark ? 0.68 : 0.84;

    const hemi = new THREE.HemisphereLight(
      isDark ? 0xdbeafe : 0xfffaf2,
      isDark ? 0x1e293b : 0xc0b29e,
      isDark ? 0.88 : 1.05,
    );
    hemi.userData.__isAtlasLight = true;
    this.scene.add(hemi);

    const key = new THREE.DirectionalLight(0xfff5e8, isDark ? 2.15 : 1.95);
    key.position.set(-1.35, 1.45, 1.85);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    key.shadow.bias = -0.0004;
    key.shadow.normalBias = 0.0035;
    key.userData.__isAtlasLight = true;
    key.target.userData.__isAtlasLight = true;
    this.scene.add(key);
    this.scene.add(key.target);
    this.keyLight = key;
    this.fitShadowFrustum();

    const fill = new THREE.DirectionalLight(isDark ? 0x93c5fd : 0xdbeafe, isDark ? 0.62 : 0.56);
    fill.position.set(1.8, 0.35, 0.9);
    fill.userData.__isAtlasLight = true;
    this.scene.add(fill);

    const rim = new THREE.DirectionalLight(isDark ? 0xa5f3fc : 0xfff4e0, isDark ? 1.55 : 1.10);
    rim.position.set(-0.5, 0.95, -2.0);
    rim.userData.__isAtlasLight = true;
    this.scene.add(rim);
  }

  private updateSceneBackground() {
    if (this.visualStyle === 'xray') {
      this.scene.background = new THREE.Color('#050910');
      return;
    }
    const bg =
      this.themeMode === 'pitch_black'
        ? '#000000'
        : this.themeMode === 'dark'
        ? '#0f141d'
        : '#f3ede2';
    this.scene.background = new THREE.Color(bg);
  }

  public setTheme(theme: ThemeMode) {
    this.setupLights(theme);
    this.updateSceneBackground();
    this.requestRender();
  }

  public loadRegionCatalog(catalog: AtlasCatalog, modelsBasePath: string) {
    this.loadGeneration += 1;
    this.clearIncision();
    this.landmarkGroup.clear();

    // Dispose all loaded meshes/geometries/materials cleanly
    for (const grp of this.layerGroups.values()) {
      grp.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          obj.geometry?.dispose();
          if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
          else obj.material?.dispose();
        }
      });
      this.scene.remove(grp);
    }

    this.layerGroups.clear();
    this.loadingSet.clear();
    this.loadPromises.clear();
    this.layerVisible.clear();
    this.layerOpacity.clear();
    this.recordsByAtlasId.clear();
    this.allRecords = [];
    this.bonesByName.clear();
    this.currentPoseDeg = {};
    this.poseTween = null;
    this.poseAnimating = false;
    this.poseAnimTime = 0;
    this.selectedId = null;
    this.isolatedId = null;
    this.dangerIds.clear();
    this.lastApproachId = null;
    this.modelsBasePath = modelsBasePath.replace(/\/+$/, '');
    this.globalBounds.set(
      new THREE.Vector3(-0.35, -0.95, -0.25),
      new THREE.Vector3(0.28, 0.22, 0.25),
    );
    this.callbacks.onLoadingChange([]);
    this.callbacks.onSelect(null);
    this.callbacks.onPoseChange?.({});
    this.setCatalog(catalog);
    this.markShadowsDirty();
  }

  public setCatalog(catalog: AtlasCatalog) {
    this.catalog = catalog;
    this.heroIdsSet = new Set(catalog.hero_atlas?.hero_ids || []);
    for (const lm of catalog.layer_manifest) {
      this.layerVisible.set(lm.id, lm.default_visible);
      this.layerOpacity.set(lm.id, lm.default_opacity);
    }
    this.buildLandmarkPins(catalog);
  }

  public setVisualStyle(style: VisualStyle) {
    if (this.visualStyle === style) return;
    this.visualStyle = style;
    this.updateSceneBackground();
    const cachedHero = this.catalog ? this.heroAtlasCache.get(this.catalog.region_id) ?? null : null;
    for (const r of this.allRecords) {
      const canBake = this.heroIdsSet.has(r.atlasId) && Boolean(r.mesh.geometry.attributes.uv);
      if (canBake && this.textureQuality === 'ultra_hd' && cachedHero) {
        const useBaked = style === 'photoreal';
        r.isHeroBaked = useBaked;
        r.baseColor = this.tissueLib.setBakedMapsOnMaterial(
          r.baseMat,
          r.tissueKind,
          style,
          r.hasVertexColors,
          useBaked ? cachedHero : null,
        );
      } else {
        r.baseColor = this.tissueLib.applyStyleToMaterial(
          r.baseMat,
          r.tissueKind,
          style,
          r.isHeroBaked,
        );
      }
    }
    this.applyAllVisualStates();
    this.requestRender();
  }

  private loadTextureAsync(url: string, colorSpace: THREE.ColorSpace): Promise<THREE.Texture> {
    return new Promise((resolve, reject) => {
      new THREE.TextureLoader().load(
        url,
        (tex) => {
          tex.flipY = false; // glTF UV origin is top-left!
          tex.colorSpace = colorSpace;
          tex.anisotropy = 4;
          tex.wrapS = THREE.ClampToEdgeWrapping;
          tex.wrapT = THREE.ClampToEdgeWrapping;
          tex.needsUpdate = true;
          resolve(tex);
        },
        undefined,
        reject,
      );
    });
  }

  private async ensureHeroAtlasLoaded(): Promise<BakedHeroMaps | null> {
    const info = this.catalog?.hero_atlas;
    if (!info || !this.catalog) return null;
    const key = this.catalog.region_id;
    const cached = this.heroAtlasCache.get(key);
    if (cached) return cached;
    try {
      const [albedo, normal, roughness] = await Promise.all([
        this.loadTextureAsync(info.albedo, THREE.SRGBColorSpace),
        this.loadTextureAsync(info.normal, THREE.NoColorSpace),
        this.loadTextureAsync(info.roughness, THREE.NoColorSpace),
      ]);
      const bundle: BakedHeroMaps = { albedo, normal, roughness };
      this.heroAtlasCache.set(key, bundle);
      return bundle;
    } catch (err) {
      console.error('Failed to load Ultra HD 2K hero atlas:', err);
      this.callbacks.onLoadError('Falha ao carregar texturas Ultra HD (2K).');
      return null;
    }
  }

  public async setTextureQuality(quality: TextureQuality): Promise<void> {
    this.textureQuality = quality;
    const gen = this.loadGeneration;
    let maps: BakedHeroMaps | null = null;
    if (quality === 'ultra_hd') {
      maps = await this.ensureHeroAtlasLoaded();
      if (gen !== this.loadGeneration || this.disposed) return;
      if (!maps) {
        this.textureQuality = 'standard';
        return;
      }
    }
    for (const r of this.allRecords) {
      const canBake = this.heroIdsSet.has(r.atlasId) && Boolean(r.mesh.geometry.attributes.uv);
      if (!canBake) continue;
      const targetMaps = quality === 'ultra_hd' && this.visualStyle === 'photoreal' ? maps : null;
      r.isHeroBaked = targetMaps !== null;
      r.baseColor = this.tissueLib.setBakedMapsOnMaterial(
        r.baseMat,
        r.tissueKind,
        this.visualStyle,
        r.hasVertexColors,
        targetMaps,
      );
    }
    this.applyAllVisualStates();
    this.markShadowsDirty();
  }

  private buildLandmarkPins(catalog: AtlasCatalog) {
    this.landmarkGroup.clear();
    const sphereGeo = new THREE.SphereGeometry(0.0045, 10, 10);
    for (const lm of catalog.landmarks) {
      if (lm.category === 'bone_landmark') continue; // keep pins clean: danger zones, spaces, pivots, portals
      const color =
        lm.category === 'danger_zone'
          ? 0xff3b30
          : lm.category === 'arthroscopic_portal'
          ? 0x0ea5e9
          : lm.category === 'joint_pivot'
          ? 0x10b981
          : 0xf59e0b;
      const mat = new THREE.MeshBasicMaterial({ color });
      const pin = new THREE.Mesh(sphereGeo, mat);
      const p = blenderToThree([lm.pos_mm[0] / 1000, lm.pos_mm[1] / 1000, lm.pos_mm[2] / 1000]);
      pin.position.copy(p);
      pin.userData.landmarkId = lm.atlas_id;
      this.landmarkGroup.add(pin);
    }
  }

  public setShowLandmarks(show: boolean) {
    this.showLandmarks = show;
    this.landmarkGroup.visible = show;
    this.markShadowsDirty();
  }

  public async ensureLayerLoaded(layerId: LayerId): Promise<void> {
    if (this.layerGroups.has(layerId)) return;
    if (this.loadPromises.has(layerId)) return this.loadPromises.get(layerId)!;
    if (!this.catalog) return;
    const entry = this.catalog.layer_manifest.find((l) => l.id === layerId);
    if (!entry) return;

    const gen = this.loadGeneration;
    this.loadingSet.add(layerId);
    this.callbacks.onLoadingChange(Array.from(this.loadingSet));

    const url = `${this.modelsBasePath}/${entry.file}`;
    const p = new Promise<void>((resolve) => {
      const attemptLoad = (attempt: number) => {
        this.loader.load(
          url,
          (gltf) => {
            if (gen !== this.loadGeneration || this.disposed) {
              gltf.scene.traverse((obj) => {
                if (obj instanceof THREE.Mesh) {
                  obj.geometry?.dispose();
                  if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
                  else obj.material?.dispose();
                }
              });
              resolve();
              return;
            }
            const root = gltf.scene;
            root.name = `layer_${layerId}`;
            root.updateMatrixWorld(true);
            root.traverse((obj) => {
              if (obj instanceof THREE.Bone) {
                const restQuat = obj.quaternion.clone();
                const parentWorldQ = new THREE.Quaternion();
                if (obj.parent) {
                  obj.parent.getWorldQuaternion(parentWorldQ);
                }
                const arr = this.bonesByName.get(obj.name) || [];
                arr.push({ bone: obj, restQuat, parentRestWorldInv: parentWorldQ.invert() });
                this.bonesByName.set(obj.name, arr);
                return;
              }
              if (!(obj instanceof THREE.Mesh)) return;
              if (obj instanceof THREE.SkinnedMesh) {
                obj.frustumCulled = false;
              }
              // Blender glTF export may put atlas_id on mesh or parent node name; multi-material meshes split into `_1`, `_2`
              const rawAid =
                (obj.userData?.atlas_id as string | undefined) ||
                (obj.parent?.userData?.atlas_id as string | undefined) ||
                obj.name ||
                obj.parent?.name ||
                'unknown';
              let cleanAid = rawAid.replace(/_primitive\d+$/i, '').replace(/\.\d{3}$/, '');
              if (this.catalog && !this.catalog.structures.some((s) => s.atlas_id === cleanAid)) {
                const stripped = cleanAid.replace(/_\d+$/, '');
                if (this.catalog.structures.some((s) => s.atlas_id === stripped)) {
                  cleanAid = stripped;
                }
              }

              const origMat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
              const hasVCol = Boolean(obj.geometry.attributes.color);
              const { material: phys, kind: tissueKind } = this.tissueLib.upgradeToPhotorealMaterial(
                origMat,
                layerId,
                cleanAid,
                hasVCol,
                this.visualStyle,
              );
              let isHeroBaked = false;
              let baseColor = phys.color.clone();
              const cachedHero = this.catalog ? this.heroAtlasCache.get(this.catalog.region_id) : undefined;
              if (
                this.textureQuality === 'ultra_hd' &&
                this.visualStyle === 'photoreal' &&
                cachedHero &&
                this.heroIdsSet.has(cleanAid) &&
                Boolean(obj.geometry.attributes.uv)
              ) {
                baseColor = this.tissueLib.setBakedMapsOnMaterial(
                  phys,
                  tissueKind,
                  this.visualStyle,
                  hasVCol,
                  cachedHero,
                );
                isHeroBaked = true;
              }
              phys.clippingPlanes = this.clipAxis === 'none' ? [] : [this.clipPlane];
              phys.clipShadows = false;
              phys.needsUpdate = true;

              const casts = layerId !== 'L1_contexto' && layerId !== 'L8a' && layerId !== 'L8b' && !phys.transparent;
              obj.castShadow = casts;
              obj.receiveShadow = layerId !== 'L1_contexto' && layerId !== 'L8a';

              obj.material = phys;
              obj.userData.atlasId = cleanAid;
              obj.userData.layerId = layerId;

              const rec: MeshRecord = {
                mesh: obj,
                atlasId: cleanAid,
                layer: layerId,
                tissueKind,
                hasVertexColors: hasVCol,
                isHeroBaked,
                baseMat: phys,
                baseOpacity: phys.opacity,
                baseColor,
                baseDepthWrite: phys.opacity >= 0.94,
                userHidden: false,
                userGhost: null,
                alertMode: this.dangerIds.has(cleanAid) ? 'danger' : cleanAid === this.selectedId ? 'selected' : 'none',
              };
              this.allRecords.push(rec);
              const arr = this.recordsByAtlasId.get(cleanAid) || [];
              arr.push(rec);
              this.recordsByAtlasId.set(cleanAid, arr);
            });

            this.layerGroups.set(layerId, root);
            this.scene.add(root);
            this.applyCurrentPoseToBones();
            if (layerId === 'L1') {
              this.globalBounds.setFromObject(root);
              this.fitShadowFrustum();
              this.updateClipPlane();
            }
            this.applyAllVisualStates();
            this.loadingSet.delete(layerId);
            this.callbacks.onLoadingChange(Array.from(this.loadingSet));
            resolve();
          },
          undefined,
          (err) => {
            if (gen !== this.loadGeneration || this.disposed) {
              resolve();
              return;
            }
            if (attempt < 1) {
              console.warn(`Retrying ${url} after transient error...`, err);
              window.setTimeout(() => attemptLoad(attempt + 1), 350);
              return;
            }
            console.error(`Failed to load ${url}:`, err);
            this.loadPromises.delete(layerId);
            this.loadingSet.delete(layerId);
            this.callbacks.onLoadingChange(Array.from(this.loadingSet));
            this.callbacks.onLoadError(`Erro ao carregar camada ${entry.short_pt}`);
            resolve();
          },
        );
      };
      attemptLoad(0);
    });
    this.loadPromises.set(layerId, p);
    return p;
  }

  public async setLayerState(layerId: LayerId, visible: boolean, opacity?: number) {
    this.layerVisible.set(layerId, visible);
    if (opacity !== undefined) this.layerOpacity.set(layerId, opacity);
    if (visible && !this.layerGroups.has(layerId)) {
      await this.ensureLayerLoaded(layerId);
    }
    this.applyAllVisualStates();
  }

  public async applyCombo(visibleLayers: LayerId[], opacities?: Partial<Record<LayerId, number>>) {
    if (!this.catalog) return;
    this.isolatedId = null;
    this.dangerIds.clear();
    this.lastApproachId = null;
    this.clearIncision();

    for (const r of this.allRecords) {
      r.userHidden = false;
      r.userGhost = null;
      r.alertMode = r.atlasId === this.selectedId ? 'selected' : 'none';
    }

    const visSet = new Set(visibleLayers);
    const toLoad: LayerId[] = [];
    for (const lm of this.catalog.layer_manifest) {
      const vis = visSet.has(lm.id);
      this.layerVisible.set(lm.id, vis);
      this.layerOpacity.set(lm.id, opacities?.[lm.id] ?? lm.default_opacity);
      if (vis && !this.layerGroups.has(lm.id)) {
        toLoad.push(lm.id);
      }
    }
    for (const lid of toLoad) {
      await this.ensureLayerLoaded(lid);
    }
    this.applyAllVisualStates();
  }

  public async applyApproachStep(
    approachId: string,
    stepNum: number,
  ) {
    if (!this.catalog) return;
    const ap = this.catalog.surgical_approaches.find((a) => a.id === approachId);
    if (!ap) return;
    const st = ap.steps[Math.max(0, Math.min(ap.steps.length - 1, stepNum - 1))];
    this.isolatedId = null;
    this.dangerIds = new Set(st.highlight_ids || []);

    const visSet = new Set(st.visible_layers);
    const toLoad: LayerId[] = [];
    for (const lm of this.catalog.layer_manifest) {
      const vis = visSet.has(lm.id);
      this.layerVisible.set(lm.id, vis);
      this.layerOpacity.set(lm.id, st.layer_opacities?.[lm.id] ?? (vis ? lm.default_opacity : lm.default_opacity));
      if (vis && !this.layerGroups.has(lm.id)) {
        toLoad.push(lm.id);
      }
    }
    for (const lid of toLoad) {
      await this.ensureLayerLoaded(lid);
    }

    const hideSet = new Set(st.hide_ids || []);
    const ghostSet = new Set(st.ghost_ids || []);
    for (const r of this.allRecords) {
      r.userHidden = hideSet.has(r.atlasId);
      r.userGhost = ghostSet.has(r.atlasId) ? 0.20 : null;
      r.alertMode = this.dangerIds.has(r.atlasId) ? 'danger' : r.atlasId === this.selectedId ? 'selected' : 'none';
    }

    if (st.show_incision && ap.incision_curve_m.length >= 2) {
      this.showIncision(ap.incision_curve_m);
    } else {
      this.clearIncision();
    }

    this.applyAllVisualStates();

    if (this.lastApproachId !== approachId || stepNum === 1) {
      this.lastApproachId = approachId;
      const target = blenderToThree(ap.camera_focus.target_bl_m);
      const dir = blenderToThree(ap.camera_focus.view_dir_bl).normalize();
      this.tweenCamera(target.clone().addScaledVector(dir, ap.camera_focus.distance_m), target, 0.75);
    }
  }

  public showIncision(pointsBl: [number, number, number][]) {
    this.clearIncision();
    const pts = pointsBl.map(blenderToThree);
    const curve = new THREE.CatmullRomCurve3(pts);
    const sampled = curve.getPoints(48);
    const geo = new THREE.BufferGeometry().setFromPoints(sampled);
    const mat = new THREE.LineDashedMaterial({
      color: 0xff3b30,
      dashSize: 0.008,
      gapSize: 0.005,
      linewidth: 2,
      depthTest: false,
    });
    const line = new THREE.Line(geo, mat);
    line.computeLineDistances();
    line.renderOrder = 999;
    this.incisionGroup.add(line);

    // Subtle tube halo for mobile legibility
    const tubeGeo = new THREE.TubeGeometry(curve, 36, 0.0018, 6, false);
    const tubeMat = new THREE.MeshBasicMaterial({
      color: 0xff453a,
      transparent: true,
      opacity: 0.65,
      depthTest: false,
    });
    const tube = new THREE.Mesh(tubeGeo, tubeMat);
    tube.renderOrder = 998;
    this.incisionGroup.add(tube);
    this.markShadowsDirty();
  }

  public clearIncision() {
    while (this.incisionGroup.children.length > 0) {
      const c = this.incisionGroup.children[0] as THREE.Mesh | THREE.Line;
      c.geometry?.dispose();
      (c.material as THREE.Material)?.dispose();
      this.incisionGroup.remove(c);
    }
    this.markShadowsDirty();
  }

  public setSelected(atlasId: string | null) {
    this.selectedId = atlasId;
    for (const r of this.allRecords) {
      if (this.dangerIds.has(r.atlasId)) r.alertMode = 'danger';
      else if (r.atlasId === atlasId) r.alertMode = 'selected';
      else r.alertMode = 'none';
    }
    this.applyAllVisualStates();
    this.requestRender();
  }

  public toggleIsolate(atlasId: string) {
    this.isolatedId = this.isolatedId === atlasId ? null : atlasId;
    this.applyAllVisualStates();
  }

  public setMeshGhost(atlasId: string, ghost: boolean) {
    const arr = this.recordsByAtlasId.get(atlasId) || [];
    for (const r of arr) r.userGhost = ghost ? 0.22 : null;
    this.applyAllVisualStates();
  }

  public setMeshHidden(atlasId: string, hidden: boolean) {
    const arr = this.recordsByAtlasId.get(atlasId) || [];
    for (const r of arr) r.userHidden = hidden;
    this.applyAllVisualStates();
  }

  public resetAllOverrides() {
    this.isolatedId = null;
    this.dangerIds.clear();
    this.clearIncision();
    for (const r of this.allRecords) {
      r.userHidden = false;
      r.userGhost = null;
      r.alertMode = 'none';
    }
    this.selectedId = null;
    this.callbacks.onSelect(null);
    this.applyAllVisualStates();
  }

  public async focusStructure(atlasId: string) {
    const entry = this.catalog?.structures.find((s) => s.atlas_id === atlasId);
    if (!entry) return;
    if (!this.layerGroups.has(entry.layer)) {
      await this.setLayerState(entry.layer, true);
    } else if (!this.layerVisible.get(entry.layer)) {
      await this.setLayerState(entry.layer, true);
    }
    const recs = this.recordsByAtlasId.get(atlasId) || [];
    if (recs.length === 0) return;
    const box = new THREE.Box3();
    for (const r of recs) {
      r.userHidden = false;
      box.expandByObject(r.mesh);
    }
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const radius = Math.max(0.04, size.length() * 0.5);
    const dir = this.camera.position.clone().sub(this.controls.target).normalize();
    const dist = Math.max(0.18, Math.min(1.4, radius * 3.1));
    this.setSelected(atlasId);
    this.callbacks.onSelect(atlasId);
    this.tweenCamera(center.clone().addScaledVector(dir, dist), center, 0.65);
  }

  private applyAllVisualStates() {
    for (const [lid, grp] of this.layerGroups.entries()) {
      grp.visible = this.isolatedId ? true : Boolean(this.layerVisible.get(lid));
    }

    for (const r of this.allRecords) {
      const lVis = this.layerVisible.get(r.layer) ?? false;
      const lOp = this.layerOpacity.get(r.layer) ?? 1.0;

      if (this.isolatedId) {
        const isTarget = r.atlasId === this.isolatedId;
        r.mesh.visible = isTarget || (lVis && r.layer === 'L1');
        const targetOp = isTarget ? 1.0 : 0.14;
        r.baseMat.opacity = targetOp;
        r.baseMat.transparent = targetOp < 0.99;
        r.baseMat.depthWrite = targetOp >= 0.95;
        continue;
      }

      if (!lVis || r.userHidden) {
        r.mesh.visible = false;
        continue;
      }
      r.mesh.visible = true;
      const isXray = this.visualStyle === 'xray';
      const effOp = r.userGhost !== null ? r.userGhost : lOp * r.baseOpacity;
      r.baseMat.opacity = effOp;
      r.baseMat.blending = isXray ? THREE.AdditiveBlending : THREE.NormalBlending;
      r.baseMat.transparent = isXray || effOp < 0.985;
      r.baseMat.depthWrite = isXray ? false : effOp >= 0.94 && r.baseDepthWrite;
      if (r.alertMode === 'none') {
        r.baseMat.emissive.setHex(0x000000);
        r.baseMat.emissiveIntensity = 0;
        r.baseMat.color.copy(r.baseColor);
      } else if (r.alertMode === 'selected') {
        r.baseMat.emissive.setHex(0x0ea5e9);
        r.baseMat.emissiveIntensity = 0.45;
      }
    }
    this.markShadowsDirty();
  }

  public setClip(axis: ClipAxis, normPos: number, flip: boolean) {
    this.clipAxis = axis;
    this.clipPos = normPos;
    this.clipFlip = flip;
    this.updateClipPlane();
  }

  private updateClipPlane() {
    const planes = this.clipAxis === 'none' ? [] : [this.clipPlane];
    if (this.clipAxis !== 'none') {
      const b = this.globalBounds;
      const sign = this.clipFlip ? 1 : -1;
      if (this.clipAxis === 'axial') {
        const y = THREE.MathUtils.lerp(b.min.y - 0.04, b.max.y + 0.04, this.clipPos);
        this.clipPlane.set(new THREE.Vector3(0, sign, 0), -sign * y);
      } else if (this.clipAxis === 'coronal') {
        const z = THREE.MathUtils.lerp(b.min.z - 0.08, b.max.z + 0.08, this.clipPos);
        this.clipPlane.set(new THREE.Vector3(0, 0, sign), -sign * z);
      } else {
        const x = THREE.MathUtils.lerp(b.min.x - 0.08, b.max.x + 0.08, this.clipPos);
        this.clipPlane.set(new THREE.Vector3(sign, 0, 0), -sign * x);
      }
    }
    for (const r of this.allRecords) {
      r.baseMat.clippingPlanes = planes;
      r.baseMat.needsUpdate = true;
    }
    this.markShadowsDirty();
  }

  public setViewPreset(preset: string) {
    const piv = this.catalog?.joint_pivots_mm || {};
    const gh = blenderToThree([(piv.shoulder_gh?.[0] ?? 0) / 1000, (piv.shoulder_gh?.[1] ?? 0) / 1000, (piv.shoulder_gh?.[2] ?? 0) / 1000]);
    const el = blenderToThree([(piv.elbow_trochlea?.[0] ?? -65) / 1000, (piv.elbow_trochlea?.[1] ?? -10) / 1000, (piv.elbow_trochlea?.[2] ?? -295) / 1000]);
    const wr = blenderToThree([(piv.wrist_radiocarpal?.[0] ?? -105) / 1000, (piv.wrist_radiocarpal?.[1] ?? -20) / 1000, (piv.wrist_radiocarpal?.[2] ?? -535) / 1000]);
    const hip = blenderToThree([(piv.hip_center?.[0] ?? 0) / 1000, (piv.hip_center?.[1] ?? 0) / 1000, (piv.hip_center?.[2] ?? 0) / 1000]);
    const knee = blenderToThree([(piv.knee_bicondylar?.[0] ?? 0) / 1000, (piv.knee_bicondylar?.[1] ?? 20) / 1000, (piv.knee_bicondylar?.[2] ?? -425) / 1000]);
    const ankle = blenderToThree([(piv.ankle_talar_dome?.[0] ?? 0) / 1000, (piv.ankle_talar_dome?.[1] ?? 25) / 1000, (piv.ankle_talar_dome?.[2] ?? -780) / 1000]);
    const fullCenter = this.globalBounds.getCenter(new THREE.Vector3());
    const fullSize = this.globalBounds.getSize(new THREE.Vector3());
    const fullDist = Math.max(1.30, fullSize.length() * 1.48);

    switch (preset) {
      case 'anterior':
        this.tweenCamera(fullCenter.clone().add(new THREE.Vector3(0, 0.02, fullDist)), fullCenter);
        break;
      case 'posterior':
        this.tweenCamera(fullCenter.clone().add(new THREE.Vector3(0, 0.04, -fullDist)), fullCenter);
        break;
      case 'lateral':
        this.tweenCamera(fullCenter.clone().add(new THREE.Vector3(-fullDist, 0.02, 0.08)), fullCenter);
        break;
      case 'medial':
        this.tweenCamera(fullCenter.clone().add(new THREE.Vector3(fullDist, 0.02, 0.08)), fullCenter);
        break;
      case 'shoulder':
        this.tweenCamera(gh.clone().add(new THREE.Vector3(-0.08, 0.04, 0.42)), gh);
        break;
      case 'elbow':
        this.tweenCamera(el.clone().add(new THREE.Vector3(-0.04, 0.02, 0.34)), el);
        break;
      case 'wrist':
        this.tweenCamera(wr.clone().add(new THREE.Vector3(0.0, -0.04, 0.30)), wr.clone().add(new THREE.Vector3(0, -0.04, 0)));
        break;
      case 'hip':
        this.tweenCamera(hip.clone().add(new THREE.Vector3(-0.14, 0.04, 0.48)), hip);
        break;
      case 'knee':
        this.tweenCamera(knee.clone().add(new THREE.Vector3(-0.06, 0.03, 0.38)), knee);
        break;
      case 'ankle':
        this.tweenCamera(ankle.clone().add(new THREE.Vector3(-0.26, 0.02, 0.24)), ankle.clone().add(new THREE.Vector3(0, -0.02, 0.02)));
        break;
      case 'oblique_3_4':
        this.tweenCamera(fullCenter.clone().add(new THREE.Vector3(-fullDist * 0.56, fullDist * 0.14, fullDist * 0.82)), fullCenter);
        break;
      case 'cervical': {
        const c5 = blenderToThree([(piv.cervical_c5?.[0] ?? 0) / 1000, (piv.cervical_c5?.[1] ?? 0) / 1000, (piv.cervical_c5?.[2] ?? 520) / 1000]);
        this.tweenCamera(c5.clone().add(new THREE.Vector3(-0.18, 0.04, 0.34)), c5);
        break;
      }
      case 'thoracic': {
        const t7 = blenderToThree([(piv.thoracic_t7?.[0] ?? 0) / 1000, (piv.thoracic_t7?.[1] ?? 0) / 1000, (piv.thoracic_t7?.[2] ?? 330) / 1000]);
        this.tweenCamera(t7.clone().add(new THREE.Vector3(-0.42, 0.04, -0.34)), t7);
        break;
      }
      case 'lumbar': {
        const l45 = blenderToThree([(piv.lumbar_l4_l5?.[0] ?? 0) / 1000, (piv.lumbar_l4_l5?.[1] ?? 0) / 1000, (piv.lumbar_l4_l5?.[2] ?? 35) / 1000]);
        this.tweenCamera(l45.clone().add(new THREE.Vector3(-0.28, 0.04, -0.26)), l45);
        break;
      }
      case 'sacrum': {
        const l5s1 = blenderToThree([(piv.lumbosacral_l5_s1?.[0] ?? 0) / 1000, (piv.lumbosacral_l5_s1?.[1] ?? 0) / 1000, (piv.lumbosacral_l5_s1?.[2] ?? 0) / 1000]);
        this.tweenCamera(l5s1.clone().add(new THREE.Vector3(0.14, 0.04, 0.42)), l5s1);
        break;
      }
      default:
        this.tweenCamera(fullCenter.clone().add(new THREE.Vector3(0, 0.02, fullDist)), fullCenter);
    }
  }

  public frameVisibleScene() {
    this.scene.updateMatrixWorld(true);
    const box = new THREE.Box3();
    for (const r of this.allRecords) {
      if (!r.mesh.visible) continue;
      if (r.mesh instanceof THREE.SkinnedMesh) {
        r.mesh.skeleton?.update();
        r.mesh.computeBoundingBox();
        if (r.mesh.boundingBox) {
          const b = r.mesh.boundingBox.clone().applyMatrix4(r.mesh.matrixWorld);
          box.union(b);
        }
      } else {
        box.expandByObject(r.mesh);
      }
    }
    if (box.isEmpty()) {
      box.copy(this.globalBounds);
    }
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const vFov = THREE.MathUtils.degToRad(this.camera.fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * Math.max(0.4, this.camera.aspect));
    const maxDim = Math.max(size.x, size.y, size.z, 0.25);
    const distH = (size.y * 0.65) / Math.max(0.1, Math.tan(vFov / 2));
    const distW = (size.x * 0.65) / Math.max(0.1, Math.tan(hFov / 2));
    const dist = Math.max(distH, distW, maxDim * 1.15) + size.z * 0.55;
    const dir = this.camera.position.clone().sub(this.controls.target);
    if (dir.lengthSq() < 1e-6) dir.set(0, 0.02, 1);
    dir.normalize();
    this.tweenCamera(center.clone().addScaledVector(dir, dist), center, 0.55);
  }

  private applyCurrentPoseToBones() {
    const rigSpec = this.catalog?.rig_spec;
    if (!rigSpec || this.bonesByName.size === 0) return;

    const deltaByBone = new Map<string, THREE.Quaternion>();
    for (const j of rigSpec.joints) {
      const ang = this.currentPoseDeg[j.id] ?? j.default_deg ?? 0;
      if (Math.abs(ang) < 1e-4) continue;
      const rad = THREE.MathUtils.degToRad(ang);

      const recs = this.bonesByName.get(j.bone);
      if (recs && recs.length > 0) {
        const axLocal = new THREE.Vector3(...j.axis_three)
          .applyQuaternion(recs[0].parentRestWorldInv)
          .normalize();
        const dq = new THREE.Quaternion().setFromAxisAngle(axLocal, rad);
        const prev = deltaByBone.get(j.bone) || new THREE.Quaternion();
        prev.multiply(dq);
        deltaByBone.set(j.bone, prev);
      }

      if (j.coupled) {
        for (const cp of j.coupled) {
          const crecs = this.bonesByName.get(cp.bone);
          if (!crecs || crecs.length === 0) continue;
          const caxLocal = new THREE.Vector3(...cp.axis_three)
            .applyQuaternion(crecs[0].parentRestWorldInv)
            .normalize();
          const cdq = new THREE.Quaternion().setFromAxisAngle(caxLocal, rad * cp.ratio);
          const cprev = deltaByBone.get(cp.bone) || new THREE.Quaternion();
          cprev.multiply(cdq);
          deltaByBone.set(cp.bone, cprev);
        }
      }
    }

    for (const [bname, recs] of this.bonesByName.entries()) {
      const delta = deltaByBone.get(bname);
      for (const r of recs) {
        if (delta) {
          r.bone.quaternion.copy(delta).multiply(r.restQuat);
        } else {
          r.bone.quaternion.copy(r.restQuat);
        }
      }
    }
    this.markShadowsDirty();
  }

  public setJointAngle(jointId: string, deg: number) {
    const j = this.catalog?.rig_spec?.joints.find((item) => item.id === jointId);
    const clamped = j ? Math.max(j.min_deg, Math.min(j.max_deg, deg)) : deg;
    this.poseAnimating = false;
    this.poseTween = null;
    this.currentPoseDeg = { ...this.currentPoseDeg, [jointId]: clamped };
    this.applyCurrentPoseToBones();
    this.callbacks.onPoseChange?.({ ...this.currentPoseDeg });
  }

  public setPose(anglesDeg: Record<string, number>, tween = true) {
    const rigSpec = this.catalog?.rig_spec;
    this.poseAnimating = false;
    const target: Record<string, number> = {};
    if (rigSpec) {
      for (const j of rigSpec.joints) {
        const raw = anglesDeg[j.id] ?? j.default_deg ?? 0;
        target[j.id] = Math.max(j.min_deg, Math.min(j.max_deg, raw));
      }
    } else {
      Object.assign(target, anglesDeg);
    }

    if (!tween) {
      this.poseTween = null;
      this.currentPoseDeg = target;
      this.applyCurrentPoseToBones();
      this.callbacks.onPoseChange?.({ ...this.currentPoseDeg });
      return;
    }

    const start: Record<string, number> = {};
    for (const k of Object.keys(target)) {
      start[k] = this.currentPoseDeg[k] ?? 0;
    }
    this.poseTween = { start, end: target, t: 0, duration: 0.45 };
    this.requestRender();
  }

  public resetPose(tween = true) {
    this.setPose({}, tween);
  }

  public setPoseAnimating(enabled: boolean) {
    this.poseAnimating = enabled;
    if (enabled) {
      this.poseTween = null;
      this.poseAnimTime = 0;
      this.requestRender();
    }
  }

  public getPose(): Record<string, number> {
    return { ...this.currentPoseDeg };
  }

  public setTurntable(enabled: boolean) {
    this.turntable = enabled;
    if (enabled) this.requestRender();
  }

  public tweenCamera(endPos: THREE.Vector3, endTarget: THREE.Vector3, duration = 0.65) {
    this.camTween = {
      startPos: this.camera.position.clone(),
      endPos: endPos.clone(),
      startTarget: this.controls.target.clone(),
      endTarget: endTarget.clone(),
      t: 0,
      duration,
    };
    this.requestRender();
  }

  public setDockInset(px: number) {
    this.dockInsetPx = Math.max(0, px);
    this.applyViewOffset();
    this.requestRender();
  }

  private applyViewOffset() {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    if (this.dockInsetPx > 0 && w > 768) {
      this.camera.setViewOffset(w, h, -this.dockInsetPx * 0.5, 0, w, h);
    } else {
      this.camera.clearViewOffset();
    }
    this.camera.updateProjectionMatrix();
  }

  public captureSnapshotPng(transparent = false): string {
    const prevBg = this.scene.background;
    const prevClearAlpha = this.renderer.getClearAlpha();
    if (transparent) {
      this.scene.background = null;
      this.renderer.setClearAlpha(0);
    }
    this.renderer.render(this.scene, this.camera);
    const url = this.renderer.domElement.toDataURL('image/png');
    if (transparent) {
      this.scene.background = prevBg ?? new THREE.Color(this.themeMode === 'dark' ? '#0f141d' : '#f3ede2');
      this.renderer.setClearAlpha(prevClearAlpha);
      this.renderer.render(this.scene, this.camera);
    }
    return url;
  }

  public getCanvas(): HTMLCanvasElement {
    return this.renderer.domElement;
  }

  public resize() {
    if (this.disposed) return;
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.camera.aspect = w / h;
    this.applyViewOffset();
    this.renderer.setSize(w, h);
    this.markShadowsDirty();
  }

  private handlePointerDown = (e: PointerEvent) => {
    this.pointerDownPos = { x: e.clientX, y: e.clientY };
  };

  private handlePointerUp = (e: PointerEvent) => {
    const dx = e.clientX - this.pointerDownPos.x;
    const dy = e.clientY - this.pointerDownPos.y;
    if (Math.hypot(dx, dy) > 6) return; // drag orbit, not click

    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointer, this.camera);

    const pickables: THREE.Mesh[] = [];
    for (const r of this.allRecords) {
      if (!r.mesh.visible) continue;
      // Allow click-through when skin or fascia is ghosted below 0.35
      if ((r.layer === 'L8b' || r.layer === 'L8a') && r.baseMat.opacity < 0.38) continue;
      pickables.push(r.mesh);
    }

    const hits = this.raycaster.intersectObjects(pickables, false);
    if (hits.length > 0) {
      const aid = hits[0].object.userData.atlasId as string;
      this.setSelected(aid);
      this.callbacks.onSelect(aid);
    } else {
      this.setSelected(null);
      this.callbacks.onSelect(null);
    }
  };

  private renderFrame = (nowMs: number) => {
    this.rafId = 0;
    if (this.disposed) return;

    const dt = this.lastFrameMs > 0 ? Math.min(0.05, Math.max(0, (nowMs - this.lastFrameMs) / 1000)) : 0.016;
    this.lastFrameMs = nowMs;
    const elapsed = nowMs / 1000;

    if (this.camTween) {
      this.camTween.t += dt / this.camTween.duration;
      const k = Math.min(1, this.camTween.t);
      const ease = 1 - Math.pow(1 - k, 3);
      this.camera.position.lerpVectors(this.camTween.startPos, this.camTween.endPos, ease);
      this.controls.target.lerpVectors(this.camTween.startTarget, this.camTween.endTarget, ease);
      if (k >= 1) this.camTween = null;
    } else if (this.turntable) {
      const offset = this.camera.position.clone().sub(this.controls.target);
      offset.applyAxisAngle(new THREE.Vector3(0, 1, 0), dt * 0.9);
      this.camera.position.copy(this.controls.target).add(offset);
    }

    // Smooth joint pose tweening (0.45s cubic ease-out)
    if (this.poseTween) {
      this.poseTween.t += dt / this.poseTween.duration;
      const k = Math.min(1, this.poseTween.t);
      const ease = 1 - Math.pow(1 - k, 3);
      const next: Record<string, number> = {};
      for (const jid of Object.keys(this.poseTween.end)) {
        next[jid] = THREE.MathUtils.lerp(this.poseTween.start[jid] ?? 0, this.poseTween.end[jid], ease);
      }
      this.currentPoseDeg = next;
      this.applyCurrentPoseToBones();
      if (k >= 1) {
        this.poseTween = null;
        this.callbacks.onPoseChange?.({ ...this.currentPoseDeg });
      } else if (elapsed - this.lastPoseEmit > 0.06) {
        this.lastPoseEmit = elapsed;
        this.callbacks.onPoseChange?.({ ...this.currentPoseDeg });
      }
    } else if (this.poseAnimating && this.catalog?.rig_spec) {
      const primaryId = this.catalog.rig_spec.primary_anim_joint;
      const primary = this.catalog.rig_spec.joints.find((j) => j.id === primaryId);
      if (primary) {
        this.poseAnimTime += dt;
        const maxSwing = Math.min(110, primary.max_deg);
        const phase = 0.5 - 0.5 * Math.cos(this.poseAnimTime * 1.45);
        this.currentPoseDeg = { ...this.currentPoseDeg, [primaryId]: phase * maxSwing };
        this.applyCurrentPoseToBones();
        if (elapsed - this.lastPoseEmit > 0.06) {
          this.lastPoseEmit = elapsed;
          this.callbacks.onPoseChange?.({ ...this.currentPoseDeg });
        }
      }
    }

    // Pulsing emissive highlight on danger structures during surgical approach steps
    if (this.dangerIds.size > 0) {
      const pulse = 0.35 + 0.45 * (0.5 + 0.5 * Math.sin(elapsed * 5.0));
      for (const id of this.dangerIds) {
        const recs = this.recordsByAtlasId.get(id);
        if (!recs) continue;
        for (const r of recs) {
          if (r.mesh.visible) {
            r.baseMat.emissive.setHex(0xff3b30);
            r.baseMat.emissiveIntensity = pulse;
          }
        }
      }
    }

    this.prevCamPos.copy(this.camera.position);
    this.prevCamTarget.copy(this.controls.target);
    this.controls.update();
    const dampingActive =
      this.prevCamPos.distanceToSquared(this.camera.position) > 1e-10 ||
      this.prevCamTarget.distanceToSquared(this.controls.target) > 1e-10;

    this.renderer.render(this.scene, this.camera);

    const keepRunning = Boolean(
      this.camTween ||
        this.poseTween ||
        this.poseAnimating ||
        this.turntable ||
        this.recordingActive ||
        this.dangerIds.size > 0 ||
        dampingActive,
    );
    if (keepRunning) {
      this.requestRender();
    } else {
      this.lastFrameMs = 0;
    }
  };

  public dispose() {
    this.disposed = true;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    this.rafId = 0;
    this.resizeObserver.disconnect();
    this.controls.removeEventListener('change', this.handleControlsChange);
    this.controls.removeEventListener('start', this.handleControlsChange);
    this.renderer.domElement.removeEventListener('pointerdown', this.handlePointerDown);
    this.renderer.domElement.removeEventListener('pointerup', this.handlePointerUp);
    this.tissueLib.dispose();
    for (const bundle of this.heroAtlasCache.values()) {
      bundle.albedo.dispose();
      bundle.normal.dispose();
      bundle.roughness.dispose();
    }
    this.heroAtlasCache.clear();
    this.envRT.dispose();
    this.pmremGenerator.dispose();
    this.controls.dispose();
    this.renderer.dispose();
    if (this.renderer.domElement.parentElement === this.container) {
      this.container.removeChild(this.renderer.domElement);
    }
  }
}
