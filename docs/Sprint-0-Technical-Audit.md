# Sprint 0: Modular synthesizer technical source audit
**21 December 2026 | Decision draft | Windows x64, FL Studio, open source**

## Executive decision

**Proceed with an independent, GPLv3-derived project using Vital's DSP and selected infrastructure, with a new graph compiler and dynamic patch model.** Preserve provenance and useful commit history; do not make a GitHub fork merely to inherit a fixed topology. Vitalium is a reference for removing online dependencies and packaging, not a materially different DSP graph. VST3 first using an explicitly MIT-licensed SDK; CLAP as an early second wrapper. Both wrappers must share the same engine and state schema.

This is a static, read-only audit of public repository trees and targeted source files, not a completed build or legal clearance. The Windows build, numerical equivalence, plugin validation, actual DAW support for individual CLAP extensions, and complete dependency/asset licensing inventory are still gates. No repository was created, forked, pushed, or modified.

### Pinned evidence and proposed dependencies

| Component | Audited or proposed revision | Meaning |
|---|---|---|
| [Vital](https://github.com/mtytel/vital/commit/636ca0ef517a4db087a6a08a6a8a5e704e21f836) | `636ca0ef517a4db087a6a08a6a8a5e704e21f836`, 20 Apr 2022 | Public main HEAD returned by GitHub at audit. Projucer project declares 1.0.6. Source is not the latest commercial binary. |
| [DISTRHO-Ports / Vitalium](https://github.com/DISTRHO/DISTRHO-Ports/tree/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium) | `d3b62da2e83c69b0866af5bb2e29ac78dc8014cf`, 14 Sep 2025 | Port lives in larger repo. Its plugin metadata declares 1.0.6, not a 2025 DSP release. |
| Bundled Vital JUCE | 6.0.5 | Version in [juce_core.h, lines 31–39][juceold]. |
| [JUCE 8.0.11](https://github.com/juce-framework/JUCE/tree/c352e2489000ffeb9e397051377d75eef2efe641) | `c352e2489000ffeb9e397051377d75eef2efe641` | Proposed reproducibility pin, not a claim that it's latest. Bundled VST3 3.8.0 MIT license verified. |
| [CLAP JUCE Extensions](https://github.com/free-audio/clap-juce-extensions/tree/cacbc07d54a86f35c2c4430ab37cdb57b6b746da) | `cacbc07d54a86f35c2c4430ab37cdb57b6b746da` | Proposed integration pin; recursive submodules: CLAP `195b42a004144fab0b3cf95e9c067187d15365b7`, helpers `a380c978f429103e08afc1d17e9efbf3e3c96ee2`. Build compatibility with chosen JUCE remains to test. |

Source trees were retrieved through the GitHub read interface and relevant file contents inspected at the pinned refs. Direct git transport failed its TLS certificate check in the available environment; I did not disable certificate validation. I compared the actual returned source text for selected Vitalium files (identical when noted). No local Windows/MSVC environment or FL Studio instance was available.

## 1. What the code actually does

### 1.1 Complete signal path

```text
SynthPlugin::processBlock (JUCE host integration)
  └─ SynthBase::processMidi / processAudio / processModulationChanges
      └─ synth_engine::SoundEngine (namespace vital)
          ├─ SynthVoiceHandler / VoiceHandler (polyphonic)
          │   ├─ Fixed LFO, ENV, RAND & note expression sources
          │   ├─ ProducersModule (3 OscillatorModule + sampler)
          │   ├─ FiltersModule (2 FilterModule)
          │   └─ amplitude / voice sum / direct output
          ├─ ReorderableEffectChain (global serial FX)
          └─ sum direct output + FX → decimator → stereo encoder → volume → clamp
```

[Plugin processing, lines 129–175][plugin], [SynthBase modulation queue, lines 624–632][base], [SoundEngine construction, lines 45–137][engine], [voice construction][voice] are the main call chain. There is also a separate `src/synthesis/effects_engine/sound_engine.cpp`; do not confuse it with the synth engine.

`SynthPlugin::processBlock` reads tempo/transport, handles queued mod changes, splits host buffers into internal blocks no larger than `kMaxBufferSize`, and dispatches MIDI with block-relative offsets. This is worth preserving conceptually, not necessarily verbatim: wrapper API changes, oversized host blocks, sample offsets and time precision require tests.

### 1.2 Processor infrastructure: genuine reusable building blocks

- [processor.h, lines 30–116, 130–196][processor] defines Output-owned poly_float buffers, Inputs referencing Outputs, control-rate flags, oversampling and cloneable Processors. `processor.cpp` implements plug/unplug, additional inputs and output allocation.
- [processor_router.cpp, lines 66–92, 132–207, 313–378][router] maintains processing order, can insert/remove nodes, reorders dependencies, clones nodes into router instances, and handles feedback. It is not a blank slate. `SynthModule` extends the router; [synth_module.cpp, lines 25–188][module] offers named controls, summing modulation destinations and mono/polyphonic paths.
- The router is not a ready-made realtime user patch compiler. Its process path calls updateAllProcessors() on changes; clone construction, vector assignment, map insertion, erasure and buffer growth are present in related paths. The name addProcessorRealTime is not proof of allocation-free safety. Audit all transactions and move compilation and retirement off the callback.
- Existing direct pointers and shared module data are designed for a controlled topology and cloned voice groups. Do not retain references across graph generations without explicit lifetime ownership.

**Decision:** retain processor contracts, clone/SIMD patterns and algorithm implementations where testing supports reuse; introduce a new authoritative patch graph and execution-plan compiler. The existing router may remain inside an adapter as an internal fixed subgraph. Avoid a full replacement of algorithms before benchmarking.

### 1.3 Audio-rate modulation: confirmed in source

This is stronger than a marketing claim.

- [SoundEngine::connectModulation, lines 139–168][engine] selects mono/polyphonic destination from source scope, chooses audio-rate processing when source and destination permit it, enables the source and plugs the modulation processor. Disconnect logic, 174–199, manages reduction of source rate when connections are removed.
- [ModulationConnectionProcessor, lines 52–110, 112–243, 245–285][mcp] selects separate control/audio-rate code paths; the audio path iterates through sample buffers, applies amount, mapping curve, bipolar and stereo behavior. Inspect connection depth separately: several paths read amount from index zero, so audio-rate modulation-of-depth needs a new sample-resolution edge multiplier rather than assuming it already exists.
- [OscillatorModule::init, lines 43–96][oscmod] creates audio-rate-capable tune, transpose, amplitude and phase controls using named parameter factories. [SynthOscillator::setPhaseIncBufferSnap, lines 1295–1335][osc] actually reads `phase_buffer[i]`, tune and transpose per sample. This is our strongest first PM/FM reuse target.
- [FilterModule::init, lines 60–92][filter] enables audio-rate cutoff and wires it to filter models. Resonance/drive flags are not automatically equivalent. Test one actual algorithm, including cutoff units (MIDI-note scale) and stability near Nyquist.
- [SynthVoiceHandler::createModulators, lines 153–218][voice] registers LFOs, envelopes, note, velocity, MPE sources and others; oscillators are not universally exposed as generic modulation sources. Producer wiring uses bespoke warp destinations.

**Contract for our synth:** every graph node publishes typed outputs and supported inputs. Audio waveform outputs can feed PM, frequency, cutoff, amplitude, signal math and appropriate trigger converters; destinations explicitly declare sample-rate/control-rate capability and physical units. Do not silently downgrade an audio-rate edge. Use per-sample gain on suitable inputs, with explicit scale, polarity, rate and scope. Provide DC/offset/gain utility nodes. PM should be tracked in cycles/radians as specified for the adapter; frequency modulation in Hz is different from pitch modulation in semitones.

### 1.4 What makes Vital fixed, despite the internal graph?

| Current limitation | Source evidence | Refactor |
|---|---|---|
| 3 oscillators, 2 filters, 6 envelopes, 8 LFOs, 4 random LFOs, 4 macros, 64 modulation connections | [synth_constants.h, 25–37][constants] | Descriptor registry plus dynamic instance/edge collections; bounded resource limits independent of GUI. |
| Oscillators connected to two designated peers; sample and destination enum routing | [ProducersModule, 21–64, 69–131][producers] sets other oscillators' raw-output pointers and runs specialized dependency loop | Remove fixed-peer abstraction; wrap primitive oscillator inputs/outputs and compile edges. |
| Two filters and hardcoded serial/parallel modes | [FiltersModule, 30–107][filters] | Instantiate FilterModule/algorithm by type and route ports/mixers. |
| Fixed LFO, envelope, random and macro loops | [SynthVoiceHandler, 73–109, 153–218][voice] | Generalize factory construction, per-instance state and source registry. |
| Fixed FX types, order encoded in float | [ReorderableEffectChain, 66–138][fx] constructs effects and runs a serial loop | Graph-backed rack with duplicate types, named buses, sends, wet/dry, optional per-voice instances. |
| Fixed name/index-based controls | [synth_parameters.cpp, 536–590][params] expands known parameter groups; [SynthModule, 25–188][module] resolves names against static metadata | Stable type-local descriptors plus persistent instance/parameter IDs. |

Merely setting kNumOscillators to 128 would multiply UI and DSP state, keep inflexible routing, and make automation brittle. A module type is a descriptor and factory; a module instance has an immutable identity; a connection is an edge with a stable identity. Lists are UI views over the graph rather than DSP ordering.

## 2. Polyphony, SIMD, feedback and performance

### 2.1 Preserve voice-parallel SIMD

[poly_values.h, lines 23–59 and 437–450][simd] defines SSE2/NEON four-lane and optional AVX2 eight-lane vector storage. [VoiceHandler, lines 24–25 and 874–895][vh] defines the number of parallel stereo voices as half the SIMD width, clones a voice router per aggregate voice, and assigns lane masks; that means two stereo voices per SSE2 vector, four per AVX2 vector. VoiceRouter processing and accumulation (221–344) distinguish voice-local/accumulated/nonaccumulated outputs.

Suggested execution model:

1. Compile one voice graph into an immutable ordered plan plus feedback regions.
2. Instantiate processor state per SIMD aggregate, not a heap allocation per node per note event. Share immutable wavetable resources across groups, but mutable oscillator phases/envelopes remain local.
3. Use a distinct global graph after a voice sum, with global modulation broadcasts into the voice graph through declared bridges. Explicit reduction is required for voice → global; no implicit chosen-voice behavior.
4. Maintain masks and voice allocation, including note stealing, release, retrigger, legato, pitch and MPE. Preserve slot layout; do not repurpose one active stereo lane for an unrelated note mid-block without resetting its state.
5. Establish x64 SSE2 as the baseline. AVX2 is an optional separately validated dispatch/build target; avoid unsupported instruction crashes. Profile real FL Studio audio workload before adding threading or oversampling defaults.

### 2.2 Existing feedback is not Bazille-equivalent sample feedback

[ProcessorRouter::connect, 179–190][router] detects a cycle and inserts a **cr::Feedback** processor. [feedback.h, 48–69][fbh] stores one control value from the input (index 0), then restores it on the next router processing pass. That is control-rate feedback with processing-quantum dependence. The separate [audio Feedback implementation, 23–39][fbc] reads/writes a ring buffer around entire processing blocks. It is not a general one-sample feedback implementation; changing the processing quantum potentially changes the effective latency.

The new engine must have explicit feedback semantics:

- Analyze strongly connected components on the validated graph. A cyclic component needs at least one explicit delay; reject zero-delay algebraic loops with an understandable error.
- Acyclic components run blockwise, preserving SIMD across voices. For a one-sample delay in a cyclic region, process that region sample-by-sample or use a specifically verified feedback kernel; do not run the entire synth samplewise. On every step, expose previous delayed values before computing this step's state, then commit the delay state.
- Some processors assume blocks and cannot run in single-sample loops unchanged. Declare a feedback capability and reject incompatible nodes or require a documented block-delay mode with measured latency. Oversampling domain crossings need deliberate resampling and latency. Avoid zero-delay feedback across voice/global boundaries.
- Bound loop gain where appropriate, handle nonfinite data and denormals, and provide safe output gain. A safety clamp is not a substitute for testing stability or accurate feedback semantics.

**Test:** impulse through gain 0.5 and z^-1 should repeat with 1-sample spacing and the expected decay; same graph rendered in 16, 64, 256, 512 sample host blocks should agree within chosen floating-point tolerance. Repeated note-on resets and automation must not leak feedback state across voices.

### 2.3 Graph edits must be realtime-safe

UI thread edits → validate/compile plan + allocate nodes off the audio thread → publish immutable plan at audio block boundary → render using preallocated buffers → retire old plan/state off-thread. Compatible surviving nodes can transfer or retain state under an explicit protocol; crossfade where needed. No allocation, locks, I/O, arbitrary destruction or synchronous logging in the callback. Smooth parameter changes and rate conversions; avoid a costly full graph rebuild for every knob move. Test repeated edits while sustaining a note and instrument allocation/locking paths. Queue commands must be bounded and coalesced; reject overly complex patches visibly.

## 3. Vitalium comparison

Vitalium is found inside DISTRHO-Ports, `ports-juce6.0/vitalium`, not a canonical newer Vital synth. The audited snapshots of these three files matched their Vital counterparts byte for byte:

- [Vitalium processor_router.cpp][vr] versus [Vital router][router]
- [Vitalium synth engine][ve] versus [Vital synth engine][engine]
- [Vitalium synth_voice_handler.cpp][vv] versus [Vital voice handler][voice]

`source/common/synth_base.cpp` differs: offline/headless guards and host parameter notification changes were observed, e.g. startup call and old-value tracking for updates. [Source][vb]. The port declares its own product ID and version 1.0.6 in [JucePluginCharacteristics.h][vmeta]. [meson.build][vm] defines NO_AUTH=1, unity builds and GNU-style optimization flags; the parent [Meson project][vroot] has Windows and VST3 support but manages many ports and selects JUCE 6.0 for Vitalium (submodule commit 24b7e3b2b2c4713d53163b58aed8f79a605218e9). [fetch-upstream-code.sh][vfetch] contains an unfinished update path; do not assume ongoing automatic upstream sync. The author of the port describes removal of branding and online services in [the release announcement](https://kx.studio/News/?action=view&url=distrho-ports-2021-03-15-and-pawpaw-v11-releases).

**Recommendation:** study its offline/headless diffs and resource handling, but avoid the entire Linux/LV2-oriented multi-plugin build infrastructure for a single Windows-first synth. Verify the port's own licenses and any copied assets independently; a rebrand is not a blanket rights grant. Three matching files are strong evidence of architectural continuity, not proof that all sources match.

## 4. UI, sound assets and preset compatibility

### 4.1 UI audit and implementation mapping

| Current code | Proposed work |
|---|---|
| [SynthesisInterface, 36–77][ui] constructs fixed oscillator sections and positions two filter sections; FullInterface has per-oscillator wavetable-edit arrays and fixed bounds (391–511). | Build an original component layout with vertical generator Viewport and horizontal filter Viewport; bind rows to module IDs; create editors on demand. |
| [ModulationInterface, 25–108, 151–193][mui] builds three separate fixed tab selectors for envelope/LFO/RAND plus two groups of note sources. | Unified editable list and independently scrollable compact source navigator with filter, name and indicators. Hover should not scroll; click jumps to editor. |
| [Exact eight note sources, 25–38][mui] note, velocity, lift, note_in_octave, aftertouch, slide, stereo, random. | One fixed row over voice/glide controls: Note, Velocity, Lift, Oct Note, Pressure, Slide, Stereo, Random. Per-note Random is separate from instanced RAND generators. |
| [EffectsInterface, 136–199][eui] already uses viewport/container and a fixed effects list. | Keep useful viewport mechanics as reference; replace ordering/selection with graph-backed effect instances, duplicate types, serial/parallel lanes. |
| [ExtraModSection, 42, 68–72][extra] places fixed four macro slots; [macro knob component][macro] and modulation buttons provide interaction primitives. | Scrollable macro rows, stable automation slots and labels; don't renumber identities on reorder. |
| [ModulationManager][manager], [modulation_button.cpp][mbutton], [LfoSection][lfoUI], [FullInterface][full] | Use behavior and DSP data binding as reference; implement original styling and a cable overlay with hidden / hover / selected / all / audio-only, width and opacity. Track clipped/offscreen endpoints and offer jump targets. |

Keep familiar high-level rack ergonomics and rich graphical feedback, but use distinctive geometry, typography, colors, icons and visual assets rather than an indistinguishable duplicate. Scrollable sections independent of graph topology; cable overlay reads the same edge model as the modulation matrix. Keep one selected full-size editor optionally collapsible; navigator independently virtualizes long lists. OpenGL context lifecycle, resize/reparent, DPI scaling (100/150/200%), and UI/audio snapshots merit a separate Windows spike when JUCE changes.

### 4.2 Preset and LFO compatibility

[LoadSave::stateToJson, lines 94–150][save] serializes flat named settings, sample state, fixed modulation slots (source/destination and optional line mapping), wavetable and LFO arrays, names and synth version. Its migration logic handles prior fixed versions. [SynthPlugin, 189–206][plugin] uses that serializer for host state. [synth_constants.h, lines 52–58][constants] establishes .vital, .vitaltable, .vitallfo, WAV/FLAC and bank extensions.

High priority conversions:

- [LineGenerator::stateToJson/jsonToState, 112–162][line] stores num_points, point coordinates, powers, name, smooth. [LfoSection::loadFile, 431–440][lfoUI] parses shape JSON. Reuse parsing semantics and interpolation, validate array lengths, numeric bounds, point count, finite data, file size and malformed JSON before calling original code. Preserve loop, tempo, keytrack and retrigger behavior via module parameters.
- [WavetableCreator::stateToJson/jsonToState, 465–517][table] provides editable table/group serialization. Preserve compatible .vitaltable fixtures plus WAV import; reuse immutable wave data and standalone editor algorithm.
- Create versioned native modular preset with nodes (ID, type, scope, parameters, asset refs), edges (source node/port, destination node/port or parameter, gain/rate/polarity/delay), automation slot mapping, graph version and view state. Import Vital presets later by translating fixed oscillator/filter topology and effects ordering rather than impersonating Vital's plugin identity. Support user-authored fixtures first, not factory preset redistribution. Exact compatibility with later Vital 1.5/1.6 binaries is unverified.
- Stable host parameters: [SynthPlugin constructor 22–35][plugin] creates a fixed registered parameter set from Parameters; generated names will not work for arbitrary new nodes. Reserve a bounded number of host automation IDs (macros and assignable slots), persist mappings; deletion invalidates assignment rather than silently assigning someone else's automation. Do not hash mutable display labels. Freeze VST3/CLAP plugin IDs before sharing projects; use new IDs unrelated to upstream.

## 5. License and dependency audit

This is engineering due diligence, not a full legal opinion. Release only after inventory and review of all redistributed code, binaries and assets.

| Item | Observed / action |
|---|---|
| Vital | [README][readme] and [GPLv3 license][license] permit GPL reuse; preserve source notices, attribution, modification notices and corresponding source obligations. README explicitly prohibits use of Vital identity in distribution/marketing, calls out restrictions on its web services and free-version preset redistribution. Use original name, plugin IDs, artwork and presets. |
| Old VST3 SDK | Vital carries SDK under both `third_party/VST_SDK/VST3_SDK` and JUCE format_types/VST3_SDK. Their top-level [2018 license][vstold2] and [2019 license][vstold] describe proprietary or GPLv3 alternatives, not MIT; inspect embedded component notices. Old code is not retroactively MIT simply because 3.8 exists. |
| VST3 3.8 | [Steinberg developer portal](https://steinbergmedia.github.io/vst3_dev_portal/pages/VST%2B3%2BLicensing/VST3%2BLicense), [3.8 release notice](https://forums.steinberg.net/t/vst-3-8-0-sdk-released/1011988), [JUCE 8.0.11 changelog](https://github.com/juce-framework/JUCE/blob/8.0.11/CHANGE_LIST.md) and [bundled 2025 MIT license](https://github.com/juce-framework/JUCE/blob/8.0.11/modules/juce_audio_processors_headless/format_types/VST3_SDK/LICENSE.txt) confirm new SDK. Use explicitly MIT version, preserve notices, avoid trademark logo; no old proprietary agreement or contact is required for this MIT route. Do not ship VST2 SDK or attempt VST2 replacement. |
| JUCE | Source baseline is JUCE 6.0.5; old per-module license notices vary and bundled files require inventory. [JUCE 8.0.11 LICENSE.md](https://github.com/juce-framework/JUCE/blob/8.0.11/LICENSE.md) offers modules under AGPLv3 or commercial terms. Choose AGPLv3 for open-source use; [GPLv3 section 13](https://www.gnu.org/licenses/gpl-3.0.en.html#section13) permits combination with AGPLv3, with combined network-interaction obligations as applicable. Preserve each portion's license; do not label the complete JUCE-linked binary as GPL-only. No commercial JUCE license assumed. |
| CLAP and wrapper | [CLAP MIT license](https://github.com/free-audio/clap/blob/main/LICENSE); [clap-juce-extensions MIT license](https://github.com/free-audio/clap-juce-extensions/blob/main/LICENSE.md). Keep notices and pin recursive submodules. Unofficial wrapper; test at pinned versions; optional CLAP extensions not assumed working in every host. |
| Firebase, services | The checked-in Windows project references Firebase libraries plus authentication, flatbuffers and curl. [authentication.h, 19–29][auth] has NO_AUTH gating; remove authentication, remote update/store/download endpoints and account functionality, not just turn a flag on. Inspect full network code and generated resources. Do not connect test builds to Vital services or read/write its normal user settings; use isolated storage. |
| FFT and third party | Tree shows bundled JSON header, concurrentqueue, kissfft, fonts and other resources. Inspect each version/license, including [queue license][queue], [kissfft COPYING][kiss], [fonts license][fonts]. [FourierTransform][fft] supports IPP, JUCE FFT and other backends; build without IPP for first portable version and benchmark/compare normalized transforms. Do not redistribute unreviewed IPP, Firebase, SDK binaries, font or icon assets. |
| Presets/tunings | Create own Init, tested fixtures and factory presets. Inventory bundled tunings, fonts, graphics, wavetable data and generated BinaryData; independently licensed resources must have documented provenance. |

Plan: root LICENSE for Vital-derived GPLv3 source with appropriate file-level SPDX terms, separate license files for JUCE AGPLv3 and MIT dependencies, third-party notices and lock manifest, accessible corresponding source, dependency pins/build instructions, changelog of modifications. For distribution, review all artifacts and licenses (including Windows runtimes and hosting SDKs). Do not contact Steinberg for the MIT SDK.

## 6. Windows build plan (concrete, unexecuted)

### 6.1 Install prerequisites on the user's Windows machine

- Git for Windows: https://git-scm.com/download/win
- Visual Studio Community: https://visualstudio.microsoft.com/vs/community/ ; Desktop development with C++, MSVC v143 (VS 2022) or compatible modern toolchain, Windows 10/11 SDK, C++ CMake tools. Optional v141 only if reproducing unmodified legacy projects.
- CMake 3.22+ (CLAP extensions require at least 3.21; use a pinned current installed version) https://cmake.org/download/ . VS Code optional.
- FL Studio 64-bit, updated to a release that supports both VST3 and CLAP. Keep official Vital installation untouched; test in a disposable FL project. No Steinberg account needed. Record OS, CPU, VS/MSBuild/CMake versions, FL Studio version, audio driver, sample rate and buffer setting.

Open **Developer PowerShell for VS 2022** and confirm:
```powershell
git --version
cmake --version
msbuild -version
cl
```
If using a different VS version, select the matching CMake generator. Tools must be installed locally; none were installed as part of this audit.

### 6.2 Legacy source baseline: inspect before attempting any execution

The upstream tree has no top-level CMakeLists.txt. [plugin/vital.jucer, lines 3–17][jucer] declares Vial 1.0.6, C++14, VST/VST3/AU/standalone. [plugin/builds/vs17/Vial.sln, 4–42][sln] contains x64 Debug and Release. [Vial_SharedCode.vcxproj, 68–80, 109–121][shared] uses v141-era config, Firebase includes, REQUIRE_AUTH, INTEL_IPP, SSE2, and legacy VST2 paths. [Vial_VST3.vcxproj, 25–35, 47–55, 96–107, 149–160][vstproj] uses v141, links Firebase and auto-copies artifacts into Common Files. Windows Firebase libraries are present in the tree; their presence does not establish a successful toolchain or permissible redistribution. `standalone/builds/vs19` and `tests/builds/vs19` also exist; [tests/synthesis_tests.cpp][tests] enumerates many DSP tests.

After approval, obtain **local reference copy**, do not publish or fork:
```powershell
git clone https://github.com/mtytel/vital.git vital-reference
Set-Location vital-reference
git checkout --detach 636ca0ef517a4db087a6a08a6a8a5e704e21f836
git rev-parse HEAD
Get-ChildItem plugin\builds\vs17
Select-String -Path plugin\builds\vs17\*.vcxproj -Pattern 'PlatformToolset|REQUIRE_AUTH|INTEL_IPP|firebase|PostBuildEvent'
```
Reference compile command (only after disabling online code, avoiding copying to installed plug-in paths, and resolving project flags in a later approved scratch working copy):
```powershell
msbuild plugin\builds\vs17\Vial_StandalonePlugin.vcxproj /t:Build /p:Configuration=Release /p:Platform=x64 /p:SolutionDir="$PWD\plugin\builds\vs17\" /m /bl:baseline.binlog
```
This command targets the actual project path and configuration, **not** a guaranteed clean build. Direct project builds may require separately building Vial_SharedCode first; the solution defines dependencies. Do not execute legacy service-enabled binaries. VST3 auto-copy hooks must be disabled before plugin development builds. We will not release this baseline; its name, dependencies and legacy SDK intentionally differ from our product.

Known preparation tasks before a real build:
1. Use NO_AUTH=1, remove REQUIRE_AUTH and Firebase include/link dependencies; audit and remove all online/update/store UI and URLs across code including generated resources. Isolate directories/IDs and use original Init data.
2. Disable VST2 formats/compat replacement, unused platform wrappers and auto-install steps. Set INTEL_IPP=0 and validate alternate JUCE FFT path against reference fixtures. Retarget C++ toolchain if needed; don't spend weeks upgrading legacy Projucer before a DSP proof.
3. Build focused standalone/offline or console test harness first. Reuse existing unit tests (`tests/builds/vs19/VitalTests.sln` exists) and record failures. [tests/main.cpp][testmain] selects non-graphical tests if any extra argument is present; verify test executable and arguments locally.
4. Generate deterministic reference WAV or in-memory float output for a few controlled waveforms, PM and filters, using fixed seeds, note events and sample rates; capture CPU. A baseline can be private reference, not a distributable product.

### 6.3 Modern target: CMake and JUCE 8.0.11, VST3 + CLAP

After repository authorization, create a **small independent build shell**. Pin source revisions above, JUCE module licenses and dependency hashes in a manifest; C++17 or C++20 as demanded by pinned dependencies, start C++17. Separate DSP library from JUCE wrapper/GUI target, and compile core tests without needing plugin host.

Suggested layout:
```text
docs/               audit, specification, ADRs, build notes
third_party/        pinned Vital-derived sources/adapters, JUCE, CLAP extensions
src/engine/         PatchModel, ModuleRegistry, GraphCompiler, RealtimePlan
src/modules/        oscillator/filter/LFO/ENV DSP adapters + utility modules
src/plugin/         JUCE processor, VST3/CLAP wrapper, stable automation/state
src/ui/             original racks, navigator, cables, editors
tests/              DSP golden tests, graph/feedback tests, state, integration
CMakeLists.txt      explicit sources, build targets and options
```
JUCE 8 removes/deprecates some APIs used by old Vital: in particular legacy playhead position handling, plugin parameter registration/bridges, and OpenGL interface/resource setup are compatibility checks. Use JUCE's modern API, not a wholesale replacement of vendor folders inside generated projects. Keep DSP tests independent from wrapper migration. VST3 3.8 is already bundled in pinned JUCE 8.0.11; do not mix it with older duplicate headers.

**Proposed** CMake skeleton (not an existing file or tested implementation; target placeholder `ModularSynth`, replace IDs and paths deliberately later):
```cmake
cmake_minimum_required(VERSION 3.22)
project(ModularSynth VERSION 0.1.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
add_subdirectory(third_party/JUCE)
add_subdirectory(third_party/clap-juce-extensions EXCLUDE_FROM_ALL)
juce_add_plugin(ModularSynth
    COMPANY_NAME "Project team"
    BUNDLE_ID "org.example.modularsynth"
    PLUGIN_MANUFACTURER_CODE MdsT
    PLUGIN_CODE Mds1
    FORMATS VST3 Standalone
    PRODUCT_NAME "Modular Synth Dev"
    IS_SYNTH TRUE NEEDS_MIDI_INPUT TRUE
    COPY_PLUGIN_AFTER_BUILD FALSE)
target_sources(ModularSynth PRIVATE src/plugin/PluginProcessor.cpp)
# Add explicit licensed engine target sources and relevant JUCE modules.
target_link_libraries(ModularSynth PRIVATE
    juce::juce_audio_utils juce::juce_dsp)
target_compile_definitions(ModularSynth PRIVATE
    JUCE_VST3_CAN_REPLACE_VST2=0 JUCE_USE_CURL=0
    JUCE_WEB_BROWSER=0 NO_AUTH=1 INTEL_IPP=0)
clap_juce_extensions_plugin(TARGET ModularSynth
    CLAP_ID "org.example.modularsynth"
    CLAP_FEATURES instrument synthesizer)
```
The [CLAP extensions README][cje] documents CMake integration, recursive submodules and the `_CLAP` target. It also notes sample-accurate event resolution defaults to off; test and opt in deliberately rather than confusing host automation rate with our internal audio-rate modulation. Optional host per-note expressions/poly modulation, thread pool and other features should be tested independently in FL Studio. Internal patching must work identically in both wrappers.

Once the approved project exists:
```powershell
git submodule update --init --recursive
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release --target ModularSynth_Standalone
cmake --build build --config Release --target ModularSynth_VST3
cmake --build build --config Release --target ModularSynth_CLAP
ctest --test-dir build -C Release --output-on-failure
Get-ChildItem build -Recurse -Include *.vst3,*.clap,*.exe
```
Commands depend on the future actual target names and CTest configuration. No assertion that these targets exist now. Pin CI's Windows runner/compiler, CMake and dependency checkout; run Debug and Release, archive test logs and artifacts with checksums.

### 6.4 First FL Studio smoke test

Close FL Studio before replacing an installed development build. Install only the new uniquely identified build; copy the entire VST3 bundle (not only the inner module) or .clap file as produced into the paths below, using normal Windows elevation if required. Official [Image-Line install locations](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/basics_externalplugins.htm):

- VST3: `C:\Program Files\Common Files\VST3\`
- CLAP: `C:\Program Files\Common Files\CLAP\`

Open FL Studio → Options → Manage plugins → enable verify/scan and Find installed plugins. Add as generator, play MIDI/chords from Piano Roll, confirm stereo output and finite levels, transport/tempo changes, note-off, release/steal, parameter automation and GUI open/close/resize. Save a disposable FLP, close/reopen and verify same patch, parameter automation and audible result. Check 44.1/48/96 kHz and varying buffers (e.g. 64, 128, 256, 512); record CPU/underruns. Don't use identical plugin IDs between original Vital and our synth.

Validation:
```powershell
pluginval.exe validate --strictness-level 5 "C:\path\to\Modular Synth Dev.vst3"
clap-validator.exe validate "C:\path\to\modular-synth.clap"
```
See [pluginval usage](https://github.com/Tracktion/pluginval/blob/develop/README.md) and [CLAP validator usage](https://github.com/free-audio/clap-validator/). Run higher strictness as development proceeds and log actual results. Passing validators is not equivalent to passing FL Studio tests.

## 7. Repository decision and staged implementation

| Strategy | Tradeoff | Judgment |
|---|---|---|
| Direct GitHub fork of Vital | Easy attribution/history; contains original build, fixed host IDs/account resources and fixed topology. Mixing engine/rack changes and toolchain modernization causes hard debugging. | Good as private reference branch, not recommended product organization. |
| Vitalium fork | Already addresses some offline/packaging concerns; identical three core DSP files inspected; larger Meson multi-port build and legacy JUCE. | Reference only. Borrow reviewed changes selectively with provenance. |
| Independent derived repo with new patch graph | Preserves valuable upstream code and history where applicable; separates DSP, graph, UI, wrappers; discipline needed to record derivation and equivalence. | **Recommended.** |
| New engine with no Vital code | Maximum design control, but recreates years of oscillator, filter, FFT, effects and voice optimization. | Only if adapters fail or license direction changes. |

The independent repo can preserve upstream history with an imported reference branch or a documented source subtree from the exact commit, retaining original author notices and attribution. Do not duplicate unrelated binary SDKs/assets by default; keep only audited files. New code should be intentionally GPLv3-derived where appropriate. Adopt an architecture decision record (ADR) explaining graph strategy after initial measurements. A GitHub fork relationship is not a licensing prerequisite.

### Proposed sprint backlog (next approved steps)

| Order | Work item | Exit evidence |
|---|---|---|
| 0A | User authorizes repository and project name/temporary identity; establish upstream references, license inventory, build tool versions. | Commit pins, no service endpoints, no copying prohibited assets, build/readme. |
| 0B | Baseline offline DSP/standalone and regression harness. | Recorded actual build, existing tests, deterministic PCM references and CPU numbers. |
| 0C | Minimal modern CMake JUCE synth shell, MIT VST3 3.8 + CLAP wrapper. | Both x64 artifacts compile, pluginval/clap-validator basic tests, FL Studio scan/play/recall. |
| 1A | Graph spike with standalone low-level oscillator adapter, independent parameter descriptors, one filter, gain, two modulators. | A→B phase, A→filter cutoff sample-buffer traces; three oscillator instances, dynamic add/delete outside callback; saved graph reload. |
| 1B | Add voice SIMD groups and explicit delay feedback kernels; graph plans swapped safely. | Four-note chords, release/reset/steal, variable-quantum 1-sample feedback test, allocation/locking checks; performance baseline. |
| 2 | Build original racks, navigator, cable overlay and eight-source row. | 5+ generators/filters/modulators navigate independently; assignments linked across matrix/routes; stable automation, save/reload. |
| 3 | Effects racks, multiple scope buses, file imports, modal resonator and utilities. | Distortion→filter vs filter→distortion, parallel sends, modal excitation tests; LFO/table fixtures round-trip. |

### Specific routing proof-of-concept

**A — sine wavetable → B phase (audio-rate), B audio → filter → VCA → output; LFO → filter cutoff; envelope → VCA.** Next, add oscillator C at runtime, route C to cutoff or B amplitude; then remove any oscillator with the affected routes visibly invalidated. Test PM sidebands against reference, prove modulation runs inside a sample buffer, explicitly insert a 1-sample delay for filter/oscillator feedback, then save and restore stable IDs. Include self-mod, fan-in/fan-out, depth modulation, rate/port/scope errors, graph cycles and file corruption tests.

Proposed acceptance: no nonfinite output, deterministic fixed-seed rendering, no callback allocations/locks, graph update tests with active notes, controls and state round-trip, measured CPU against upstream test fixtures. CPU threshold should be defined after baseline measurements rather than inventing a budget now. Capture high-polyphony performance and UI activity separately; cross-platform and DAW-specific extensions are later work.

**Decision gate:** if using standalone DSP primitives requires invasive changes to voice state or fails numerical/performance comparisons, pause and evaluate adaptation of the current router as a bounded internal subgraph. The final choice is contingent on successful 0B/1A. We should not lock ourselves into an engine design without running audio.

## Source index (immutable upstream links)

The inline source links point to the exact inspected revisions. External docs are linked where used. No repository changes were made.

[readme]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/README.md
[license]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/LICENSE
[constants]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/synth_constants.h#L25-L58
[processor]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/processor.h
[router]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/processor_router.cpp
[fbh]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/feedback.h#L45-L70
[fbc]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/feedback.cpp#L23-L39
[module]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/synth_module.cpp
[engine]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/synth_engine/sound_engine.cpp
[voice]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/synth_voice_handler.cpp
[vh]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/voice_handler.cpp
[simd]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/framework/poly_values.h
[mcp]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/modulation_connection_processor.cpp
[oscmod]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/oscillator_module.cpp
[osc]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/producers/synth_oscillator.cpp#L1295-L1335
[filter]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/filter_module.cpp
[filters]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/filters_module.cpp
[producers]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/producers_module.cpp
[fx]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/synthesis/modules/reorderable_effect_chain.cpp
[params]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/synth_parameters.cpp#L536-L590
[base]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/synth_base.cpp
[plugin]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/plugin/synth_plugin.cpp
[save]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/load_save.cpp
[line]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/line_generator.cpp#L112-L162
[table]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/wavetable/wavetable_creator.cpp#L465-L517
[ui]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/synthesis_interface.cpp
[mui]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/modulation_interface.cpp
[full]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/full_interface.cpp
[eui]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/effects_interface.cpp
[extra]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/extra_mod_section.cpp
[macro]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/macro_knob_section.cpp
[manager]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/modulation_manager.cpp
[mbutton]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_components/modulation_button.cpp
[lfoUI]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/interface/editor_sections/lfo_section.cpp
[auth]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/authentication.h
[fft]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/src/common/fourier_transform.h
[tests]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/tests/synthesis_tests.cpp
[testmain]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/tests/main.cpp
[juceold]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/third_party/JUCE/modules/juce_core/juce_core.h#L31-L39
[vstold]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/third_party/JUCE/modules/juce_audio_processors/format_types/VST3_SDK/LICENSE.txt
[vstold2]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/third_party/VST_SDK/VST3_SDK/LICENSE.txt
[queue]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/third_party/concurrentqueue/LICENSE.md
[kiss]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/third_party/kissfft/COPYING
[fonts]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/fonts/LICENSE
[jucer]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/plugin/vital.jucer
[sln]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/plugin/builds/vs17/Vial.sln
[shared]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/plugin/builds/vs17/Vial_SharedCode.vcxproj
[vstproj]: https://github.com/mtytel/vital/blob/636ca0ef517a4db087a6a08a6a8a5e704e21f836/plugin/builds/vs17/Vial_VST3.vcxproj
[vr]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/source/synthesis/framework/processor_router.cpp
[ve]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/source/synthesis/synth_engine/sound_engine.cpp
[vv]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/source/synthesis/modules/synth_voice_handler.cpp
[vb]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/source/common/synth_base.cpp
[vmeta]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/JucePluginCharacteristics.h
[vm]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/meson.build
[vroot]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/meson.build
[vfetch]: https://github.com/DISTRHO/DISTRHO-Ports/blob/d3b62da2e83c69b0866af5bb2e29ac78dc8014cf/ports-juce6.0/vitalium/fetch-upstream-code.sh
[cje]: https://github.com/free-audio/clap-juce-extensions/blob/cacbc07d54a86f35c2c4430ab37cdb57b6b746da/README.md
