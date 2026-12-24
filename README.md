# VitaMod

VitaMod is a polyphonic modular synthesizer for Windows x64. The current instrument uses the pinned Vital 1.0.6 source in `vital-fork/` and builds as a standalone application and VST3.

[Development roadmap](ROADMAP.md) · [Engine architecture and Vital preset import plan](ARCHITECTURE.md)

## Current Windows build

1. Open [VitaMod fork offline Windows builds](https://github.com/ANVF-Postal/VitaMod/actions/workflows/vital-fork-windows.yml) and choose a successful run for your branch.
2. Download and extract `VitaMod-Fork-Windows-x64` for standalone or `VitaMod-Fork-VST3-Windows-x64` for the plugin. The matching source archive is `VitaMod-Fork-corresponding-source`.
3. Follow the [build notes and smoke tests](docs/Vital-fork-first-build.md).

For development, edit the modular sources in `tools/modular/` and the source transformations in `tools/vitafork/` and `tools/prepare-vitafork.py`. Generate a fresh build tree with `python tools/prepare-vitafork.py vital-fork fork-build-source`. The [Windows workflow](.github/workflows/vital-fork-windows.yml) contains the exact build and test commands. Keep the pinned source intact.

### Source preparation

The entry script applies the initial edits and calls the feature modules in order. Routing, filters, control sources, the rack, oscillator feedback and warp each have a module under `tools/vitafork/`. Some edits rely on text inserted earlier, so preserve the call order and keep the anchor checks. New reusable C++ code belongs under `tools/modular/`.

For a refactor, compare the contents of the corresponding source archives from both revisions, ignoring ZIP timestamps. Run the standalone rack tests and build the VST3 before merging.

## Earlier Graph Lab prototype

The following CMake instructions and CLAP target apply to the earlier prototype.

Open-source polyphonic modular synthesizer project for Windows x64, with VST3 and CLAP targets and a standalone instrument. Inspired by flexible patching workflows; not affiliated with Vital, Vitalium, u-he, or Image-Line.

**Sprint 2 / 0.2.0 — Graph Lab:** a development candidate with 16 voices, up to 32 dynamic modules and 96 connections, original band-limited wavetable frames, Vital-derived scalar DSP primitives, sample-rate routing, explicit delayed feedback, ADSR/LFO/random, macros, one-pole filter, VCA and versioned patches. A preliminary routing editor and onscreen keyboard replace the generic editor. This is not the final visual design or full Vital oscillator port.
 
See [Sprint 2 architecture and consolidated testing checklist](docs/Sprint-2.md).

### Build Graph Lab on Windows x64

Install Git, CMake 3.22 or newer and Visual Studio 2022 (Desktop development with C++, MSVC v143 and Windows SDK). Run from a PowerShell terminal with Git available:

```powershell
git clone https://github.com/ANVF-Postal/VitaMod.git
cd VitaMod
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release --target vitamod_engine_tests VitaMod_Standalone VitaMod_VST3 VitaMod_CLAP
ctest --test-dir build -C Release --output-on-failure
Get-ChildItem build/VitaMod_artefacts/Release -Recurse
```

CMake fetches exact dependency revisions, including recursive CLAP submodules. Internet access is needed for the initial configure. The VST3 SDK is bundled by JUCE 8.0.11 (MIT VST3 SDK 3.8.0), not downloaded separately. Disable CLAP with `-DVITAMOD_BUILD_CLAP=OFF` if isolating a wrapper failure.

Core-only (no JUCE, CLAP or network needed; requires CMake and a C++20 compiler):

```powershell
cmake -S . -B build-core -DVITAMOD_BUILD_PLUGIN=OFF
cmake --build build-core --config Release
ctest --test-dir build-core -C Release --output-on-failure
```

Expected outputs (verify actual build artifacts):
- `build/VitaMod_artefacts/Release/VST3/VitaMod.vst3` (copy the whole bundle)
- `build/VitaMod_artefacts/Release/CLAP/VitaMod.clap`
- `build/VitaMod_artefacts/Release/Standalone/VitaMod.exe`

### FL Studio smoke test (not yet verified)

1. Run the standalone first, choose an audio device and MIDI input, play notes.
2. Copy the complete VST3 bundle to `C:\Program Files\Common Files\VST3`.
3. If testing CLAP, copy the CLAP file to `C:\Program Files\Common Files\CLAP`. Host version must support CLAP.
4. In FL Studio, open Options > Manage plugins, run Find installed plugins, then load VitaMod as an instrument. Check scan errors, both formats, note-on/off, chords, attack/release, save and reopen the project, and render audio. Record FL version, Windows version, audio device, sample rate, buffer size and exact Git SHA.
5. Start with modest monitoring level, especially when experimenting with feedback.

## Project decisions and licensing

- [Sprint 0 technical audit](docs/Sprint-0-Technical-Audit.md) (historical read-only assessment).
- [Sprint 1 scope and verification](docs/Sprint-1.md).
- [Dependency pins](cmake/Dependencies.cmake) and [third-party notices](THIRD_PARTY_NOTICES.md).
- Project-owned source is GPL-3.0-or-later; JUCE modules are used under AGPLv3, with combined GPL/AGPL obligations under GPLv3 section 13. See [LICENSE](LICENSE), [AGPLv3](LICENSES/AGPL-3.0.txt) and upstream terms. No proprietary JUCE or VST3 SDK license is assumed.

Do not rebrand or redistribute Vital presets, artwork, trademarks or online service access. Imported scalar DSP snippets retain their specific upstream notices and provenance; later imports must do the same.
