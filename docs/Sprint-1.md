# Sprint 1 — playable foundation

## Scope

- Independent repository; no legacy Vital fixed-topology or JUCE 6 code imported.
- One sine oscillator per voice; fixed 16-voice pool; same note retrigger replaces existing voice; prefer releasing voices then oldest voice when stealing. Linear attack/release, constant sustain, note velocity, level control.
- No graph, modular UI, patch cables, filter, effects, wavetable, modulation, pitch bend, sustain pedal, MPE, preset import or per-note CLAP extensions yet. Voice stealing is abrupt; parameter smoothing and sample-accurate host automation are future tasks.
- Core independent of JUCE, allocation-free render loop; MIDI events split the render at event offsets. No claim of SIMD or audio-rate patching yet.
- Stable initial host parameter IDs: gain, attack, release. APVTS saves parameter state, not an eventual modular patch schema.

## Verification gates

1. Portable engine test: silence, A4 pitch, finite output, release, velocity-zero note-off, MIDI channel isolation, voice stealing/headroom at 44.1/48/96 kHz.
2. Windows x64 Release build for standalone, VST3 and CLAP; CTest must pass and expected artifacts must exist. CI records build logs.
3. DAW tests are manual until a suitable host harness is established; follow README. Also test plugin rescans/project recall and transport stop. Do not label a successful compilation as host compatibility.
4. Next sprint: isolate selected Vital DSP primitives with source provenance and golden output tests. Build a minimal typed graph, stable node/port IDs, per-voice vs global domains and cycle policy with explicit delay. Keep audio-rate lanes separate from host automation. Design versioned patch format before growing the GUI.

Source audit lives next to this file unchanged; its dates and build suggestions describe Sprint 0, not this implementation.

Initial local verification: GCC 14.2.0, C++20, `-O2 -Wall -Wextra -Wpedantic -Werror`; all portable tests passed. CMake was not installed in the execution environment. Windows/DAW results require CI/host verification.
