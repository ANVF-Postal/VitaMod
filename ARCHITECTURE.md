# VitaMod engine architecture

[Roadmap](ROADMAP.md) · [Build and test notes](docs/Vital-fork-first-build.md)

## Historical baseline at v1.18.3

The Windows build derives from the pinned Vital 1.0.6 snapshot. The preparation script applies checked edits to a separate source tree. The earlier Graph Lab prototype has a different engine.

- [PatchGraph](tools/modular/modular_patch_graph.h) owns authored modules, ports, cables, instance IDs and graph edit history. Rack order and physical host bindings serve different purposes.
- [AudioPlan](tools/modular/modular_audio_plan.h) resolves bindings to eight oscillators, one sampler and four filters. Four signed inputs share each supported modulation target. Packed destination fields, fixed arrays and 16-bit dependency masks encode these limits.
- [VoicePatchRouter](tools/modular/voice_patch_router.h) combines plan dependencies with native FM/RM dependencies. It schedules active processors per voice batch. Zero-depth inputs contribute no runtime dependency. Unresolved cycles and downstream dependents are silenced. Graph-free presets retain native routing.
- Oscillator pitch, phase and level self-feedback use bounded previous-sample output per voice. The two warp amounts currently accept external modulation only. Wave processing can update per internal sample. Spectral processing follows the existing block and wavetable refresh path.

## Phase 1 baseline (1.19.0)

Both warp amounts accept their own oscillator OUT. Wave uses the preceding internal post-level sample. Spectral uses the last post-level sample of the previous internal render block, masked on voice reset. Its audible response depends on the existing table refresh and crossfade. Dormant modes retain cables but skip runtime dependencies. A real FM/RM feedback cycle still mutes affected nodes until the cycle clears. Mode selectors remain unpatchable.

## Phase 2 candidate (1.21.0)

Enable patch mode for a shared budget of **24 oscillators and filters in any combination**, plus the sampler. A patch can use 24 oscillators, 24 filters, or a mixture such as 19 oscillators and five filters. Inactive modules still occupy space until removed. The picker reports a full rack. Compilation rejects an over-budget graph before publication.

[Voice capacity](tools/modular/voice_capacity.h) keeps the VST3 parameter list separate from this budget. Reordering keeps each saved module ID attached to its existing control binding. Reusing a public binding also reuses its automation lane.

| Controls | DAW access |
| --- | --- |
| OSC 1–12 and Filter 1–6 | Existing VST3 parameters |
| OSC 13–24 and Filter 7–24 | Internal preset data. Route an automated macro to the target for host control. |

All slots support preset recall and internal modulation. Rack order uses typed entries such as `o9`, `s` and `f5`. Older racks still interpret `9` as the sampler and `A` through `D` as the first four filters. Save copies of older presets before experimenting.

### Editor allocation

[Panel factories](tools/vitafork/dynamic_rack.py) keep OSC 1 and the first two filters available for layout and legacy routing. Other oscillator, advanced and filter panels are created on first use, including when a preset restores a sparse high-numbered binding. Wavetable editors are created on first edit or import. The panel registry retains visited controls until the plugin editor closes so modulation listeners and drag targets stay valid. The graphics thread initializes newly added OpenGL components under the editor lock before drawing them.

### Routing and limits

Each source has a 32-bit destination mask. Dependencies use 64-bit masks across 49 possible voice bindings. A target accepts four signed modulation inputs. Graph compilation prepares the fixed dependencies once. During rendering the router adds mode-dependent warp and native FM/RM dependencies and skips clearing absent filter inputs. The plan is 7,832 bytes on Windows x64 with an 8 KiB compile-time guard.

### Processor lifetime in patch mode

The [instance exchange](tools/modular/instance_exchange.h) publishes the routing plan and its processor table together. The [integration code](tools/vitafork/instances.py) uses Vital’s ports, host controls and processing order. Each authored oscillator owns a DSP core per SIMD voice group. Each authored filter prepares all eight models per group so a model switch can happen during playback. The sampler and native control sources stay on the original path.

An edit prepares new state synchronously on the caller that submits the graph. The UI performs this work during editing. There is no background build queue. The audio callback consumes a prepared table at a block boundary and uses a permanent voice group index, independent of note order. It does no reference counting for the exchange. The editor timer collects retired tables. With the editor closed, the next publish or engine teardown also reclaims them.

| Event | Processor state |
| --- | --- |
| Cable edit, depth change or reorder | Reuse each matching module ID and binding |
| Remove and re-add on the same binding | Start fresh, even when no audio block separates the edits |
| Load a preset with overlapping IDs | Build fresh instances for the incoming graph |
| Preparation failure | Keep the last published graph and DSP table |

There are three table slots. A rapid sequence of different full graphs can temporarily retain a rendering generation, a pending generation and one under construction. Unchanged instances are shared. The legacy engine retains its original 12 oscillator cores per voice group. OSC 13–24 have lightweight routing ports in the legacy path, so only graph instances allocate their per-group spectral arrays. Filters 3–24 likewise skip per-group legacy comb delay buffers. Templates, controls, wavetables and previously visited panels still use memory for empty slots. A large patch may consume more memory than v1.20.0. Closing the editor can defer reclamation. The current resource budget limits instance counts, without measuring available RAM or enforcing a CPU threshold.

