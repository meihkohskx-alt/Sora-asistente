# Componentes de terceros

La [licencia sin venta de Sora](LICENSE) cubre únicamente el material propio sujeto a los derechos de quienes la conceden. Los componentes de terceros conservan sus permisos originales, incluso cuando estos permiten el uso comercial. Las credenciales de los proyectos de origen no se incluyen.

## Movimiento opcional

La integración opcional utiliza el productor y los pesos originales de [OpenANI-1 de OpenANImates](https://github.com/howdeploy/OpenANImates/tree/main/models/openani-1) con [licencia Apache 2.0](https://github.com/howdeploy/OpenANImates/blob/main/models/openani-1/LICENSE). El código se incluye con [LICENSE](recursos/openani/LICENSE) y [NOTICE](recursos/openani/NOTICE). Los pesos provienen de [howdeploy/OpenANI-1](https://huggingface.co/howdeploy/OpenANI-1/tree/8e2d10e43d4991cb364c48a1cedb2f8d77518f3b).

## NOTICE original

OpenANI-1
Copyright (c) 2026 OpenANImates contributors

This model and inference code are part of the OpenANI-1 and OpenANImates projects.

Under Section 4(d) of the Apache License, Version 2.0, any derivative work,
fine-tuned or distilled model, redistribution, or application incorporating
OpenANI-1 weights or code MUST retain this NOTICE and clearly attribute the
original OpenANI-1 weights and the OpenANImates project.


## Aportes de otros asistentes

El [registro de procedencia](aportes/ORIGEN.md) identifica las fuentes y modificaciones por módulo.

- [Jarvis](aportes/LICENSE-jarvis), © 2017 Sukeesh. MIT.
- [Atlas](aportes/LICENSE-atlas), © 2026 Sharith Javier Manjarrez Pacheco. MIT.
- [Hermes Agent](aportes/LICENSE-hermes), © 2025 Nous Research. MIT.
- [NOVA](aportes/LICENSE-nova), © 2026 Nova Personal Assistant. MIT.
- [Lucy](aportes/LICENSE-lucy), © 2026 Marcos Romo Poveda. Apache 2.0.
- Antecedente excluido de la distribución. [Jarvis- de larry1sf](https://github.com/larry1sf/Jarvis-/blob/d080277aed6f8684b235864544a3e9638944f69a/readme.md), basado en [MARK XXXIX-OR de FatihMakes](https://github.com/FatihMakes/Mark-XXXIX-OR). La adaptación anterior de vuelos y archivos, `aportes/jarvis_nc.py`, se identificó como [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Su uso comercial no está autorizado por esa licencia.

### Planificación, memoria e investigación

Las [adaptaciones adicionales y sus revisiones](aportes/ORIGEN.md#segunda-integración-de-los-seis-repositorios) incluyen fragmentos de Atlas, Hermes y NOVA bajo MIT, consultas de Jarvis bajo MIT y la adaptación de los criterios de Lucy bajo Apache 2.0. La distribución usa las operaciones de archivo de `modulo_archivos.py` y la generación local de enlaces de `modulo_aportes.py`.

## Dependencias y recursos

- El [registro de paquetes del visor](visor/package-lock.json) especifica las licencias de las dependencias de Node. No se incluye `node_modules`. Los paquetes Python se instalan por separado a partir de los archivos de requisitos.
- [Silero y Vosk](docs/voz.md) se obtienen por separado. Conserva las licencias entregadas con cada modelo. Los pesos de OpenANI se descargan aparte.

## Avatar y movimiento

Sora Atlas 0.7.9e incorpora una adaptación de [Dark Armored Queen – PNG to STL](https://sketchfab.com/3d-models/dark-armored-queen-png-to-stl-snapshapy-518dbdf95831479cb96a2c167674dcb7) de Rohan Ortega (Snapshapy), bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se adaptaron los botines, se usaron secciones del rostro y torso como guía y se adaptaron vestuario, peinado, materiales y esqueleto. Los permisos sobre la base se conservan íntegros.

La copia de `assets/Sora.vrm` incorpora permisos de avatar para todos, modificación y redistribución con crédito bajo la [licencia VRM 1.0](https://vrm.dev/licenses/1.0/). El modelo adaptado conserva el uso personal sin fines comerciales y las demás condiciones de sus metadatos. Conserva estos créditos y señala los cambios que realices.

La [licencia de Sora](LICENSE) cubre los PNG propios, las capturas y los 40 gestos VRMA incluidos. Ocho son los gestos originales de Sora y 32 son movimientos creados para esta edición. Los paquetes externos de animación quedan fuera. Revisa sus permisos antes de distribuir archivos adicionales.

- Krita Agent Bridge y el servidor de Krita se distribuyen con su [licencia MIT](recursos/krita/LICENSE).
