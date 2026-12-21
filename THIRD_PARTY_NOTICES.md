# Third-party notices and source provenance

VitaMod's Sprint 1 code was independently authored. Sprint 2 includes selected Vital DSP primitives only. No upstream presets, fonts or artwork have been copied in. The historical audit links upstream evidence.

## Source references for future DSP work

- Vital, by Matt Tytel and contributors, copyright notices as recorded in respective source files, GPLv3 (some files GPLv3-or-later). [Upstream pinned tree](https://github.com/mtytel/vital/tree/636ca0ef517a4db087a6a08a6a8a5e704e21f836). Not linked or bundled in Sprint 1; selected scalar primitives imported in Sprint 2 (see below). Preserve all original copyright/license headers, document modifications and specific source paths/revisions before importing.
- Vitalium, adapted by DISTRHO contributors from Vital. [Pinned reference](https://github.com/DISTRHO/DISTRHO-Ports/tree/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium). Not linked or bundled. Retain all notices if importing later.
- No affiliation or endorsement implied. VitaMod is a working project name; no trademark clearance claimed.

## Build dependencies

| Component | Pinned source | License |
|---|---|---|
| JUCE 8.0.11 | [c352e2489000ffeb9e397051377d75eef2efe641](https://github.com/juce-framework/JUCE/tree/c352e2489000ffeb9e397051377d75eef2efe641) | Framework modules AGPLv3 option; other vendored components retain their respective licenses. See upstream LICENSE.md and file notices. |
| VST3 SDK 3.8.0 | JUCE bundled `modules/juce_audio_processors_headless/format_types/VST3_SDK` at above pin | MIT, Copyright (c) 2025 Steinberg Media Technologies GmbH |
| clap-juce-extensions | [cacbc07d54a86f35c2c4430ab37cdb57b6b746da](https://github.com/free-audio/clap-juce-extensions/tree/cacbc07d54a86f35c2c4430ab37cdb57b6b746da) | MIT, Copyright 2019–2020 Paul Walker |
| CLAP | [195b42a004144fab0b3cf95e9c067187d15365b7](https://github.com/free-audio/clap/tree/195b42a004144fab0b3cf95e9c067187d15365b7) | MIT, Copyright (c) 2021 Alexandre BIQUE |
| clap-helpers | [a380c978f429103e08afc1d17e9efbf3e3c96ee2](https://github.com/free-audio/clap-helpers/tree/a380c978f429103e08afc1d17e9efbf3e3c96ee2) | MIT, Copyright (c) 2021 Alexandre BIQUE |

Exact dependency notices in LICENSES are copied unmodified from the pinned repositories. The complete fetched upstream trees retain additional per-file and dependency licenses. Do not remove those files when redistributing source.

Project-owned code: GPL-3.0-or-later. JUCE is used under AGPL-3.0 (not commercial JUCE terms); GPLv3 section 13 permits combining the two licenses subject to each portion's terms and AGPL section 13 obligations as applicable. Distribute combined artifacts with complete corresponding source, build scripts, license notices and source access; do not describe the entire combined plugin as GPL-only. No commercial VST3 SDK terms are selected.

The CI artifacts are development snapshots, not signed releases. Before a public release, review the full transitive license inventory, build dependencies and Windows runtime redistribution terms. This is a practical licensing plan, not legal clearance.


## Sprint 2 source import

`src/engine/VitalPrimitives.h` retains the original Copyright 2013-2019 Matt Tytel and GPLv3-or-later header. Adapted in 2026 for standalone scalar C++ from:
- [futils.h](https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/futils.h#L300-L317): scalar quickSin and sin; used by the LFO.
- [poly_utils.h](https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/poly_utils.h#L138-L148): Catmull interpolation weights, adapted from SIMD matrix to scalar sample dot product; used by the wavetable reader.
- [one_pole_filter.h](https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/filters/one_pole_filter.h#L40-L73): tickBasic and computeCoefficient, scalar state and std::tan; used by the low-pass module.

The original SIMD types, filter models, full oscillator and wavetable creation pipeline are not imported. The scalar adapter is intentionally not represented as bit-identical. All other Sprint 2 source code and generated waveform frames are original.
