export type LayerId =
  | 'L1'
  | 'L1_contexto'
  | 'L2'
  | 'L3'
  | 'L4a'
  | 'L4b'
  | 'L5'
  | 'L6'
  | 'L7'
  | 'L8a'
  | 'L8b';

export interface LayerManifestEntry {
  id: LayerId;
  label_pt: string;
  short_pt: string;
  file: string;
  color_hex: string;
  default_visible: boolean;
  default_opacity: number;
  mesh_count: number;
  meshopt_kb: number;
  description_pt: string;
}

export interface StructureEntry {
  atlas_id: string;
  name_pt: string;
  name_en: string;
  name_la: string;
  ta2_id?: string;
  layer: LayerId;
  group: string;
  side: 'R' | 'L' | 'M';
  center_mm: [number, number, number];
  size_mm: [number, number, number];
  clinical_notes?: string;
  origin?: string;
  insertion?: string;
  innervation?: string;
  vascularization?: string;
  action?: string;
  danger_alert?: string;
}

export interface LandmarkEntry {
  atlas_id: string;
  bone: string | null;
  label_en: string;
  label_pt?: string;
  category: string;
  pos_mm: [number, number, number];
}

export interface ApproachStep {
  step: number;
  title_pt: string;
  layer_badge: string;
  description_pt: string;
  visible_layers: LayerId[];
  layer_opacities?: Partial<Record<LayerId, number>>;
  hide_ids?: string[];
  ghost_ids?: string[];
  highlight_ids?: string[];
  show_incision?: boolean;
}

export interface RigCoupledBone {
  bone: string;
  axis_bl: [number, number, number];
  axis_three: [number, number, number];
  ratio: number;
}

export interface RigJointDef {
  id: string;
  label_pt: string;
  bone: string;
  axis_bl: [number, number, number];
  axis_three: [number, number, number];
  min_deg: number;
  max_deg: number;
  default_deg: number;
  coupled?: RigCoupledBone[];
}

export interface PosePreset {
  id: string;
  label_pt: string;
  angles_deg: Record<string, number>;
}

export interface RigSpec {
  armature_name: string;
  bones: string[];
  primary_anim_joint: string;
  joints: RigJointDef[];
  pose_presets: PosePreset[];
}

export interface SurgicalApproach {
  id: string;
  title_pt: string;
  region_pt: string;
  indications_pt: string;
  internervous_plane_pt: string;
  danger_structures: string[];
  recommended_pose_id?: string;
  incision_curve_m: [number, number, number][]; // Blender Z-up meters (converted to Y-up in Three.js)
  camera_focus: {
    target_bl_m: [number, number, number];
    view_dir_bl: [number, number, number];
    distance_m: number;
  };
  steps: ApproachStep[];
}

export interface QuickCombo {
  id: string;
  label_pt: string;
  layers: LayerId[];
  opacities?: Partial<Record<LayerId, number>>;
}

export interface HeroAtlasInfo {
  albedo: string;
  normal: string;
  roughness: string;
  size_mb: number;
  hero_ids: string[];
}

export interface AtlasCatalog {
  region_id: string;
  title_pt: string;
  version: string;
  attribution: string;
  total_meshes: number;
  total_meshopt_mb: number;
  joint_pivots_mm: Record<string, [number, number, number]>;
  rig_spec?: RigSpec;
  hero_atlas?: HeroAtlasInfo;
  layer_manifest: LayerManifestEntry[];
  quick_combos: QuickCombo[];
  structures: StructureEntry[];
  landmarks: LandmarkEntry[];
  surgical_approaches: SurgicalApproach[];
}

export type RegionKey = 'upper_limb' | 'lower_limb' | 'spine';
export type ThemeMode = 'light' | 'dark' | 'pitch_black';
export type VisualStyle = 'photoreal' | 'didactic' | 'xray';
export type TextureQuality = 'standard' | 'ultra_hd';
export type AspectMode = 'free' | '9:16' | '16:9';
export type ClipAxis = 'none' | 'axial' | 'coronal' | 'sagittal';
