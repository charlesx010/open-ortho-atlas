# Open Ortho Atlas — Atlas 3D Aberto de Anatomia Ortopédica

Atlas modular 3D de anatomia ortopédica cirúrgica **100% editável**, construído com malhas anatômicas reais (sem geração difusa de ossos/tecidos), dividido em **10 camadas independentes** (do osso à pele) e pronto para dois fluxos integrados:

1. **Web / Mobile 60 FPS (PWA via GitHub Pages)**: visualização interativa ultraleve com carregamento sob demanda (*lazy loading*) de arquivos `.glb` comprimidos em **Meshopt** + **Vertex AO pré-assado** (`COLOR_0`), combinações livres de camadas, corte em plano real (Axial/Coronal/Sagital), **6 acessos cirúrgicos passo a passo (5 estágios da Pele ao Osso)** e **Modo Estúdio de Vídeo** (9:16 Reels/TikTok, 16:9 YouTube e gravação WebM direta).
2. **Blender 4.2 LTS 100% Editável (`pipeline/blender/atlas_loader.py`)**: mestre `.blend` completo do **Membro Superior Direito** (espelhável para Esquerdo com 1 comando), permitindo ocultar/transparecer qualquer estrutura individual, abrir janelas cirúrgicas booleanas na pele/fáscia (`cut_skin_window`), criar linhas de fratura com desvio/angulação (`fracture_bone`) e importar placas, parafusos ou instrumentos cirúrgicos (`import_implant`).

---

## Módulo v1: Membro Superior Completo (`01_membro_superior`)

Cobertura contínua da **cintura escapular e ombro até as falanges distais da mão** (sem vasos ou nervos truncados), com correções anatômicas cirúrgicas no túnel do carpo, arco palmar superficial, retináculo flexor, palmar longo, polias flexoras (A1–A5, C1–C3 e polegar), nervos mediano/musculocutâneo/NIA e vasos circunflexos/ulnares.

### Contrato das 10 Camadas Independentes

| Camada | Arquivo GLB (`apps/web/public/models/upper_limb/`) | Conteúdo |
| :--- | :--- | :--- |
| `L0` | *(metadados JSON + curvas/pinos 3D)* | Landmarks ósseos, pivôs articulares (`shoulder_gh`, `elbow_trochlea`, `wrist_radiocarpal`), zonas de perigo, portais artroscópicos e linhas de incisão |
| `L1` | `L1_bones.glb` | Todos os 32 ossos do membro superior (selados para cortes booleanos/fratura) |
| `L1_contexto` | `L1_thorax_context.glb` | Esterno e costelas 1–5 (referência torácica opcional) |
| `L2` | `L2_cartilage.glb` | Lábio glenoidal, discos articulares (AC/EC) e cartilagem hialina reconstruída |
| `L3` | `L3_ligaments_bursas.glb` | Ligamentos (ombro, cotovelo, membrana interóssea, punho/mão), cápsulas, bursas, bainhas e **12 polias digitais reais** |
| `L4a` | `L4a_muscles_superficial.glb` | Músculos superficiais (deltoide, peitoral maior, trapézio, bíceps, braquiorradial, FCR, palmar longo, FCU, FDS, extensores superficiais) com ventre × tendão |
| `L4b` | `L4b_muscles_deep.glb` | Músculos profundos (manguito rotador, peitoral menor, braquial, tríceps, FDP, FPL, pronador quadrado, supinador, intrínsecos da mão + interósseos completos) |
| `L5` | `L5_arteries.glb` | Árvore arterial contínua (subclávia → axilar → braquial → radial/ulnar → arcos palmares → digitais) |
| `L6` | `L6_veins.glb` | Rede venosa contínua (cefálica no sulco deltopeitoral, basílica, braquiais, radiais/ulnares, arcos venosos) |
| `L7` | `L7_nerves.glb` | Plexo braquial completo e ramos terminais (axilar, supraescapular, musculocutâneo, radial/NIP, mediano/NIA, ulnar, cutâneos) |
| `L8a` | `L8a_fascia.glb` | Fáscias (peitoral, clavipeitoral, deltoidea, braquial, antebraquial, dorsal da mão), aponeurose palmar, fáscias tenar/hipotenar e retináculos flexor/extensor |
| `L8b` | `L8b_skin.glb` | Envelope cutâneo contínuo (hemitórax direito + membro superior completo) e unhas |

### 6 Acessos Cirúrgicos — Membro Superior (Sequenciador 5 Passos: Pele → Fáscia → Superficial → Profundo/Risco → Osso)
1. **Via Deltopeitoral** (Ombro anterior / úmero proximal / artroplastia / Latarjet)
2. **Via Transdeltoidea Lateral / MacKenzie** (Manguito rotador / tubérculo maior)
3. **Via Posterior de Judet** (Escápula / glenoide posterior)
4. **Via Lateral de Kocher** (Cotovelo / cabeça do rádio / LUCL)
5. **Via Volar de Henry** (Rádio distal / placa bloqueada volar)
6. **Liberação do Túnel do Carpo** (Retináculo flexor / descompressão do nervo mediano)

