# VitaMod development roadmap

The tested baseline on `main` is v1.19.0. Phase 2 is in progress on `phase/2-dynamic-engine`. This plan puts engine work ahead of new modules. See [architecture and preset conversion](ARCHITECTURE.md) for the current constraints and [build notes](docs/Vital-fork-first-build.md) for the implementation history and manual checks.

## Branches and releases

Keep `main` playable. Work on one integration branch per major phase, starting with `phase/1-modulation`. Use commits for individual changes. Run the Windows builds and automated rack checks on that branch, then test the complete phase in standalone and VST3 before promotion. Start the next phase from the verified result. Keep the original experiment branch for reference.

## Before changing the engine

- Establish an original Vital preset baseline, starting with genuine Vital 1.0.6 exports made for testing. Keep previous VitaMod presets as a separate regression set.
- Record reproducible renders, control values, routing, asset loading and CPU use. Test the original loader before deciding which conversions need new code.
- Deliver opening a local `.vital` as a converted copy in stages. Preserve the original and explain missing assets or unsupported features. Repeat these checks throughout the engine migration.

## 1. Complete existing modulation (tested in v1.19.0)

Enable self-feedback for the wave warp amount first. Handle spectral warp separately at its native update cadence. Keep both algorithm selectors outside the modulation graph. Audit amount ranges, inactive modes, mixed external and self inputs, and FM/RM conflicts.

**Exit check** — test zero and signed depths, held-note algorithm changes, voice reuse, stereo unison, oversampling, disconnect and save/reload. Verify recovery after a cycle clears and compare performance to the baseline.

## 2. Remove fixed-slot assumptions

v1.20.0 expanded the host bindings to 12 oscillators and six filters. v1.20.1 gives each patch oscillator and filter its own dynamically prepared voice state. v1.20.2 separates the public VST3 controls from the patch budget of 16 oscillators and eight filters. Additional instances use internal controls and can be modulated via macros. [Engine notes and listening checks](ARCHITECTURE.md#phase-2-candidate-1202) describe the remaining limits. Check real DAW projects and older presets before promotion.

Inventory dependencies on oscillator and filter counts across DSP, UI, automation and serialization. Separate instance identity from legacy parameter bindings. Replace packed routing limits incrementally, then implement off-thread preparation and safe plan replacement. Retain explicit resource budgets.

**Exit check** — create, reorder, save and reload a ninth oscillator and fifth filter together. Verify independent audio and modulation, correct automation targets, bounded memory and clean edits under polyphony. Existing patches must still load.

## 3. Unify modulation

Bring native and graph routes into a shared model with explicit signal types, rates and voice scope. Add matrix parity, modulator targets and independently modulatable cable depths. Verify that an imported route sounds once and appears consistently across views.

## 4. Generalize delayed feedback

Define delayed edges, read/write order and reset behavior before exposing arbitrary loops. Verify one-sample latency with impulses across block boundaries. Reject instantaneous cycles and test nonfinite inputs, voice steals and graph changes.

## 5. Complete patch management

Finish preset migration, conversion reporting, empty and basic Init states, stable automation, transactional undo/redo, duplication, renaming and intelligent deletion. Preserve unused modules and their settings. Compatibility work starts at the baseline and continues through this phase.

## 6. Expand effects routing

Support serial and parallel chains, sends, returns and explicit mixing. Define where voice signals become global and preserve existing effect order and tails on import.

## 7. Add new modules

Use gain, mixer and sample delay to verify extensibility. Follow with scaling and offset utilities, then resonators and exciters. Require persistence, automation, CPU and routing tests for every new type.

## Release checks

Exercise multiple sample rates, host buffer sizes, voice counts, long editing sessions and user assets. Check standalone and plugin behavior, automation recall, accessibility and packaging. Document any intentional sound differences. Phase numbers describe sequencing, not promised release versions.
