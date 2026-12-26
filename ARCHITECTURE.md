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

## Phase 2 candidate (1.20.2)

[Voice capacity](tools/modular/voice_capacity.h) separates the internal rack budget from the VST3 parameter list. Existing automation lanes keep their names and ordering. Each saved module ID resolves to a control binding. Reordering leaves that binding in place. Reusing a public binding also reuses its DAW automation lane.

| Controls | Rack access | DAW automation |
| --- | --- | --- |
| OSC 1–12 and Filter 1–6 | Existing slots | Existing public parameters |
| OSC 13–16 and Filter 7–8 | Enable patching and add after filling the earlier slots | Internal controls only. Route an automated macro to the target for host control. |

All slots support preset recall and internal modulation. The editor and control registry still have a build-time ceiling. The sampler retains its own binding.

- Rack order uses typed entries such as `o9`, `s` and `f5`. In earlier presets, `9` still identifies the sampler and `A` through `D` identify the first four filters. Save a separate copy when testing new patches.
- Each source has a destination mask. Each modulation target has four signed inputs. Voice dependencies use 32-bit masks. Changing the pool requires checking mask widths, host version ordering, layout and memory.
- The editing side validates and compiles a plan before publishing it. Three preallocated buffers separate the serialized publisher and the audio reader. Intermediate edits can coalesce. The reader takes the newest snapshot at a processing boundary. The voice router still computes active dependencies during rendering because FM/RM and warp settings can change there.

### Processor lifetime in patch mode

The [instance exchange](tools/modular/instance_exchange.h) publishes the routing plan and its processor table together. The [integration code](tools/vitafork/instances.py) uses Vital’s ports, host controls and processing order. Each authored oscillator owns a DSP core per SIMD voice group. Each authored filter prepares all eight models per group so a model switch can happen during playback. The sampler and native control sources stay on the original path.

An edit prepares new state synchronously on the caller that submits the graph. The UI performs this work during editing. There is no background build queue. The audio callback consumes a prepared table at a block boundary and uses a permanent voice group index, independent of note order. It does no reference counting for the exchange. The editor timer collects retired tables. With the editor closed, the next publish or engine teardown also reclaims them.

| Event | Processor state |
| --- | --- |
| Cable edit, depth change or reorder | Reuse each matching module ID and binding |
| Remove and re-add on the same binding | Start fresh, even when no audio block separates the edits |
| Load a preset with overlapping IDs | Build fresh instances for the incoming graph |
| Preparation failure | Keep the last published graph and DSP table |

There are three table slots. A rapid sequence of different full graphs can temporarily retain a rendering generation, a pending generation and one under construction. Unchanged instances are shared. The legacy engine retains its original 12 oscillator cores per voice group. OSC 13–16 have lightweight routing ports in the legacy path, so only graph instances allocate their per-group spectral arrays. Filters 3–8 likewise skip per-group legacy comb delay buffers. Templates, controls, wavetables and editor components still use memory for empty slots. A large patch may consume more memory than v1.20.0. Closing the editor can defer reclamation. The current resource budget limits instance counts, without measuring available RAM or enforcing a CPU threshold.

Run the portable [stress test](tools/tests/instance_stress.cpp) from the repository root with a C++17 compiler.

```sh
g++ -std=c++17 -O2 -pthread -Itools/modular tools/tests/instance_stress.cpp -o instance_stress
./instance_stress
g++ -std=c++17 -Itools/modular tools/tests/voice_bindings.cpp -o voice_bindings
./voice_bindings
```

### Phase 2 manual checks

1. Open a copy of a v1.19.0 project with sampler routing and automation. Check the sampler position, filter order, sound and existing automation lanes.
2. In patch mode add OSC 9 and Filter 5. Route OSC 9 through Filter 5 to OUT. Automate pitch and cutoff in the DAW. Move both modules with wiring preserved, save, reopen and verify both lanes still control the same targets.
3. Add OSC 12 as a phase source and Filter 6 in series. Hold a chord during connection changes, removal and undo. Listen for clicks, stuck notes and unexpected feedback. Check standalone and VST3.
4. Try a formant filter. Modulate X, switch to Comb, then load a different saved patch using the same binding. Check for old modulation and tails. Repeat with oversampling enabled.
5. Compare memory after opening, filling and clearing the rack several times. Allow a render block and editor timer tick after clearing. Allocators can retain freed pages. Look for sustained growth across identical cycles.
6. In patch mode, route OSC 16 through Filter 7 and Filter 8 to OUT, then patch OSC 13 into OSC 16 phase. Select Comb on Filter 8. Save, close and reopen. Verify the sound and cables, plus an automation lane for OSC 12. Check that the DAW lists no new direct controls for OSC 13–16 or Filter 7–8.

## Remaining migration work

Move the remaining fixed editor and control arrays toward on-demand allocation. Evaluate assignable automation slots for internal controls. Reduce duplicate legacy DSP storage. Measure preparation latency and peak memory at maximum polyphony before raising the budget. Check host state restoration on the audio thread separately from UI edits.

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
