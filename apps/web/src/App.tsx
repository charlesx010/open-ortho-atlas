import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Camera,
  ChevronLeft,
  ChevronRight,
  Circle,
  Download,
  Eye,
  EyeOff,
  Film,
  Focus,
  Ghost,
  Github,
  Info,
  Layers,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Play,
  RotateCcw,
  Scissors,
  Search,
  Square,
  Stethoscope,
  Sun,
  X,
} from 'lucide-react';
import { AtlasEngine } from './scene/AtlasEngine';
import type {
  AspectMode,
  AtlasCatalog,
  ClipAxis,
  LayerId,
  RegionKey,
  TextureQuality,
  ThemeMode,
  VisualStyle,
} from './types';

type TabId = 'layers' | 'approaches' | 'movement' | 'clip' | 'studio';

interface RegionConfig {
  key: RegionKey;
  regionId: string;
  shortLabel: string;
  label: string;
  catalogUrl: string;
  modelsBase: string;
  fileSlug: string;
  blenderApproach: string;
  blenderBone: string;
  views: [string, string][];
}

const REGION_CONFIGS: Record<RegionKey, RegionConfig> = {
  upper_limb: {
    key: 'upper_limb',
    regionId: '01_membro_superior',
    shortLabel: 'Superior',
    label: 'Membro Superior',
    catalogUrl: './data/upper_limb_catalog.json',
    modelsBase: './models/upper_limb',
    fileSlug: 'upper-limb',
    blenderApproach: 'henry_volar',
    blenderBone: 'bone.radius.R',
    views: [
      ['anterior', 'Anterior'],
      ['posterior', 'Posterior'],
      ['lateral', 'Lateral'],
      ['medial', 'Medial'],
      ['shoulder', 'Ombro'],
      ['elbow', 'Cotovelo'],
      ['wrist', 'Punho/Mão'],
    ],
  },
  lower_limb: {
    key: 'lower_limb',
    regionId: '02_membro_inferior',
    shortLabel: 'Inferior',
    label: 'Membro Inferior',
    catalogUrl: './data/lower_limb_catalog.json',
    modelsBase: './models/lower_limb',
    fileSlug: 'lower-limb',
    blenderApproach: 'direct_anterior_hip',
    blenderBone: 'bone.femur.R',
    views: [
      ['anterior', 'Anterior'],
      ['posterior', 'Posterior'],
      ['lateral', 'Lateral'],
      ['medial', 'Medial'],
      ['hip', 'Quadril'],
      ['knee', 'Joelho'],
      ['ankle', 'Tornozelo/Pé'],
    ],
  },
  spine: {
    key: 'spine',
    regionId: '03_coluna_vertebral',
    shortLabel: 'Coluna',
    label: 'Coluna Vertebral',
    catalogUrl: './data/spine_catalog.json',
    modelsBase: './models/spine',
    fileSlug: 'spine',
    blenderApproach: 'lumbar_microdiscectomy',
    blenderBone: 'bone.vertebra_l4.M',
    views: [
      ['anterior', 'Anterior'],
      ['posterior', 'Posterior'],
      ['lateral', 'Lateral'],
      ['oblique_3_4', '3/4 Oblíqua'],
      ['cervical', 'Cervical'],
      ['thoracic', 'Torácica'],
      ['lumbar', 'Lombar'],
    ],
  },
};

function getInitialRegion(): RegionKey {
  try {
    const param = new URLSearchParams(window.location.search).get('region');
    if (param === 'lower_limb' || param === 'upper_limb' || param === 'spine') return param;
  } catch {
    // ignore URL parsing errors
  }
  return 'upper_limb';
}