---

## Módulo v2: Membro Inferior Completo (`02_membro_inferior`)

Acesso direto no Web App via seletor **`Superior | Inferior`** ou link `https://charlesx010.github.io/open-ortho-atlas/?region=lower_limb`.

Cobertura contínua da **hemipelve e quadril até os pododáctilos** (366 malhas, 201 landmarks, 11 GLBs Meshopt = **3,67 MB total**), incluindo reconstrução do ligamento patelar e tendão quadricipital separados, meniscos medial/lateral, lábio acetabular, cartilagem da cabeça femoral, retináculos fibulares/extensores corrigidos, trajetos corrigidos do nervo isquiático, safena parva, nervo sural e artéria genicular descendente, além dos lumbricais completos do pé.

### 6 Acessos Cirúrgicos — Membro Inferior (5 Passos: Pele → Fáscia → Superficial → Profundo/Risco → Osso)
1. **Via Anterior Direta / Hueter** (Quadril anterior / ATQ / cabeça e colo femoral)
2. **Via Posterior de Kocher-Langenbeck** (Acetábulo posterior / nervo isquiático & MCFA)
3. **Via Lateral Direta de Hardinge** (Quadril lateral / proteção do n. glúteo superior)
4. **Via Parapatelar Medial** (Joelho anterior / ATJ / LCA, LCP e meniscos)
5. **Via Lateral / Posterolateral do Joelho** (Canto posterolateral / n. fibular comum)
6. **Via Lateral do Tornozelo** (Fíbula distal / sindesmose / LTFA, LCF & n. sural)

---

## Módulo v2.2: Articulação Biomecânica Editável (`Atlas_Rig`)

Ambos os módulos (**Membro Superior** com 5 ossos e **Membro Inferior** com 6 ossos incluindo patela acoplada ao joelho) agora incluem esqueleto anatômico editável exportado nos 22 GLBs Meshopt sem perder nenhuma das 341 + 366 malhas individuais, `COLOR_0` (Vertex AO) ou cortes booleanos:

- **Web App (`Movimento`):** presets cirúrgicos de 1 clique (**Cadeira de Praia**, **Abdução 90°**, **Kocher / Pronação 80°**, **Henry / Supino**, **Kocher-Langenbeck**, **ATJ Joelho 90°**, **FABER/Patrick**, **Tornozelo Plantiflexão + Inversão**), sliders em tempo real por articulação e botão **Animar articulação** em 60 FPS (`frustumCulled = false` em `SkinnedMesh`).
- **Payloads Meshopt Skinned:** `4,40 MB` (Membro Superior) · `4,89 MB` (Membro Inferior), com 100% dos nós e pesos (`JOINTS_0`, `WEIGHTS_0`, `COLOR_0`) preservados.

## Uso no Blender 4.2 LTS (100% Editável + Articulável)

```python
import sys
sys.path.insert(0, "pipeline/blender")
import atlas_loader as atlas

atlas.load_region(
    "01_membro_superior",  # ou "02_membro_inferior"
    side="R",  # ou "L" (espelhamento automático de malhas, normais, ossos e eixos!)
    layers=["L1", "L2", "L3", "L4a", "L4b", "L5", "L6", "L7", "L8a", "L8b"],
    style="clinical_light",  # ou "surgical_dark"
)
atlas.set_pose_preset("kocher_pronation")  # ou atlas.set_pose({"elbow_flex": 90, "forearm_pronation": 80})
atlas.set_surgical_approach("kocher_elbow", step=4)
atlas.cut_skin_window("kocher_elbow", width_mm=48.0)
atlas.fracture_bone("bone.humerus.R", plane_co=(0.0, 0.0, -0.035), plane_no=(0.15, 0.0, 1.0), displacement_mm=(-8, 4, 0), rotation_deg=(0, 12, 0))
atlas.frame_camera(view="lateral", aspect=(9, 16), resolution=(1080, 1920))
```

## Desenvolvimento Local da Aplicação Web

```bash
cd apps/web
npm install
npm run dev
```

## Licenças e Créditos

- **Código e Web App:** MIT License ([`LICENSE`](./LICENSE))
- **Modelos 3D:** CC BY-SA 4.0 ([`LICENSE-MODELS.md`](./LICENSE-MODELS.md))
- **Créditos completos:** [`ATTRIBUTION.md`](./ATTRIBUTION.md) — Z-Anatomy (CC BY-SA 4.0) · Live Anatomy Atlas (CC BY-SA 4.0) · BodyParts3D (DBCLS, CC BY 4.0) · Anatomy Studio (MIT) · Rig Biomechanics inspired by human-muscle-rig (CC BY 4.0).
