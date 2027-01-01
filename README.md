# Open Ortho Atlas v3.2 — Atlas 3D Aberto e Articulável de Anatomia Ortopédica

Atlas modular 3D de anatomia ortopédica cirúrgica **100% editável e articulável**, construído com malhas anatômicas reais (sem geração difusa de ossos/tecidos), dividido em **10 camadas independentes** (do osso à pele) e pronto para dois fluxos integrados:

1. **Web / Mobile 60 FPS (PWA via GitHub Pages):** https://charlesx010.github.io/open-ortho-atlas/ — visualização interativa fotorrealista (`MeshPhysicalMaterial` + `RoomEnvironment` PMREM + `PCFSoftShadowMap` 2048px) com **render-on-demand** e cache de sombras, *lazy loading* em **Meshopt** + **Contact AO 24 raios** (`COLOR_0`), busca sem acentos em **PT-BR / Latim / TA2**, seletor **`Superior | Inferior | Coluna`**, **17 acessos cirúrgicos × 5 passos**, aba **`Movimento`**, plano de corte 3-eixos e **Modo Estúdio de Vídeo** (`9:16 Reels` / `16:9 YouTube` / PNG transparente RGBA / WebM).
2. **Blender 4.2 LTS + Bridge V4.2 (`atlas_loader.py` v3.1 + `render_video_pack.py`):** mestres `.blend` completos, despenetrados (`v3.1`) e articuláveis com rig C¹ dos 3 pilares ortopédicos (espelháveis `R ↔ L`), abertura booleana de janela cirúrgica (`cut_skin_window`), fraturas editáveis preservando `ARMATURE` (`fracture_bone`), implantes ortopédicos reais (`load_implant`), fundo transparente RGBA OIDN `ACCURATE` e projeção 2D de *callouts* para Remotion (`project_landmarks_2d`).

---

## Os 3 Pilares Publicados (`v3.2.0`)

| Módulo | Link direto no Web App | Malhas | Ossos do Rig | Acessos × 5 Passos | Meshopt Skinned |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`01_membro_superior`** | `?region=upper_limb` | `341` | `5` | `6` | **`4,51 MB`** |
| **`02_membro_inferior`** | `?region=lower_limb` | `366` | `6` (patela acoplada) | `6` | **`4,98 MB`** |
| **`03_coluna_vertebral`** | `?region=spine` | `296` | `5` (axial C1–Cóccix) | `5` | **`5,04 MB`** |

### Novidades da `v3.2.0`
- **Taxonomia 100% PT-BR + TA2 (`name_la` / `ta2_id`):** `1.003/1.003` estruturas (`968` TA2 oficial + `35` anatômicas manuais) e `403/403` landmarks traduzidos para português do Brasil pós-Acordo Ortográfico de 2009.
- **Metadados anatômicos completos:** `200/200` malhas musculares/tendíneas (`L4a + L4b`) com **origem, inserção, inervação, vascularização e ação** + `86` malhas neurovasculares críticas (`L5 + L7`) enriquecidas (`148` notas clínicas e `36` alertas de perigo).
- **Web App otimizado:** busca sem acentos priorizando prefixos em PT-BR, exibição de `TA2:...` no Inspetor e **renderização sob demanda** (`shadowMap.autoUpdate = false`, `0%` CPU/GPU em repouso, mantendo 30 fps contínuos durante gravação WebM).

### Contrato das 10 Camadas Independentes
`L0` (landmarks, pivôs, zonas de perigo) · `L1` (ossos selados) · `L1_contexto` (tórax/pelve/ilíacos/costelas opcionais) · `L2` (cartilagem, meniscos, lábio, 23 discos + núcleos pulposos) · `L3` (ligamentos, cápsulas, bursas e polias A1–A5/C1–C3) · `L4a` (músculos superficiais) · `L4b` (músculos profundos) · `L5` (artérias) · `L6` (veias) · `L7` (nervos, plexos, medula espinal, dura-máter e cauda equina) · `L8a` (fáscias e retináculos) · `L8b` (pele e unhas).

### 17 Acessos Cirúrgicos (5 Passos: Pele → Osso)
- **Membro Superior (6):** Deltopeitoral · Transdeltoidea Lateral (MacKenzie) · Posterior de Judet · Lateral de Kocher (Cotovelo) · Volar de Henry (Rádio Distal) · Túnel do Carpo.
- **Membro Inferior (6):** Anterior Direta (Hueter) · Kocher-Langenbeck (Ciático) · Lateral Direta de Hardinge · Parapatelar Medial (ATJ) · Lateral/Posterolateral do Joelho · Lateral do Tornozelo (Fíbula).
- **Coluna Vertebral (5):** Smith-Robinson (Cervical Anterior) · Posterior Cervical Mediana · Posterior Torácica (Pedículos) · Microdiscectomia Lombar (L4–L5) · ALIF Anterior Lombar (L5–S1).

---

## Uso no Blender 4.2 LTS & Bridge de Vídeo V4.2 (`render_video_pack.py`)

```python
import sys
sys.path.insert(0, "pipeline/blender")
import atlas_loader as atlas

atlas.load_region("03_coluna_vertebral", side="R", style="surgical_dark")
atlas.set_pose_preset("lumbar_flexion")
atlas.set_surgical_approach("lumbar_microdiscectomy", step=4)
atlas.frame_camera(view="lumbar_post", aspect=(9, 16), resolution=(1080, 1920))
info = atlas.render_plate("/tmp/l4l5.png", resolution=(1080, 1920), samples=32, transparent=True, callout_ids=["disc.nucleus_l4_l5.M", "nerve.cauda_equina.M"])
```

Ou via receitas JSON prontas em [`pipeline/video_recipes/`](./pipeline/video_recipes/):

```bash
blender -b --factory-startup --python pipeline/blender/render_video_pack.py -- \
  --recipe pipeline/video_recipes/01_umero_proximal_deltopeitoral.json \
  --out /tmp/pack_umero --preview
```

Receitas incluídas: `01_umero_proximal_deltopeitoral.json`, `02_radio_distal_henry.json`, `03_quadril_kocher_langenbeck.json`, `04_joelho_atj_parapatelar.json`, `05_coluna_hernia_discal_L4L5.json`.

---

## Desenvolvimento Local da Aplicação Web

```bash
cd apps/web
npm install
npm run dev
```

## Licenças e Créditos

- **Código e Web App:** MIT License ([`LICENSE`](./LICENSE))
- **Modelos 3D:** CC BY-SA 4.0 ([`LICENSE-MODELS.md`](./LICENSE-MODELS.md))
- **Atribuição obrigatória:** `Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT) · Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0)`
