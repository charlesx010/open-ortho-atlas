"""Metadados neurovasculares curados em PT-BR (padrão TEOT/SBOT) para
estruturas arteriais (L5) e neurais (L7) críticas nos 3 módulos do
Open Ortho Atlas.

Chaves indexadas pelo ``atlas_id`` sem sufixo de lateralidade (.R / .L / .M).
Ao aplicar, ``clinical_notes`` e ``danger_alert`` pré-existentes no catálogo
são sempre preservados (preenche-se apenas quando ausente).
"""

from __future__ import annotations

NEUROVASCULAR_METADATA_PT: dict[str, dict[str, str]] = {
    # =========================================================================
    # MEMBRO SUPERIOR — ARTÉRIAS (L5)
    # =========================================================================
    "artery.subclavian": {
        "origin": "Direita: tronco braquiocefálico; esquerda: arco aórtico",
        "vascularization": "Membro superior (torna-se a. axilar após a 1ª costela), SNC (a. vertebral) e parede torácica",
        "clinical_notes": "Cursa no espaço interescalênico sobre o sulco da 1ª costela; risco em fraturas desviadas do terço médio da clavícula.",
    },
    "artery.axillary": {
        "origin": "Continuação da artéria subclávia na borda lateral da 1ª costela",
        "vascularization": "Cintura escapular, parede torácica anterolateral e transição para o braço (3 porções pelo peitoral menor)",
        "clinical_notes": "Emite toracoacromial, torácica lateral, subescapular e circunflexas umerais anterior e posterior.",
    },
    "artery.thoracoacromial": {
        "origin": "2ª porção da artéria axilar (borda superior do peitoral menor)",
        "vascularization": "Peitorais, deltoide anterior, acrômio e clavícula (ramos peitoral, deltoideo, acromial e clavicular)",
        "clinical_notes": "Ramo deltoideo acompanha a veia cefálica no sulco deltopeitoral.",
    },
    "artery.anterior_circumflex_humeral": {
        "origin": "3ª porção da artéria axilar",
        "vascularization": "Ramo arqueado ascendente no sulco intertubercular (vascularização da cabeça umeral e tubérculo maior)",
        "clinical_notes": "Menor calibre que a posterior, mas historicamente relevante na anastomose periarticular do úmero proximal.",
    },
    "artery.posterior_circumflex_humeral": {
        "origin": "3ª porção da artéria axilar",
        "vascularization": "Principal suprimento da cabeça do úmero (~64% em estudos de perfusão), deltoide e articulação glenoumeral",
        "clinical_notes": "Atravessa o espaço quadrangular junto ao nervo axilar (~5–7 cm distal ao acrômio).",
        "danger_alert": "Risco crítico em osteotomias, placas laterais e abordagens deltoideas estendidas (> 5 cm distal ao acrômio).",
    },
    "artery.subscapular": {
        "origin": "3ª porção da artéria axilar (maior ramo axilar)",
        "vascularization": "Escápula e parede lateral torácica (bifurca-se em circunflexa da escápula e toracodorsal)",
    },
    "artery.circumflex_scapular": {
        "origin": "Artéria subescapular",
        "vascularization": "Músculos da fossa infraespinal e anastomoses periescapulares",
        "clinical_notes": "Passa pelo espaço triangular medial junto às veias homônimas (marco no acesso posterior da escápula).",
    },
    "artery.brachial": {
        "origin": "Continuação da artéria axilar na borda inferior do redondo maior",
        "vascularization": "Braço anterior e antebraço/mão (bifurca-se em radial e ulnar na fossa cubital)",
        "clinical_notes": "Situa-se sob a aponeurose bicipital, medial ao tendão do bíceps; lesão grave em fraturas supracondilianas desviadas (Gartland III).",
    },
    "artery.deep_brachial": {
        "origin": "Face posteromedial da artéria braquial proximal",
        "vascularization": "Tríceps braquial e rede arterial do cotovelo (colaterais radial e média)",
        "clinical_notes": "Acompanha o nervo radial no intervalo triangular e no sulco espiral do úmero.",
        "danger_alert": "Risco junto ao nervo radial em fraturas e acessos posteriores/laterais à diáfise umeral.",
    },
    "artery.radial": {
        "origin": "Bifurcação lateral da artéria braquial na fossa cubital",
        "vascularization": "Compartimento anterior/lateral do antebraço, polegar e arco palmar profundo",
        "clinical_notes": "No acesso volar de Henry, é retraída ulnarmente preservando seu trajeto entre braquiorradial e FCR.",
    },
    "artery.ulnar": {
        "origin": "Bifurcação medial da artéria braquial na fossa cubital",
        "vascularization": "Compartimento medial/anterior do antebraço e arco palmar superficial (principal contribuição)",
        "clinical_notes": "Cursa no canal de Guyon, radial ao pisiforme e ao nervo ulnar.",
    },
    "artery.common_interosseous_artery": {
        "origin": "Artéria ulnar proximal (abaixo da tuberosidade radial)",
        "vascularization": "Divide-se em interósseas anterior e posterior para os compartimentos profundos do antebraço",
    },
    "artery.posterior_interosseous_artery": {
        "origin": "Artéria interóssea comum",
        "vascularization": "Compartimento extensor do antebraço (retalho pediculado reverso do antebraço)",
    },
    "artery.superficial_palmar_arch": {
        "origin": "Continuação distal da artéria ulnar (anastomose com ramo palmar superficial da radial)",
        "vascularization": "Artérias digitais palmares comuns e próprias dos dedos 2º a 5º",
        "clinical_notes": "Localiza-se aproximadamente na linha cardinal de Kaplan (borda distal do polegar abduzido).",
    },
    "artery.deep_palmar_arch": {
        "origin": "Continuação terminal da artéria radial (anastomose com ramo palmar profundo da ulnar)",
        "vascularization": "Artérias metacarpais palmares, polegar e lado radial do indicador",
        "clinical_notes": "Cursa ~1 cm proximal ao arco superficial, profundamente aos tendões flexores.",
    },

    # =========================================================================
    # MEMBRO SUPERIOR — NERVOS (L7)
    # =========================================================================
    "nerve.accessory_xi": {
        "origin": "Núcleo espinhal (C1–C5/C6) e forame jugular (NC XI)",
        "innervation": "Motor: esternocleidomastoideo e trapézio (descendente, transverso e ascendente)",
        "clinical_notes": "Cruza o triângulo posterior do pescoço; lesão gera queda do ombro e escápula alada lateral.",
    },
    "nerve.brachial_plexus_roots": {
        "origin": "Ramos anteriores de C5, C6, C7, C8 e T1",
        "innervation": "Toda a inervação motora e sensitiva do membro superior (exceto trapézio)",
        "clinical_notes": "Emerge no triângulo interescalênico entre escaleno anterior e médio.",
    },
    "nerve.suprascapular": {
        "origin": "Tronco superior do plexo braquial (C5–C6, ponto de Erb)",
        "innervation": "Motor: supraespinal e infraespinal. Sensitivo: cápsula glenoumeral e AC",
        "clinical_notes": "Passa sob o ligamento transverso superior da escápula (incisura supraescapular) e contorna a incisura espinoglenoidal.",
    },
    "nerve.long_thoracic": {
        "origin": "Raízes diretas C5, C6 e C7 (atravessa o escaleno médio)",
        "innervation": "Motor: músculo serrátil anterior",
        "clinical_notes": "Desce sobre a face externa do serrátil anterior; lesão produz escápula alada medial clássica.",
    },
    "nerve.axillary": {
        "origin": "Fascículo posterior do plexo braquial (C5–C6)",
        "innervation": "Motor: deltoide e redondo menor. Sensitivo: região lateral do ombro (n. cutâneo lateral superior do braço)",
        "clinical_notes": "Contorna o colo cirúrgico do úmero pelo espaço quadrangular (~5–7 cm distal à borda lateral do acrômio).",
        "danger_alert": "Zona de perigo crítica em acessos deltoideos laterais, osteossíntese com placa MIPO e luxação anterior do ombro.",
    },
    "nerve.musculocutaneous": {
        "origin": "Fascículo lateral do plexo braquial (C5–C7)",
        "innervation": "Motor: coracobraquial, bíceps braquial e braquial. Sensitivo: antebraço lateral (n. cutâneo lateral do antebraço)",
        "clinical_notes": "Perfura o coracobraquial ~5–8 cm distal ao processo coracoide; risco em Latarjet e retração medial no acesso deltopeitoral.",
        "danger_alert": "Atenção à retração medial vigorosa sob o tendão conjunto (~5–8 cm do coracoide).",
    },
    "nerve.radial": {
        "origin": "Fascículo posterior do plexo braquial (C5–T1)",
        "innervation": "Motor: tríceps, ancôneo, braquiorradial, ERLC e extensores do antebraço (via NIP). Sensitivo: dorso lateral da mão e polegar",
        "clinical_notes": "Contorna o sulco espiral da diáfise umeral (~14 cm proximal ao epicôndilo lateral) e perfura o septo intermuscular lateral.",
        "danger_alert": "Nervo mais lesado em fraturas da diáfise umeral (Holstein-Lewis) e em acessos laterais/posteriores do úmero.",
    },
    "nerve.posterior_interosseous": {
        "origin": "Ramo profundo (motor) do nervo radial ao nível do capítulo/cabeça do rádio",
        "innervation": "Motor: supinador e todos os extensores do antebraço (exceto ERCL e braquiorradial)",
        "clinical_notes": "Penetra no supinador sob a arcada de Frohse; a pronação do antebraço afasta o NIP medialmente do rádio proximal.",
        "danger_alert": "Risco elevado no acesso lateral/anterior proximal do rádio (sempre pronar o antebraço ao abordar o terço proximal).",
    },
    "nerve.superficial_radial": {
        "origin": "Ramo sensitivo terminal do nervo radial",
        "innervation": "Sensitivo: dorso radial da mão, 1º espaço dorsal e dorso de polegar/indicador/metade do médio",
        "clinical_notes": "Desce sob o braquiorradial; torna-se subcutâneo ~8–9 cm proximal ao estiloide radial (síndrome de Wartenberg).",
    },
    "nerve.median": {
        "origin": "Fascículos lateral (C5–C7) e medial (C8–T1) do plexo braquial",
        "innervation": "Motor: flexores/pronadores do antebraço (exceto FUC e parte ulnar do FDP), tenares (exceto adutor) e 1º–2º lumbricais. Sensitivo: palma radial e 3,5 dedos radiais",
        "clinical_notes": "Atravessa as cabeças do pronador redondo e passa sob o retináculo dos flexores no túnel do carpo (mais superficial estrutura neural do túnel).",
    },
    "nerve.anterior_interosseous": {
        "origin": "Ramo motor profundo do nervo mediano no antebraço proximal",
        "innervation": "Motor puro: FLP, FDP (2º e 3º dedos) e pronador quadrado",
        "clinical_notes": "Lesão gera perda do sinal do 'OK' (extensão da IF do polegar e IFD do indicador) sem déficit sensitivo.",
    },
    "nerve.ulnar": {
        "origin": "Fascículo medial do plexo braquial (C8–T1)",
        "innervation": "Motor: FUC, FDP (4º–5º dedos), intrínsecos da mão (exceto tenares/1º–2º lumbricais) e adutor do polegar. Sensitivo: 1,5 dedo ulnar",
        "clinical_notes": "Cruza o sulco retroepitroclear (túnel cubital) e entra na mão pelo canal de Guyon, ulnar à artéria ulnar.",
        "danger_alert": "Sempre identificar e proteger em fixação de úmero distal (especialmente pinos mediais e osteotomia do olécrano).",
    },
    "nerve.deep_branch_of_ulnar_nerve": {
        "origin": "Bifurcação do nervo ulnar após o pisiforme (canal de Guyon)",
        "innervation": "Motor: hipotenares, interósseos palmares/dorsais, 3º–4º lumbricais, adutor do polegar e cabeça profunda do FCP",
        "clinical_notes": "Contorna o hâmulo do hamato (compressão na síndrome do canal de Guyon zona II).",
    },
    "nerve.lateral_antebrachial_cutaneous_nerve": {
        "origin": "Continuação sensitiva terminal do nervo musculocutâneo",
        "innervation": "Sensitivo: face anterolateral e posterolateral do antebraço",
        "clinical_notes": "Emerge lateralmente ao tendão do bíceps distal junto à veia cefálica (risco em reparo do bíceps distal).",
    },
    "nerve.thoracodorsal": {
        "origin": "Fascículo posterior do plexo braquial (C6–C8)",
        "innervation": "Motor: músculo latíssimo do dorso",
        "clinical_notes": "Acompanha a artéria toracodorsal na parede axilar posterior.",
    },

    # =========================================================================
    # MEMBRO INFERIOR — ARTÉRIAS (L5)
    # =========================================================================
    "artery.common_iliac": {
        "origin": "Bifurcação da aorta abdominal (nível L4)",
        "vascularization": "Pelve e membro inferior (bifurca-se em ilíacas interna e externa)",
    },
    "artery.external_iliac": {
        "origin": "Artéria ilíaca comum",
        "vascularization": "Torna-se artéria femoral ao cruzar sob o ligamento inguinal",
        "clinical_notes": "Atenção à corona mortis (anastomose entre ilíaca externa/epigástrica inferior e obturatória) no ramo púbico superior.",
    },
    "artery.internal_iliac": {
        "origin": "Artéria ilíaca comum",
        "vascularization": "Órgãos pélvicos, região glútea, períneo e parede pélvica (divisões anterior e posterior)",
        "clinical_notes": "Em trauma pélvico instável com hemorragia arterial retroperitoneal, ramos da ilíaca interna são alvos de embolização.",
    },
    "artery.superior_gluteal": {
        "origin": "Divisão posterior da artéria ilíaca interna",
        "vascularization": "Glúteos médio, mínimo e máximo (principal ramo muscular glúteo)",
        "clinical_notes": "Emerge pelo forame isquiático maior acima do piriforme; risco em parafusos iliossacrais e acessos posteriores altos.",
    },
    "artery.inferior_gluteal": {
        "origin": "Divisão anterior da artéria ilíaca interna",
        "vascularization": "Glúteo máximo, rotadores externos e porção proximal do nervo ciático",
        "clinical_notes": "Emerge abaixo do piriforme, medial ao nervo ciático.",
    },
    "artery.obturator": {
        "origin": "Divisão anterior da artéria ilíaca interna",
        "vascularization": "Compartimento adutor medial e ramo acetabular (ligamento redondo da cabeça femoral)",
    },
    "artery.femoral": {
        "origin": "Continuação da artéria ilíaca externa sob o ligamento inguinal",
        "vascularization": "Principal tronco arterial da coxa (torna-se poplítea após o hiato dos adutores)",
        "clinical_notes": "No triângulo femoral segue a ordem NAVEL (lateral→medial): Nervo, Artéria, Veia, Espaço, Linfonodos.",
    },
    "artery.deep_femoral": {
        "origin": "Face posterolateral da artéria femoral (~3–5 cm distal ao ligamento inguinal)",
        "vascularization": "Principal irrigação muscular da coxa e anastomoses do quadril (circunflexas + 3–4 perfurantes)",
    },
    "artery.medial_circumflex_femoral": {
        "origin": "Artéria femoral profunda (ocasionalmente da femoral comum)",
        "vascularization": "Principal suprimento da cabeça e colo femoral (ramo ascendente profundo -> retinaculares posterossuperiores)",
        "clinical_notes": "Cursa junto à borda superior do quadrado femoral; sua lesão causa necrose avascular da cabeça femoral.",
        "danger_alert": "Preservar no acesso Kocher-Langenbeck mantendo inserção do obturador externo intacta.",
    },
    "artery.lateral_circumflex_femoral": {
        "origin": "Artéria femoral profunda",
        "vascularization": "Quadríceps, TFL, trocânter maior e parte anterior do colo femoral (ramos ascendente, transverso e descendente)",
        "clinical_notes": "Os ramos ascendentes cruzam o intervalo entre TFL e reto femoral no acesso anterior direto do quadril (precisam de ligadura cuidadosa).",
    },
    "artery.popliteal": {
        "origin": "Continuação da artéria femoral no hiato dos adutores (canal de Hunter)",
        "vascularization": "Rede articular do joelho (geniculares) e perna/pé (bifurca-se em tibial anterior e tronco tibioperoneal)",
        "clinical_notes": "Estrutura mais profunda e anterior da fossa poplítea, encostada à cápsula posterior do joelho.",
        "danger_alert": "Risco grave em luxação traumática do joelho, osteotomia tibial alta e corte tibial posterior na ATJ.",
    },
    "artery.anterior_tibial": {
        "origin": "Artéria poplítea (margem inferior do poplíteo)",
        "vascularization": "Compartimento anterior da perna e dorso do pé (torna-se dorsal do pé)",
        "clinical_notes": "Atravessa a parte proximal da membrana interóssea ~3–4 cm distal à fíbula.",
    },
    "artery.posterior_tibial": {
        "origin": "Tronco tibioperoneal",
        "vascularization": "Compartimento posterior da perna e planta do pé (artérias plantares medial e lateral)",
        "clinical_notes": "Passa posteriormente ao maléolo medial no túnel do tarso, entre os tendões FLD e FLH.",
    },
    "artery.fibular": {
        "origin": "Tronco tibioperoneal",
        "vascularization": "Compartimento lateral da perna, músculos profundos posteriores e região calcânea lateral",
        "clinical_notes": "Principal pedículo vascular no retalho livre osteocutâneo de fíbula.",
    },
    "artery.dorsalis_pedis": {
        "origin": "Continuação da artéria tibial anterior sob o retináculo extensor inferior",
        "vascularization": "Dorso do pé e contribuição profunda para o arco plantar (1º espaço intermetatarsal)",
        "clinical_notes": "Palpável lateralmente ao tendão do extensor longo do hálux (ELH).",
    },
    "artery.middle_genicular_artery": {
        "origin": "Face anterior da artéria poplítea",
        "vascularization": "Ligamentos cruzados anterior e posterior (LCA/LCP) e membrana sinovial",
    },

    # =========================================================================
    # MEMBRO INFERIOR — NERVOS (L7)
    # =========================================================================
    "nerve.femoral": {
        "origin": "Plexo lombar — divisões posteriores de L2–L4",
        "innervation": "Motor: iliopsoas, pectíneo, sartório e quadríceps. Sensitivo: face anterior da coxa e perna medial (n. safeno)",
        "clinical_notes": "Estrutura mais lateral do triângulo femoral (NAVEL); risco em afastadores anteriores na artroplastia do quadril.",
    },
    "nerve.obturator": {
        "origin": "Plexo lombar — divisões anteriores de L2–L4",
        "innervation": "Motor: adutores longo/curto/magno (porção adutora), grácil e obturador externo. Sensitivo: face medial da coxa",
    },
    "nerve.lateral_femoral_cutaneous": {
        "origin": "Plexo lombar (L2–L3)",
        "innervation": "Sensitivo puro: pele anterolateral da coxa",
        "clinical_notes": "Passa ~1–2 cm medial à EIAS sob/através do ligamento inguinal (meralgia parestésica e risco no acesso anterior direto do quadril).",
    },
    "nerve.superior_gluteal": {
        "origin": "Plexo sacral (L4–S1)",
        "innervation": "Motor: glúteo médio, glúteo mínimo e TFL",
        "clinical_notes": "Cursa no plano entre glúteo médio e mínimo ~5 cm acima do ápice do trocânter maior.",
        "danger_alert": "Zona de segurança de ~5 cm proximal ao trocânter maior no acesso lateral direto (Hardinge).",
    },
    "nerve.sciatic": {
        "origin": "Plexo sacral (L4–S3) — maior nervo periférico do corpo",
        "innervation": "Motor: isquiotibiais e toda a musculatura abaixo do joelho (via tibial e fibular comum). Sensitivo: perna lateral/posterior e pé",
        "clinical_notes": "Emerge abaixo do piriforme, posterior aos rotadores externos; manter quadril estendido e joelho fletido reduz sua tensão no Kocher-Langenbeck.",
        "danger_alert": "Monitorar e proteger em luxações posteriores do quadril, ATQ e fraturas da parede posterior do acetábulo.",
    },
    "nerve.tibial": {
        "origin": "Divisão medial do nervo ciático (L4–S3)",
        "innervation": "Motor: tríceps sural, tibial posterior, flexores dos dedos/hálux e intrínsecos plantares. Sensitivo: planta do pé",
        "clinical_notes": "Estrutura mais superficial e posterior na fossa poplítea; cruza o túnel do tarso posterior ao maléolo medial.",
    },
    "nerve.common_fibular": {
        "origin": "Divisão lateral do nervo ciático (L4–S2)",
        "innervation": "Motor e sensitivo dos compartimentos anterior e lateral da perna e dorso do pé",
        "clinical_notes": "Contorna superficialmente o colo da fíbula; lesão gera pé caído e déficit de eversão.",
        "danger_alert": "Risco elevado em osteotomias fibulares, ATJ em valgo acentuado, acesso lateral do joelho e luxações do joelho.",
    },
    "nerve.deep_fibular": {
        "origin": "Ramo anterior do nervo fibular comum no colo fibular",
        "innervation": "Motor: tibial anterior, ELD, ELH, fibular terceiro e extensores curtos. Sensitivo: 1º espaço interdigital dorsal",
    },
    "nerve.superficial_fibular": {
        "origin": "Ramo lateral do nervo fibular comum",
        "innervation": "Motor: fibular longo e fibular curto. Sensitivo: dorso do pé (exceto 1º espaço e borda lateral)",
        "clinical_notes": "Perfura a fáscia crural ~10–12 cm proximal ao maléolo lateral (cuidado na via lateral da fíbula distal).",
    },
    "nerve.saphenous": {
        "origin": "Ramo sensitivo terminal do nervo femoral (L3–L4)",
        "innervation": "Sensitivo puro: face medial da perna, tornozelo medial e arco medial do pé",
        "clinical_notes": "Acompanha a veia safena magna; ramo infrapatelar vulnerável na incisão parapatelar medial/ATJ e sutura meniscal medial.",
    },
    "nerve.sural": {
        "origin": "União dos nervos cutâneos surais medial (tibial) e lateral (fibular comum)",
        "innervation": "Sensitivo puro: face posterolateral distal da perna e borda lateral do pé",
        "clinical_notes": "Corre próximo à veia safena parva no trajeto retromaleolar lateral (risco em reparo percutâneo do Aquiles e via lateral estendida do calcâneo).",
    },

    # =========================================================================
    # COLUNA VERTEBRAL — ARTÉRIAS (L5)
    # =========================================================================
    "artery.vertebral_artery": {
        "origin": "1ª porção da artéria subclávia",
        "vascularization": "Medula cervical, tronco encefálico e cerebelo (forma a artéria basilar)",
        "clinical_notes": "Entra nos forames transversários em C6 (~90%), sobe de C6–C1 e cursa no sulco da a. vertebral sobre o arco posterior de C1 (V3).",
        "danger_alert": "Risco fatal/AVC em parafusos de massa lateral C1, pars/pedículo C2 ou descompressão lateral excessiva em ACDF.",
    },
    "artery.common_carotid_artery": {
        "origin": "Direita: tronco braquiocefálico; esquerda: arco aórtico",
        "vascularization": "Cabeça e pescoço (bifurca-se em C3–C4 em carótidas interna e externa)",
        "clinical_notes": "Afastada lateralmente dentro da bainha carotídea no acesso cervical anterior (Smith-Robinson).",
    },
    "artery.subclavian_artery": {
        "origin": "Tronco braquiocefálico (D) ou arco aórtico (E)",
        "vascularization": "Membro superior, artéria vertebral e parede torácica superior",
    },
    "artery.thoracic_aorta": {
        "origin": "Continuação do arco aórtico (nível T4–T12)",
        "vascularization": "Parede torácica posterior (intercostais) e medula espinhal toracolombar (a. de Adamkiewicz)",
        "clinical_notes": "Relação anterolateral esquerda com corpos vertebrais T4–T12 (cuidado em parafusos torácicos esquerdos).",
    },
    "artery.abdominal_aorta": {
        "origin": "Continuação da aorta torácica após o hiato aórtico (T12–L4)",
        "vascularization": "Vísceras abdominais, parede lombar e bifurcação ilíaca em L4",
        "clinical_notes": "Situa-se anterior e ligeiramente à esquerda da coluna lombar; risco em acessos anteriores (ALIF) e extrusão anterior de disco/parafuso.",
    },
    "artery.common_iliac_artery": {
        "origin": "Bifurcação aórtica ao nível de L4",
        "vascularization": "Pelve e membros inferiores (cruza sobre L5–S1 no acesso ALIF L5–S1)",
        "clinical_notes": "No acesso ALIF L5–S1 trabalha-se entre as bifurcações ilíacas; em L4–L5 mobiliza-se os vasos para a direita.",
    },
    "artery.lumbar_arteries": {
        "origin": "Face posterior da aorta abdominal (4 pares, L1–L4)",
        "vascularization": "Corpos vertebrais, musculatura paravertebral e raízes nervosas lombares",
        "clinical_notes": "Cursam no meio dos corpos vertebrais lombares (exigem ligadura em acessos laterais extremos XLIF/OLIF).",
    },
    "artery.median_sacral_artery": {
        "origin": "Face posterior da bifurcação aórtica (L4)",
        "vascularization": "Promontório sacral e face anterior do sacro/cóccix",
        "clinical_notes": "Primeiro vaso ligado/cauterizado na janela central do acesso ALIF L5–S1.",
    },
    "artery.anterior_spinal_artery": {
        "origin": "União de ramos das artérias vertebrais (reforçada por radiculares segmentares e Adamkiewicz T9–T12 à esquerda)",
        "vascularization": "Dois terços anteriores da medula espinhal (tratos corticoespinhal e espinotalâmico)",
        "clinical_notes": "Isquemia produz síndrome medular anterior (paraplegia com preservação de propriocepção dorsal).",
    },
    "artery.posterior_intercostal_arteries": {
        "origin": "Aorta torácica (3ª–11ª)",
        "vascularization": "Espaços intercostais, vértebras torácicas e ramos radiculomedulares (a. radicular magna costuma sair de T9–T12 esquerda)",
    },

    # =========================================================================
    # COLUNA VERTEBRAL — NERVOS & MEDULA (L7)
    # =========================================================================
    "nerve.spinal_dura": {
        "origin": "Continuação da dura-máter craniana no forame magno até S2",
        "innervation": "Envelope meníngeo protetor (ramos meníngeos recorrentes de Luschka inervam a face anterior)",
        "clinical_notes": "Lesão acidental intraoperatória exige sutura hermética para evitar fístula liquórica.",
    },
    "nerve.cauda_equina": {
        "origin": "Raízes nervosas de L2–S5/Co1 abaixo do cone medular (termina em L1–L2 no adulto)",
        "innervation": "Motricidade e sensibilidade dos membros inferiores, períneo e esfíncteres vesical/anal",
        "clinical_notes": "Hérnia discal central volumosa pode causar síndrome da cauda equina (emergência cirúrgica ortopédica < 24–48 h).",
    },
    "nerve.anterior_root_of_spinal_nerve": {
        "origin": "Corno anterior da medula espinhal",
        "innervation": "Fibras motoras somáticas (eferentes alfa/gama) e pré-ganglionares autonômicas",
    },
    "nerve.posterior_root_of_spinal_nerve": {
        "origin": "Gânglio espinhal (sensitivo) -> corno posterior da medula",
        "innervation": "Fibras aferentes sensitivas e proprioceptivas segmentares (dermátomos)",
    },
    "nerve.spinal_ganglion": {
        "origin": "Localizado no forame intervertebral (próximo ao pedículo)",
        "innervation": "Corpos celulares dos neurônios sensitivos primários",
        "clinical_notes": "Compressão intraforaminal (ex.: hérnia foraminal/extralateral) provoca dor radicular intensa e alodinia.",
    },
    "nerve.ganglia_of_sympathetic_trunk": {
        "origin": "Cadeia simpática paravertebral anterolateral (cervical, torácica e lombar)",
        "innervation": "Eferência autonômica simpática (vasomotora, sudomotora e pupilar)",
        "clinical_notes": "No acesso cervical anterior, lesão lateral ao longo do pescoço causa síndrome de Horner.",
    },
    "nerve.roots_of_brachial_plexus": {
        "origin": "Ramos ventrais de C5–T1 emergindo entre escalenos anterior e médio",
        "innervation": "Inervação segmentar motora e sensitiva do membro superior",
    },
}
