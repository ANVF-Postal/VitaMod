# VitaMod engine architecture

[Roadmap](ROADMAP.md) · [Build and test notes](docs/Vital-fork-first-build.md)

## Current engine at v1.18.3

The Windows build derives from the pinned Vital 1.0.6 snapshot. The preparation script applies checked edits to a separate source tree. The earlier Graph Lab prototype has a different engine.

- [PatchGraph](tools/modular/modular_patch_graph.h) owns authored modules, ports, cables, instance IDs and graph edit history. Rack order and physical host bindings serve different purposes.
- [AudioPlan](tools/modular/modular_audio_plan.h) resolves bindings to eight oscillators, one sampler and four filters. Four signed inputs share each supported modulation target. Packed destination fields, fixed arrays and 16-bit dependency masks encode these limits.
- [VoicePatchRouter](tools/modular/voice_patch_router.h) combines plan dependencies with native FM/RM dependencies. It schedules active processors per voice batch. Zero-depth inputs contribute no runtime dependency. Unresolved cycles and downstream dependents are silenced. Graph-free presets retain native routing.
- Oscillator pitch, phase and level self-feedback use bounded previous-sample output per voice. The two warp amounts currently accept external modulation only. Wave processing can update per internal sample. Spectral processing follows the existing block and wavetable refresh path.

## Phase 1 candidate (1.19.0)

Both warp amounts accept their own oscillator OUT. Wave uses the preceding internal post-level sample. Spectral uses the last post-level sample of the previous internal render block, masked on voice reset. Its audible response depends on the existing table refresh and crossfade. Dormant modes retain cables but skip runtime dependencies. A real FM/RM feedback cycle still mutes affected nodes until the cycle clears. Mode selectors remain unpatchable.

## Proposed migration

Keep stable module IDs in the saved patch. Resolve them to compact runtime indices only when compiling the patch. Keep existing host parameter IDs and mappings stable across rack edits. Define how new instances bind to host parameters before exposing dynamic instances to a DAW.

Prepare processors, schedules, scratch storage and per-voice history off the audio thread. Publish a complete plan at a safe boundary, retain the last valid plan on failure and reclaim retired resources off the callback. Specify the state to carry across edits. Test active notes during removal, replacement and undo.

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
