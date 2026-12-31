# Licenciamento dos Modelos Anatômicos 3D / 3D Model Licenses

Este repositório utiliza um modelo de licença dupla:
- **Código-fonte, scripts Blender/Python, catálogo JSON e aplicação Web (`apps/web/`, `pipeline/`)**: **MIT License** (consulte [`LICENSE`](./LICENSE)).
- **Malhas anatômicas 3D derivadas (`apps/web/public/models/**/*.glb` e mestres `.blend`)**: distribuídas sob **Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**, preservando a compatibilidade com todas as fontes anatômicas abertas utilizadas:

1. **Z-Anatomy** (https://www.z-anatomy.com/) — **CC BY-SA 4.0**. Base geométrica osteológica, articular, muscular, fascial, cutânea e neurovascular.
2. **Live Anatomy Atlas** (https://github.com/musi27/live-anatomy-atlas) — **CC BY-SA 4.0**. Correções regionais validadas de trajetos neurovasculares, túnel do carpo, retináculo flexor, polias digitais (A1–A5, C1–C3, polegar), aponeurose palmar, interósseos palmares e marcos ósseos (`landmarks.json`).
3. **BodyParts3D / Anatomography** (Database Center for Life Science — DBCLS) — **CC BY 4.0** (atualização oficial em 27/02/2025; legado CC BY-SA 2.1 Japan).
4. **Anatomy Studio** (https://github.com/anaba5is/anatomy-studio) — **MIT License**. Inspiração de glossário anatômico PT-BR.

Ao redistribuir ou adaptar qualquer arquivo `.glb` ou `.blend` deste projeto, mantenha os créditos obrigatórios listados em [`ATTRIBUTION.md`](./ATTRIBUTION.md) e compartilhe malhas derivadas sob **CC BY-SA 4.0**.