Run the portable [stress test](tools/tests/instance_stress.cpp) from the repository root with a C++17 compiler.

```sh
g++ -std=c++17 -O2 -pthread -Itools/modular tools/tests/instance_stress.cpp -o instance_stress
./instance_stress
g++ -std=c++17 -Itools/modular tools/tests/voice_bindings.cpp -o voice_bindings
./voice_bindings
```

### Phase 2 manual checks

For a single end-to-end check, open a copy of an older project with automation, enable patching, and build a mix beyond the previous split, such as 17 oscillators and seven filters. Route OSC 17 through Filter 7, modulate its phase, and hold a chord while reordering and replacing a module. Open its wavetable editor. Save and reopen. Compare the sound, layout, routing and existing automation. Try the same patch in standalone and VST3.

The automated tests cover graph validation, processor ownership, DSP and component registration. They cannot assess GPU rendering, audible glitches or DAW automation recall. Measure peak memory, CPU and edit latency with real projects before changing the budget.

## Phase 3 feedback depth (1.24.0)

The graph keeps the signed base depth and the optional control source separate. The router passes the current voice group’s control buffers to the oscillator during rendering and clears those references afterwards. Macros use the existing global block value. Other sources retain their stereo and voice lanes. A held control reads its first sample. A sample-rate control follows the oscillator sample index.

Pitch, phase, level and wave warp multiply the preceding post-level sample by the signed depth and bounded control value. Spectral warp samples its control at the start of the block and uses the preceding block’s final post-level sample. External and delayed contributions are summed before applying the target limits. The base depth remains the conservative bound for wavetable selection, so a multiplier crossing zero does not change the render schedule or clear history.

Schema 3 already stores these named bindings. Older versions that restrict oscillator feedback to macros cannot use the new assignments. Keep separate preset copies for older builds.

## Phase 4 direct filter returns (1.26.0)

A direct audio feed and a modulation cable back to its source identify the pair. The plan stores one byte per oscillator and resolves pairs after reading all cables. While scheduling, the oscillator inherits the other inputs of its paired filter. The regular filter slot still distributes the completed signal downstream. The plan occupies 7,856 bytes on the tested x64 layout.

The filter prepares controls once. Inside the oscillator's existing feedback loop the oscillator reads bounded, per-voice filter history before rendering. The paired model advances once on the current post-level signal plus other inputs. The filter output supplies the next sample's history. Spectral warp reads history at its existing block boundary. These ticks use the internal sample rate, so oversampling changes the delay in seconds. A zero base depth or dormant warp can skip the paired render. This first implementation prioritizes timing over CPU cost. Profile complex models and high voice counts before increasing scope.

## Phase 4 branched returns (1.35.0)

The compiler intersects the filters downstream of a carrier with the ancestors of its return endpoint. It stores a 32-bit mask per oscillator in the 8,152-byte plan. A filter may belong to one feedback path. The carrier waits for all external inputs to its stages. The scheduler rejects unresolved cycles and same-path parameter feeds.

Each voice batch prepares separate modulation buffers for the filters in topological order. Each internal sample reads previous history, renders the carrier, adds its signal to the selected stages and sums parallel branches before committing the terminal output. Filter outputs remain available for other routes. The block router skips edges consumed inside the sample loop. History is local to the voice batch. Ownership, model, bypass and internal routing changes invalidate it. Retriggers clear the affected lanes. The renderer suppresses nonfinite samples before committing and clamps feedback to the signed unit range.

## Patch initialization and history (1.36.0)

New instances install the same explicit graph as the basic Patch initializer before the editor opens. The empty initializer retains the FX-to-OUT route. Classic restores the native control defaults and clears explicit routing. Opening a saved graph or native project supersedes the startup state.

Cable history belongs to the rack editor. Each step goes through the graph compiler and the existing publication path. Failed publication leaves both stacks intact. A depth drag records the state at its first accepted change. Restoring a snapshot keeps the module ID high-water mark. Full rack edits require restoring assets, parameter bindings and ordering together before they can join this history.

## Multiple FX lanes (planned)

Give each lane a persistent ID, its own ordered processors, gain and bypass. Mix voice signals into each lane before running global effects. Multiple lanes can feed OUT in parallel. Represent sends and returns explicitly, and reject instantaneous feedback. Keep lane IDs stable when users reorder them.

Open existing single-chain patches on FX 1 with their original effect order, bypass settings and automation. Preserve the direct OUT path. Test parallel summing, sends, latency, tails and recall before finalizing the Vital converter.

## Remaining migration work

Consider assignable host parameters for internal controls, reducing duplicate legacy storage, and moving expensive UI preparation to a dedicated worker. The current engine still uses bounded control and routing arrays. Host state restore follows the original suspend-and-load path.

Represent delayed dependencies separately from immediate ones. Never read a buffer currently being written as feedback. For wave warp, combine the delayed contribution with external inputs before bounding the amount. For spectral warp, specify the sampled history and update timing explicitly. Preserve knob positions and signed depths on algorithm changes. Keep the reset point mode-specific.