function normSearch(s: string): string {
  return s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export default function App() {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const engineRef = useRef<AtlasEngine | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const playTimerRef = useRef<number | null>(null);
  const reqTokenRef = useRef<number>(0);

  const [regionKey, setRegionKey] = useState<RegionKey>(getInitialRegion);
  const [catalog, setCatalog] = useState<AtlasCatalog | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadingLayers, setLoadingLayers] = useState<LayerId[]>([]);

  const [theme, setTheme] = useState<ThemeMode>('light');
  const [visualStyle, setVisualStyle] = useState<VisualStyle>('photoreal');
  const [textureQuality, setTextureQuality] = useState<TextureQuality>('standard');
  const textureQualityRef = useRef<TextureQuality>('standard');
  const [loadingUltraHd, setLoadingUltraHd] = useState<boolean>(false);
  useEffect(() => {
    textureQualityRef.current = textureQuality;
  }, [textureQuality]);
  const [aspect, setAspect] = useState<AspectMode>('free');
  const [dockOpen, setDockOpen] = useState<boolean>(() => window.innerWidth > 768);
  const [activeTab, setActiveTab] = useState<TabId>('layers');
  const [showInfoModal, setShowInfoModal] = useState(false);

  const [layerVis, setLayerVis] = useState<Record<string, boolean>>({});
  const [layerOp, setLayerOp] = useState<Record<string, number>>({});
  const [activeCombo, setActiveCombo] = useState<string>('bones');

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [hiddenMap, setHiddenMap] = useState<Record<string, boolean>>({});
  const [ghostMap, setGhostMap] = useState<Record<string, boolean>>({});

  const [searchQuery, setSearchQuery] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);

  const [activeApproachId, setActiveApproachId] = useState<string | null>(null);
  const [approachStep, setApproachStep] = useState<number>(1);
  const [isPlayingApproach, setIsPlayingApproach] = useState(false);

  const [clipAxis, setClipAxis] = useState<ClipAxis>('none');
  const [clipPos, setClipPos] = useState<number>(0.52);
  const [clipFlip, setClipFlip] = useState<boolean>(false);
  const [showPins, setShowPins] = useState<boolean>(false);

  const [turntable, setTurntable] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [cleanRecordUi, setCleanRecordUi] = useState(false);

  const [poseDeg, setPoseDeg] = useState<Record<string, number>>({});
  const [activePosePreset, setActivePosePreset] = useState<string>('anatomical');
  const [poseAnimating, setPoseAnimating] = useState(false);

  const activeRegionCfg = REGION_CONFIGS[regionKey];

  const loadRegion = (targetKey: RegionKey) => {
    const engine = engineRef.current;
    if (!engine) return;
    const cfg = REGION_CONFIGS[targetKey];
    const token = ++reqTokenRef.current;

    stopApproachPlayback();
    setLoadError(null);
    setSelectedId(null);
    setHiddenMap({});
    setGhostMap({});
    setActiveApproachId(null);
    setApproachStep(1);
    setActiveCombo('bones');
    setSearchQuery('');
    setSearchOpen(false);
    setClipAxis('none');
    setClipPos(0.52);
    setClipFlip(false);
    setPoseDeg({});
    setActivePosePreset('anatomical');
    setPoseAnimating(false);

    fetch(cfg.catalogUrl)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<AtlasCatalog>;
      })
      .then(async (cat) => {
        if (token !== reqTokenRef.current || !engineRef.current) return;
        setCatalog(cat);
        engineRef.current.loadRegionCatalog(cat, cfg.modelsBase);
        const vis: Record<string, boolean> = {};
        const op: Record<string, number> = {};
        for (const lm of cat.layer_manifest) {
          vis[lm.id] = lm.default_visible;
          op[lm.id] = lm.default_opacity;
        }
        setLayerVis(vis);
        setLayerOp(op);

        const initLayers = cat.layer_manifest.filter((l) => l.default_visible).map((l) => l.id);
        await engineRef.current.applyCombo(initLayers);
        if (token !== reqTokenRef.current || !engineRef.current) return;
        if (textureQualityRef.current === 'ultra_hd' && cat.hero_atlas) {
          setLoadingUltraHd(true);
          await engineRef.current.setTextureQuality('ultra_hd');
          if (token === reqTokenRef.current) setLoadingUltraHd(false);
        }
        engineRef.current.setClip('none', 0.52, false);
        engineRef.current.setShowLandmarks(showPins);
        engineRef.current.setViewPreset('anterior');
      })
      .catch((err) => {
        if (token !== reqTokenRef.current) return;
        console.error(err);
        setLoadError(`Falha ao carregar o catálogo (${cfg.label}).`);
      });
  };

  // Initialize Three.js engine once
  useEffect(() => {
    if (!mountRef.current) return;
    const engine = new AtlasEngine(mountRef.current, {
      onSelect: (id) => setSelectedId(id),
      onLoadingChange: (list) => setLoadingLayers(list),
      onLoadError: (msg) => setLoadError(msg),
      onPoseChange: (angles) => setPoseDeg(angles),
    });
    engineRef.current = engine;
    loadRegion(regionKey);

    return () => {
      reqTokenRef.current += 1;
      if (playTimerRef.current) window.clearInterval(playTimerRef.current);
      engine.dispose();
      engineRef.current = null;
    };
  }, []);

  const handleSwitchRegion = (next: RegionKey) => {
    if (next === regionKey) return;
    if (isRecording) stopRecording();
    try {
      const url = new URL(window.location.href);
      url.searchParams.set('region', next);
      window.history.replaceState({}, '', url.toString());
    } catch {
      // ignore history errors
    }
    setRegionKey(next);
    loadRegion(next);
  };

  useEffect(() => {
    const uiTheme = theme === 'light' && visualStyle !== 'xray' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', uiTheme);
    engineRef.current?.setTheme(theme);
  }, [theme, visualStyle]);

  useEffect(() => {
    engineRef.current?.setVisualStyle(visualStyle);
  }, [visualStyle]);

  const handleTextureQualityChange = async (q: TextureQuality) => {
    if (q === textureQuality && q === 'standard') return;
    setTextureQuality(q);
    if (q === 'ultra_hd') {
      setLoadingUltraHd(true);
      await engineRef.current?.setTextureQuality('ultra_hd');
      setLoadingUltraHd(false);
    } else {
      await engineRef.current?.setTextureQuality('standard');
    }
  };

  useEffect(() => {
    engineRef.current?.setClip(clipAxis, clipPos, clipFlip);
  }, [clipAxis, clipPos, clipFlip]);

  useEffect(() => {
    engineRef.current?.setShowLandmarks(showPins);
  }, [showPins]);

  useEffect(() => {
    engineRef.current?.setTurntable(turntable);
  }, [turntable]);

  useEffect(() => {
    const id = window.setTimeout(() => engineRef.current?.resize(), 60);
    return () => window.clearTimeout(id);
  }, [aspect]);

  useEffect(() => {
    const inset = dockOpen && aspect === 'free' && window.innerWidth > 768 ? 356 : 0;
    engineRef.current?.setDockInset(inset);
  }, [dockOpen, aspect]);

  const structureById = useMemo(() => {
    const map = new Map<string, AtlasCatalog['structures'][number]>();
    if (catalog) {
      for (const s of catalog.structures) map.set(s.atlas_id, s);
    }
    return map;
  }, [catalog]);

  const selectedEntry = selectedId ? structureById.get(selectedId) || null : null;

  const activeApproach = useMemo(
    () => catalog?.surgical_approaches.find((a) => a.id === activeApproachId) || null,
    [catalog, activeApproachId],
  );
  const activeStepObj = activeApproach ? activeApproach.steps[Math.max(0, Math.min(4, approachStep - 1))] : null;

  const searchResults = useMemo(() => {
    if (!catalog) return [];
    const q = normSearch(searchQuery.trim());
    if (!q) return [];
    return catalog.structures
      .filter(
        (s) =>
          normSearch(s.name_pt).includes(q) ||
          normSearch(s.name_en).includes(q) ||
          normSearch(s.name_la).includes(q) ||
          normSearch(s.atlas_id).includes(q) ||
          normSearch(s.ta2_id || '').includes(q),
      )
      .sort((a, b) => {
        const aStarts = normSearch(a.name_pt).startsWith(q) ? 0 : 1;
        const bStarts = normSearch(b.name_pt).startsWith(q) ? 0 : 1;
        if (aStarts !== bStarts) return aStarts - bStarts;
        return a.name_pt.localeCompare(b.name_pt, 'pt-BR');
      })
      .slice(0, 18);
  }, [catalog, searchQuery]);

  const syncLayerStateFromStep = (visibleLayers: LayerId[], opacities?: Partial<Record<LayerId, number>>) => {
    if (!catalog) return;
    const visSet = new Set(visibleLayers);
    const nv: Record<string, boolean> = {};
    const no: Record<string, number> = {};
    for (const lm of catalog.layer_manifest) {
      nv[lm.id] = visSet.has(lm.id);
      no[lm.id] = opacities?.[lm.id] ?? lm.default_opacity;
    }
    setLayerVis(nv);
    setLayerOp(no);
  };

  const handleComboClick = async (comboId: string) => {
    if (!catalog) return;
    const combo = catalog.quick_combos.find((c) => c.id === comboId);
    if (!combo) return;
    stopApproachPlayback();
    setActiveApproachId(null);
    setActiveCombo(comboId);
    setHiddenMap({});
    setGhostMap({});
    syncLayerStateFromStep(combo.layers, combo.opacities);
    await engineRef.current?.applyCombo(combo.layers, combo.opacities);
  };

  const handleToggleLayer = async (layerId: LayerId) => {
    const next = !layerVis[layerId];
    setActiveCombo('');
    setLayerVis((p) => ({ ...p, [layerId]: next }));
    await engineRef.current?.setLayerState(layerId, next, layerOp[layerId]);
  };

  const handleOpacityChange = async (layerId: LayerId, value: number) => {
    setLayerOp((p) => ({ ...p, [layerId]: value }));
    if (!layerVis[layerId] && value > 0) {
      setLayerVis((p) => ({ ...p, [layerId]: true }));
      await engineRef.current?.setLayerState(layerId, true, value);
    } else {
      await engineRef.current?.setLayerState(layerId, layerVis[layerId], value);
    }
  };

  const handleSelectApproach = async (approachId: string, step = 1) => {
    if (!catalog) return;
    const ap = catalog.surgical_approaches.find((a) => a.id === approachId);
    if (!ap) return;
    setActiveApproachId(approachId);
    setApproachStep(step);
    setActiveCombo('');
    const st = ap.steps[Math.max(0, Math.min(ap.steps.length - 1, step - 1))];
    syncLayerStateFromStep(st.visible_layers, st.layer_opacities);
    await engineRef.current?.applyApproachStep(approachId, step);
  };

  const handleJointChange = (jointId: string, deg: number) => {
    setPoseAnimating(false);
    setActivePosePreset('');
    setPoseDeg((p) => ({ ...p, [jointId]: deg }));
    engineRef.current?.setJointAngle(jointId, deg);
  };

  const handleApplyPosePreset = (presetId: string) => {
    const preset = catalog?.rig_spec?.pose_presets.find((p) => p.id === presetId);
    if (!preset) return;
    setPoseAnimating(false);
    setActivePosePreset(presetId);
    engineRef.current?.setPose(preset.angles_deg, true);
  };

  const handleResetPose = (tween = true) => {
    setPoseAnimating(false);
    setActivePosePreset('anatomical');
    setPoseDeg({});
    engineRef.current?.resetPose(tween);
  };

  const handleTogglePoseAnim = () => {
    const next = !poseAnimating;
    setPoseAnimating(next);
    if (next) setActivePosePreset('');
    engineRef.current?.setPoseAnimating(next);
  };

  const stopApproachPlayback = () => {
    if (playTimerRef.current) {
      window.clearInterval(playTimerRef.current);
      playTimerRef.current = null;
    }
    setIsPlayingApproach(false);
  };

  const togglePlayApproach = async () => {
    if (isPlayingApproach) {
      stopApproachPlayback();
      return;
    }
    if (!activeApproach) return;
    setIsPlayingApproach(true);
    let current = 1;
    await handleSelectApproach(activeApproach.id, current);
    playTimerRef.current = window.setInterval(async () => {
      current += 1;
      if (current > activeApproach.steps.length) {
        stopApproachPlayback();
        if (isRecording) stopRecording();
        return;
      }
      await handleSelectApproach(activeApproach.id, current);
    }, 2600);
  };

  const handleSnapshot = (transparent = false) => {
    const dataUrl = engineRef.current?.captureSnapshotPng(transparent);
    if (!dataUrl) return;
    const a = document.createElement('a');
    a.href = dataUrl;
    const suffix = transparent ? '-rgba' : '';
    a.download = `open-ortho-atlas-${activeApproachId || activeRegionCfg.fileSlug}${suffix}.png`;
    a.click();
  };

  const startRecording = (autoPlayApproach: boolean) => {
    const canvas = engineRef.current?.getCanvas();
    if (!canvas || typeof MediaRecorder === 'undefined') {
      setLoadError('Gravação WebM não suportada neste navegador.');
      return;
    }
    const stream = canvas.captureStream(30);
    const mimeCandidates = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
    const mimeType = mimeCandidates.find((m) => MediaRecorder.isTypeSupported(m)) || '';
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    chunksRef.current = [];
    rec.ondataavailable = (ev) => {
      if (ev.data.size > 0) chunksRef.current.push(ev.data);
    };
    rec.onstop = () => {
      const blob = new Blob(chunksRef.current, { type: mimeType || 'video/webm' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `open-ortho-atlas-${activeApproachId || 'turntable'}.webm`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      setIsRecording(false);
      setCleanRecordUi(false);
      engineRef.current?.setRecordingActive(false);
    };
    recorderRef.current = rec;
    setIsRecording(true);
    setCleanRecordUi(true);
    engineRef.current?.setRecordingActive(true);
    rec.start();

    if (autoPlayApproach && activeApproach) {
      let current = 1;
      void handleSelectApproach(activeApproach.id, current);
      playTimerRef.current = window.setInterval(async () => {
        current += 1;
        if (current > activeApproach.steps.length) {
          stopApproachPlayback();
          stopRecording();
          return;
        }
        await handleSelectApproach(activeApproach.id, current);
      }, 2400);
    }
  };

  const stopRecording = () => {
    stopApproachPlayback();
    engineRef.current?.setRecordingActive(false);
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop();
    } else {
      setIsRecording(false);
      setCleanRecordUi(false);
    }
  };

  const handleSearchPick = async (atlasId: string) => {
    setSearchOpen(false);
    setSearchQuery('');
    const entry = structureById.get(atlasId);
    if (entry) {
      setLayerVis((p) => ({ ...p, [entry.layer]: true }));
    }
    await engineRef.current?.focusStructure(atlasId);
  };

  const stageClass =
    aspect === '9:16'
      ? 'viewport-stage aspect-9-16'
      : aspect === '16:9'
      ? 'viewport-stage aspect-16-9'
      : 'viewport-stage';

  return (
    <div className={`app-shell ${cleanRecordUi ? 'recording-clean' : ''}`}>
      {/* 3D Viewport */}
      <div className="viewport-wrap">
        <div className={stageClass} ref={mountRef}>
          {aspect !== 'free' && <div className="aspect-badge">{aspect === '9:16' ? '9:16 REELS / TIKTOK' : '16:9 YOUTUBE'}</div>}
        </div>
      </div>

      {/* Surgical step overlay caption (stays visible even during recording!) */}
      {activeApproach && activeStepObj && (
        <div className="step-overlay-caption">
          <h4>
            {activeApproach.title_pt} — Passo {activeStepObj.step}/5 ({activeStepObj.layer_badge})
          </h4>
          <p>{activeStepObj.title_pt}: {activeStepObj.description_pt}</p>
        </div>
      )}

      {/* Top Bar */}
      <header className="top-bar">
        <div className="brand-card">
          <span className="brand-dot" />
          <div>
            <div className="brand-title">Open Ortho Atlas</div>
            <div className="brand-sub">{activeRegionCfg.label} · 10 Camadas Editáveis</div>
          </div>
        </div>

        <div className="region-switcher" role="group" aria-label="Selecionar região anatômica">
          {(['upper_limb', 'lower_limb', 'spine'] as RegionKey[]).map((rk) => (
            <button
              key={rk}
              className={`region-btn ${regionKey === rk ? 'active' : ''}`}
              onClick={() => handleSwitchRegion(rk)}
            >
              {REGION_CONFIGS[rk].shortLabel}
            </button>
          ))}
        </div>

        <div className="search-wrap">
          <div className="search-input-box">
            <Search size={14} opacity={0.65} />
            <input
              type="text"
              placeholder="Buscar osso, músculo, nervo, vaso..."
              value={searchQuery}
              onFocus={() => setSearchOpen(true)}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setSearchOpen(true);
              }}
            />
            {searchQuery && (
              <button
                aria-label="Limpar busca"
                onClick={() => setSearchQuery('')}
                style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}
              >
                <X size={13} />
              </button>
            )}
          </div>
          {searchOpen && searchResults.length > 0 && (
            <div className="search-results">
              {searchResults.map((s) => (
                <button key={s.atlas_id} className="search-item" onClick={() => handleSearchPick(s.atlas_id)}>
                  <span className="search-item-title">{s.name_pt}</span>
                  <span className="search-item-meta">
                    {s.name_la || s.name_en} · Camada {s.layer}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="top-actions">
          {isRecording && (
            <button className="icon-btn active" onClick={stopRecording} title="Parar gravação">
              <Square size={13} fill="currentColor" /> Parar
            </button>
          )}
          <div className="region-switcher" role="group" aria-label="Estilo visual">
            {([
              ['photoreal', 'Realista'],
              ['didactic', 'Didático'],
              ['xray', 'Raio-X'],
            ] as [VisualStyle, string][]).map(([st, lbl]) => (
              <button
                key={st}
                className={`region-btn ${visualStyle === st ? 'active' : ''}`}
                onClick={() => setVisualStyle(st)}
                title={`Acabamento ${lbl}`}
              >
                {lbl}
              </button>
            ))}
          </div>
          <button
            className="icon-btn"
            onClick={() => setDockOpen((v) => !v)}
            title={dockOpen ? 'Recolher painel' : 'Abrir painel'}
          >
            {dockOpen ? <PanelLeftClose size={16} /> : <PanelLeftOpen size={16} />}
          </button>
          <button
            className="icon-btn"
            onClick={() =>
              setTheme((t) => (t === 'light' ? 'dark' : t === 'dark' ? 'pitch_black' : 'light'))
            }
            title={
              theme === 'light'
                ? 'Tema: Claro (clique p/ Escuro)'
                : theme === 'dark'
                ? 'Tema: Escuro (clique p/ Preto #000)'
                : 'Tema: Preto #000 Cinema V5 (clique p/ Claro)'
            }
          >
            {theme === 'light' ? <Moon size={16} /> : <Sun size={16} />}
          </button>
          <button className="icon-btn" onClick={() => setShowInfoModal(true)} title="Sobre e licenças">
            <Info size={16} />
          </button>
        </div>
      </header>

      {/* Left Control Dock / Mobile Drawer */}
      <aside className={`dock ${dockOpen ? '' : 'collapsed'}`}>
        <div className="dock-tabs">
          <button className={`dock-tab ${activeTab === 'layers' ? 'active' : ''}`} onClick={() => setActiveTab('layers')}>
            <Layers size={15} />
            Camadas
          </button>
          <button
            className={`dock-tab ${activeTab === 'approaches' ? 'active' : ''}`}
            onClick={() => setActiveTab('approaches')}
          >
            <Stethoscope size={15} />
            Acessos
          </button>
          <button
            className={`dock-tab ${activeTab === 'movement' ? 'active' : ''}`}
            onClick={() => setActiveTab('movement')}
          >
            <Activity size={15} />
            Movimento
          </button>
          <button className={`dock-tab ${activeTab === 'clip' ? 'active' : ''}`} onClick={() => setActiveTab('clip')}>
            <Scissors size={15} />
            Corte
          </button>
          <button className={`dock-tab ${activeTab === 'studio' ? 'active' : ''}`} onClick={() => setActiveTab('studio')}>
            <Film size={15} />
            Estúdio
          </button>
        </div>

        <div className="dock-body">
          {/* TAB 1: LAYERS */}
          {activeTab === 'layers' && catalog && (
            <>
              <div>
                <div className="section-label">Combinações Rápidas</div>
                <div className="combo-grid">
                  {catalog.quick_combos.map((c) => (
                    <button
                      key={c.id}
                      className={`pill-btn ${activeCombo === c.id ? 'active' : ''}`}
                      onClick={() => handleComboClick(c.id)}
                    >
                      {c.label_pt}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="section-label">
                  Camadas Independentes ({catalog.layer_manifest.length}) · {catalog.total_meshopt_mb.toFixed(1)} MB
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {catalog.layer_manifest.map((lm) => {
                    const checked = Boolean(layerVis[lm.id]);
                    const op = layerOp[lm.id] ?? lm.default_opacity;
                    return (
                      <div key={lm.id} className="layer-row">
                        <div className="layer-row-top">
                          <button className="layer-check" onClick={() => handleToggleLayer(lm.id)}>
                            <input type="checkbox" checked={checked} readOnly />
                            <span className="layer-swatch" style={{ background: lm.color_hex }} />
                            <span>{lm.label_pt}</span>
                          </button>
                          <span className="layer-meta">
                            {lm.mesh_count} · {Math.round(lm.meshopt_kb)} KB
                          </span>
                        </div>
                        {checked && (
                          <div className="range-row">
                            <span>Opac.</span>
                            <input
                              type="range"
                              min={0.05}
                              max={1}
                              step={0.05}
                              value={op}
                              onChange={(e) => handleOpacityChange(lm.id, parseFloat(e.target.value))}
                            />
                            <span>{Math.round(op * 100)}%</span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>

              <button
                className="action-btn"
                onClick={() => {
                  setHiddenMap({});
                  setGhostMap({});
                  handleResetPose(false);
                  engineRef.current?.resetAllOverrides();
                  handleComboClick('bones');
                }}
              >
                <RotateCcw size={13} /> Resetar cena
              </button>
            </>
          )}

          {/* TAB 2: SURGICAL APPROACHES */}
          {activeTab === 'approaches' && catalog && (
            <>
              <div>
                <div className="section-label">{catalog.surgical_approaches.length} Acessos Cirúrgicos (Pele → Osso)</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
                  {catalog.surgical_approaches.map((ap) => (
                    <button
                      key={ap.id}
                      className={`approach-card ${activeApproachId === ap.id ? 'active' : ''}`}
                      onClick={() => handleSelectApproach(ap.id, 1)}
                    >
                      <span className="approach-title">{ap.title_pt}</span>
                      <span className="approach-sub">
                        {ap.region_pt} · {ap.indications_pt}
                      </span>
                    </button>
                  ))}
                </div>
              </div>

              {activeApproach && activeStepObj && (
                <div className="step-box">
                  <div className="step-dots">
                    {activeApproach.steps.map((s) => (
                      <button
                        key={s.step}
                        className={`step-dot ${approachStep === s.step ? 'active' : ''}`}
                        onClick={() => {
                          stopApproachPlayback();
                          void handleSelectApproach(activeApproach.id, s.step);
                        }}
                      >
                        P{s.step}
                      </button>
                    ))}
                  </div>
                  <div style={{ fontSize: 12.5, fontWeight: 700 }}>
                    {activeStepObj.title_pt} <span style={{ color: 'var(--text-muted)' }}>({activeStepObj.layer_badge})</span>
                  </div>
                  <div style={{ fontSize: 11.5, lineHeight: 1.45, color: 'var(--text-muted)' }}>
                    {activeStepObj.description_pt}
                  </div>
                  <div style={{ fontSize: 11 }}>
                    <strong>Plano internervoso:</strong> {activeApproach.internervous_plane_pt}
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                    {activeApproach.danger_structures.map((did) => (
                      <span key={did} className="danger-tag">
                        <AlertTriangle size={11} />
                        {structureById.get(did)?.name_pt || did}
                      </span>
                    ))}
                  </div>
                  {activeApproach.recommended_pose_id && (
                    <button
                      className="action-btn"
                      style={{ borderColor: 'var(--accent)', color: 'var(--accent)' }}
                      onClick={() => handleApplyPosePreset(activeApproach.recommended_pose_id!)}
                    >
                      <Activity size={13} /> Aplicar pose cirúrgica recomendada
                    </button>
                  )}
                  <div className="btn-row">
                    <button
                      className="action-btn"
                      disabled={approachStep <= 1}
                      onClick={() => handleSelectApproach(activeApproach.id, Math.max(1, approachStep - 1))}
                    >
                      <ChevronLeft size={14} /> Ant.
                    </button>
                    <button className="action-btn primary" onClick={togglePlayApproach}>
                      {isPlayingApproach ? <Square size={12} fill="currentColor" /> : <Play size={12} fill="currentColor" />}
                      {isPlayingApproach ? 'Pausar' : 'Animar 1→5'}
                    </button>
                    <button
                      className="action-btn"
                      disabled={approachStep >= 5}
                      onClick={() => handleSelectApproach(activeApproach.id, Math.min(5, approachStep + 1))}
                    >
                      Próx. <ChevronRight size={14} />
                    </button>
                  </div>
                </div>
              )}
            </>
          )}

          {/* TAB 3: BIOMECHANICAL MOVEMENT & POSE */}
          {activeTab === 'movement' && catalog && (
            catalog.rig_spec ? (
              <>
                <div>
                  <div className="section-label">Poses Cirúrgicas ({catalog.rig_spec.pose_presets.length})</div>
                  <div className="combo-grid">
                    {catalog.rig_spec.pose_presets.map((p) => (
                      <button
                        key={p.id}
                        className={`pill-btn ${activePosePreset === p.id ? 'active' : ''}`}
                        onClick={() => handleApplyPosePreset(p.id)}
                      >
                        {p.label_pt}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="section-label">Articulações em Tempo Real (60 FPS)</div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {catalog.rig_spec.joints.map((j) => {
                      const val = poseDeg[j.id] ?? j.default_deg ?? 0;
                      return (
                        <div key={j.id} className="pose-slider-card">
                          <div className="pose-slider-top">
                            <span>{j.label_pt}</span>
                            <span className="pose-deg-badge">{Math.round(val)}°</span>
                          </div>
                          <input
                            type="range"
                            min={j.min_deg}
                            max={j.max_deg}
                            step={1}
                            value={val}
                            onChange={(e) => handleJointChange(j.id, parseFloat(e.target.value))}
                          />
                        </div>
                      );
                    })}
                  </div>
                </div>

                <div className="btn-row">
                  <button className={`action-btn ${poseAnimating ? 'danger' : 'primary'}`} onClick={handleTogglePoseAnim}>
                    {poseAnimating ? <Square size={12} fill="currentColor" /> : <Play size={12} fill="currentColor" />}
                    {poseAnimating ? 'Pausar' : 'Animar articulação'}
                  </button>
                  <button className="action-btn" onClick={() => handleResetPose(true)}>
                    <RotateCcw size={13} /> Posição anatômica (0°)
                  </button>
                </div>
                <button className="action-btn" onClick={() => engineRef.current?.frameVisibleScene()}>
                  <Focus size={13} /> Enquadrar pose
                </button>
              </>
            ) : (
              <div className="layer-row" style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Este módulo não possui esqueleto articulável carregado no catálogo.
              </div>
            )
          )}

          {/* TAB 4: CLIPPING & CAMERA */}
          {activeTab === 'clip' && (
            <>
              <div>
                <div className="section-label">Plano de Corte em Tempo Real</div>
                <div className="combo-grid" style={{ marginBottom: 8 }}>
                  {(['none', 'axial', 'coronal', 'sagittal'] as ClipAxis[]).map((ax) => (
                    <button
                      key={ax}
                      className={`pill-btn ${clipAxis === ax ? 'active' : ''}`}
                      onClick={() => setClipAxis(ax)}
                    >
                      {ax === 'none' ? 'Desligado' : ax === 'axial' ? 'Axial' : ax === 'coronal' ? 'Coronal' : 'Sagital'}
                    </button>
                  ))}
                </div>
                {clipAxis !== 'none' && (
                  <>
                    <div className="range-row">
                      <span>Posição</span>
                      <input
                        type="range"
                        min={0.02}
                        max={0.98}
                        step={0.01}
                        value={clipPos}
                        onChange={(e) => setClipPos(parseFloat(e.target.value))}
                      />
                      <span>{Math.round(clipPos * 100)}%</span>
                    </div>
                    <button className="action-btn" style={{ marginTop: 8 }} onClick={() => setClipFlip((f) => !f)}>
                      Inverter lado do corte
                    </button>
                  </>
                )}
              </div>

              <div>
                <div className="section-label">Vistas Anatômicas</div>
                <div className="combo-grid">
                  {activeRegionCfg.views.map(([k, lbl]) => (
                    <button key={k} className="pill-btn" onClick={() => engineRef.current?.setViewPreset(k)}>
                      {lbl}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="section-label">Pinos Cirúrgicos (L0)</div>
                <button className={`action-btn ${showPins ? 'primary' : ''}`} onClick={() => setShowPins((p) => !p)}>
                  {showPins ? 'Ocultar zonas de perigo & pivôs' : 'Mostrar zonas de perigo & pivôs'}
                </button>
              </div>
            </>
          )}

          {/* TAB 4: VIDEO STUDIO */}
          {activeTab === 'studio' && (
            <>
              <div>
                <div className="section-label">Acabamento &amp; Texturas</div>
                <div className="combo-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)', marginBottom: 7 }}>
                  <button
                    className={`pill-btn ${visualStyle === 'photoreal' ? 'active' : ''}`}
                    onClick={() => setVisualStyle('photoreal')}
                  >
                    Realista
                  </button>
                  <button
                    className={`pill-btn ${visualStyle === 'didactic' ? 'active' : ''}`}
                    onClick={() => setVisualStyle('didactic')}
                  >
                    Didático
                  </button>
                  <button
                    className={`pill-btn ${visualStyle === 'xray' ? 'active' : ''}`}
                    onClick={() => setVisualStyle('xray')}
                  >
                    Raio-X (RX)
                  </button>
                </div>
                <div className="combo-grid">
                  <button
                    className={`pill-btn ${textureQuality === 'standard' ? 'active' : ''}`}
                    onClick={() => void handleTextureQualityChange('standard')}
                  >
                    Padrão (Leve)
                  </button>
                  <button
                    className={`pill-btn ${textureQuality === 'ultra_hd' ? 'active' : ''}`}
                    disabled={!catalog?.hero_atlas || loadingUltraHd}
                    onClick={() => void handleTextureQualityChange('ultra_hd')}
                  >
                    {loadingUltraHd
                      ? 'Baixando 2K...'
                      : catalog?.hero_atlas
                      ? `Ultra HD 2K (${catalog.hero_atlas.size_mb.toFixed(1)} MB)`
                      : 'Ultra HD (2K)'}
                  </button>
                </div>
              </div>

              <div>
                <div className="section-label">Fundo de Estúdio (Vídeo)</div>
                <div className="combo-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
                  <button
                    className={`pill-btn ${theme === 'light' ? 'active' : ''}`}
                    onClick={() => setTheme('light')}
                  >
                    Claro
                  </button>
                  <button
                    className={`pill-btn ${theme === 'dark' ? 'active' : ''}`}
                    onClick={() => setTheme('dark')}
                  >
                    Escuro
                  </button>
                  <button
                    className={`pill-btn ${theme === 'pitch_black' ? 'active' : ''}`}
                    onClick={() => setTheme('pitch_black')}
                  >
                    Preto #000
                  </button>
                </div>
              </div>

              <div>
                <div className="section-label">Formato de Enquadramento</div>
                <div className="combo-grid">
                  {(['free', '9:16', '16:9'] as AspectMode[]).map((m) => (
                    <button key={m} className={`pill-btn ${aspect === m ? 'active' : ''}`} onClick={() => setAspect(m)}>
                      {m === 'free' ? 'Livre' : m === '9:16' ? '9:16 Reels' : '16:9 YouTube'}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="section-label">Captura Direta para Vídeo</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
                  <button className="action-btn" onClick={() => setTurntable((t) => !t)}>
                    <RotateCcw size={14} /> {turntable ? 'Parar rotação 360°' : 'Ativar rotação 360°'}
                  </button>
                  <button className="action-btn" onClick={() => handleSnapshot(false)}>
                    <Camera size={14} /> Baixar imagem PNG
                  </button>
                  <button className="action-btn" onClick={() => handleSnapshot(true)}>
                    <Download size={14} /> Baixar PNG transparente (Vídeo)
                  </button>
                  {!isRecording ? (
                    <>
                      <button
                        className="action-btn primary"
                        disabled={!activeApproach}
                        onClick={() => startRecording(true)}
                      >
                        <Circle size={12} fill="currentColor" /> Gravar acesso 1→5 (.webm)
                      </button>
                      <button className="action-btn" onClick={() => startRecording(false)}>
                        <Download size={14} /> Gravar câmera livre (.webm)
                      </button>
                    </>
                  ) : (
                    <button className="action-btn danger" onClick={stopRecording}>
                      <Square size={12} fill="currentColor" /> Parar e baixar WebM
                    </button>
                  )}
                </div>
                {!activeApproach && (
                  <p style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 6 }}>
                    Dica: selecione um acesso cirúrgico na aba &quot;Acessos&quot; para gravar automaticamente a dissecação em 5 passos.
                  </p>
                )}
              </div>

              <div className="layer-row">
                <div style={{ fontSize: 12, fontWeight: 700 }}>Edição Avançada no Blender 4.2</div>
                <p style={{ fontSize: 11.2, color: 'var(--text-muted)', lineHeight: 1.4 }}>
                  Este mesmo atlas possui mestre <code>.blend</code> editável com <code>atlas_loader.py</code> para cortar
                  fraturas (<code>fracture_bone</code>), abrir janela booleana na pele (<code>cut_skin_window</code>) e
                  importar placas/implantes.
                </p>
              </div>
            </>
          )}
        </div>
      </aside>

      {/* Right Structure Inspector */}
      {selectedEntry && (
        <aside className="inspector">
          <div className="inspector-header">
            <div>
              <div className="inspector-title">{selectedEntry.name_pt}</div>
              <div className="inspector-latin">
                {selectedEntry.name_la || selectedEntry.name_en}
                {selectedEntry.ta2_id ? ` · ${selectedEntry.ta2_id}` : ''} · {selectedEntry.layer}
              </div>
            </div>
            <button
              aria-label="Fechar inspetor"
              onClick={() => {
                setSelectedId(null);
                engineRef.current?.setSelected(null);
              }}
              style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}
            >
              <X size={16} />
            </button>
          </div>

          <div className="btn-row">
            <button className="action-btn" onClick={() => engineRef.current?.toggleIsolate(selectedEntry.atlas_id)}>
              <Focus size={13} /> Isolar
            </button>
            <button
              className="action-btn"
              onClick={() => {
                const next = !ghostMap[selectedEntry.atlas_id];
                setGhostMap((m) => ({ ...m, [selectedEntry.atlas_id]: next }));
                engineRef.current?.setMeshGhost(selectedEntry.atlas_id, next);
              }}
            >
              <Ghost size={13} /> {ghostMap[selectedEntry.atlas_id] ? 'Sólido' : 'Fantasma'}
            </button>
            <button
              className="action-btn"
              onClick={() => {
                const next = !hiddenMap[selectedEntry.atlas_id];
                setHiddenMap((m) => ({ ...m, [selectedEntry.atlas_id]: next }));
                engineRef.current?.setMeshHidden(selectedEntry.atlas_id, next);
              }}
            >
              {hiddenMap[selectedEntry.atlas_id] ? <Eye size={13} /> : <EyeOff size={13} />}
              {hiddenMap[selectedEntry.atlas_id] ? 'Mostrar' : 'Ocultar'}
            </button>
          </div>

          {(selectedEntry.origin ||
            selectedEntry.insertion ||
            selectedEntry.innervation ||
            selectedEntry.vascularization ||
            selectedEntry.action) && (
            <div className="inspector-block inspector-kv">
              {selectedEntry.origin && (
                <div>
                  <strong>Origem:</strong> {selectedEntry.origin}
                </div>
              )}
              {selectedEntry.insertion && (
                <div>
                  <strong>Inserção:</strong> {selectedEntry.insertion}
                </div>
              )}
              {selectedEntry.innervation && (
                <div>
                  <strong>Inervação:</strong> {selectedEntry.innervation}
                </div>
              )}
              {selectedEntry.vascularization && (
                <div>
                  <strong>Vascularização:</strong> {selectedEntry.vascularization}
                </div>
              )}
              {selectedEntry.action && (
                <div>
                  <strong>Ação:</strong> {selectedEntry.action}
                </div>
              )}
            </div>
          )}

          {selectedEntry.clinical_notes && (
            <div className="inspector-block">{selectedEntry.clinical_notes}</div>
          )}

          {selectedEntry.danger_alert && (
            <div className="danger-tag" style={{ padding: 8, lineHeight: 1.35 }}>
              <AlertTriangle size={14} style={{ flexShrink: 0 }} />
              <span>{selectedEntry.danger_alert}</span>
            </div>
          )}

          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>
            ID editável Blender: <code>{selectedEntry.atlas_id}</code>
          </div>
        </aside>
      )}

      {/* Loading / Error pill */}
      {(loadingLayers.length > 0 || loadError) && (
        <div className="loading-pill">
          {loadError ? (
            <>
              <AlertTriangle size={14} color="#d92d20" />
              <span>{loadError}</span>
              <button
                onClick={() => setLoadError(null)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'inherit' }}
              >
                <X size={13} />
              </button>
            </>
          ) : (
            <>
              <span className="spinner" />
              <span>Carregando camada {loadingLayers.join(', ')}...</span>
            </>
          )}
        </div>
      )}

      {/* Footer Attribution */}
      <footer className="credit-bar">
        <div className="credit-chip">
          <span>Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · BodyParts3D (CC BY 4.0)</span>
        </div>
        <div className="credit-chip">
          <a href="https://github.com/charlesx010/open-ortho-atlas" target="_blank" rel="noreferrer">
            <Github size={12} style={{ verticalAlign: 'middle', marginRight: 3 }} />
            GitHub
          </a>
          <span>·</span>
          <button onClick={() => setShowInfoModal(true)}>Licenças & Blender</button>
        </div>
      </footer>

      {/* Info & Blender Editability Modal */}
      {showInfoModal && (
        <div className="modal-backdrop" onClick={() => setShowInfoModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3>Open Ortho Atlas — Código Aberto & Editável</h3>
              <button
                onClick={() => setShowInfoModal(false)}
                style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}
              >
                <X size={18} />
              </button>
            </div>
            <p>
              Este atlas é 100% editável peça por peça. Cada osso, ligamento, polia, músculo, artéria, veia, nervo,
              fáscia e envelope cutâneo mantém seu próprio nó e identificador (<code>&lt;tipo&gt;.&lt;nome&gt;.R</code>).
            </p>
            <p>
              <strong>Uso no Blender 4.2 LTS:</strong>
            </p>
            <pre>{`import atlas_loader as atlas
atlas.load_region("${activeRegionCfg.regionId}", side="R")
atlas.set_pose_preset("${regionKey === 'upper_limb' ? 'kocher_pronation' : regionKey === 'lower_limb' ? 'tka_flexion_90' : 'lumbar_flexion'}")
atlas.set_surgical_approach("${activeRegionCfg.blenderApproach}", step=4)
atlas.cut_skin_window("${activeRegionCfg.blenderApproach}", width_mm=48)
atlas.fracture_bone("${activeRegionCfg.blenderBone}", ...)`}</pre>
            <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              <strong>Créditos obrigatórios:</strong> Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) ·
              BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT) · Rig Biomechanics inspired by human-muscle-rig
              (CC BY 4.0). Código sob licença MIT; malhas 3D derivadas sob CC BY-SA 4.0.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