## Original Vital preset import

**Target experience** — open a local `.vital` file directly, see a Converted from Vital indicator, audition it, and save a separate VitaMod copy. The source file remains untouched. The initial scope is one-way preset import. Replacing an existing Vital plugin instance in a DAW session and exporting back to Vital are separate problems.

### What is already present

The [upstream loader](vital-fork/src/common/load_save.cpp) reads settings, modulations, sample data, wavetables, LFOs and metadata. The [preparation script](tools/prepare-vitafork.py) adds graph validation and a graph-free fallback. Its synthetic three-wavetable regression starts from a VitaMod save. This does not establish compatibility with real Vital exports.

### Conversion contract to implement

1. Inspect the file structure, version and VitaMod-specific fields. Both families can share the extension and version numbers. Give future VitaMod saves an explicit product and schema identifier. Preserve older graph-free VitaMod saves and handle ambiguous files conservatively.
2. Validate sizes, indices, references and embedded asset data before applying state. Build a candidate patch in isolation. Failure must leave the current instrument and source file unchanged.
3. Preserve native oscillator and filter identities, FM/RM sources, modulation curves, stereo behavior, envelopes, macros, effects order, tuning information when present and embedded assets. Start extra slots absent. Preserve native routing where it gives the closest match and avoid applying a route twice.
4. Report exact mappings, approximations, missing assets and unsupported features. Never silently claim a faithful conversion. Offer a separate save destination and retain source provenance on reload.
5. Verify conversion against each supported source version independently. Start with 1.0.6, then expand using actual exports. Keep unsupported versions clearly identified.

### Regression set

Use self-authored or appropriately licensed fixtures. Keep private user presets out of the public repository. Include Init, FM/RM, both warp families, custom wavetables, samples, nested modulation, macro assignments, stereo filters and effects tails. Include malformed input and missing assets.

Compare original Vital, first import and reopened VitaMod copy under the same notes, velocities, sample rate, quality and oversampling. For deterministic patches align renders and measure residuals. For randomized patches compare pitch, envelope, spectrum and stereo behavior over repeated runs. Record listening checks and tolerances per fixture. Verify the original file is unchanged and the converted copy remains editable.

## Phase 1 modulation audit

This inventory covers the explicit voice patch graph. Native Vital modulation targets outside this graph retain their own behavior. Every graph parameter has four signed cable slots, including self inputs. Depth ranges from −1 to +1 and double-click resets it to zero. Zero-depth cables keep their slots. Audio sources are bounded to ±1 before scaling. With self-feedback, the renderer combines external and delayed contributions before limiting the sum.

| Destination | Range or effect at full depth | Update |
| --- | --- | --- |
| Oscillator level | Gain multiplier 0–2 | Sample |
| Pitch | ±12 semitones | Sample |
| Phase | ±0.5 cycle | Sample |
| Wave warp | Amount 0–1 | Sample |
| Spectral warp | Amount 0–1 | Block, then native table refresh |
| Filter cutoff | ±48 semitones, bounded to MIDI 8–136 | Sample |
| Resonance | 0–1 | Block |
| Drive | 0–20 dB | Block |
| Blend | ±1, bounded to 0–2 | Block |
| Blend transpose | ±48 semitones, bounded to 0–84 | Block |
| Key tracking | ±1, bounded to −1–1 | Block |
| Mix | 0–1 | Sample |
| Formant X and Y | 0–1 each | Sample |
| Formant transpose | ±12 semitones, bounded to −12–12 | Sample |
| Formant resonance | 0.3–1 | Block |
| Formant spread | ±1, bounded to −1–1 | Block |

These rates describe the graph input. Individual filter models can update coefficients more slowly or omit controls. Native control-rate sources hold their value across a render block. Only oscillators accept their own output as a modulation source. The sampler is a source only.

Bend, Squeeze, Sync and Formant use a centered wave knob. Vocode, Form Scale, Harmonic Scale, Inharmonic Scale and Phase Disperse use a centered spectral knob. Switching preserves normalized base and signed depth. Double-clicking the amount resets to 0.5 for centered modes and 0 for other active modes. At a base of zero, negative excursions clip. Off disables the effect and keeps the connection.

### Phase 1 manual listening checks

1. At low monitoring level, route OSC 1 to OUT. Choose Bend, patch its OUT back to wave warp and sweep depth through zero in both directions. Double-click the depth dial and compare with disconnecting the cable.
2. Repeat with spectral Low Pass on a harmonically rich wavetable. Listen for slower changes. Hover each depth dial and verify the timing label.
3. Combine both with an external cable and unison. Hold a chord while switching modes, including Off. Verify dial positions and connections survive, then save and reopen the patch in standalone and VST3.
4. Send OSC 2 OUT to OSC 1 wave warp. Select FM from OSC 1 on OSC 2. With OSC 1 wave mode Off the route is dormant. Selecting Bend with nonzero external depth closes the loop and should mute it. Reset depth to zero to recover. Repeat with RM.
