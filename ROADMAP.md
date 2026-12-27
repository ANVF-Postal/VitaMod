# VitaMod development roadmap

The baseline on `main` is v1.21.1. Phase 3 is in progress on `phase/3-unified-modulation`. This plan puts engine work ahead of new modules. See [architecture and preset conversion](ARCHITECTURE.md) for the current constraints and [build notes](docs/Vital-fork-first-build.md) for the implementation history and manual checks.

## Branches and releases

Keep `main` playable. Work on one integration branch per major phase, starting with `phase/1-modulation`. Use commits for individual changes. Run the Windows builds and automated rack checks on that branch, then test the complete phase in standalone and VST3 before promotion. Start the next phase from the verified result. Keep the original experiment branch for reference.

## Preset checks during engine development

- Establish an original Vital preset baseline, starting with genuine Vital 1.0.6 exports made for testing. Keep previous VitaMod presets as a separate regression set.
- Record reproducible renders, control values, routing, asset loading and CPU use. Test the original loader before deciding which conversions need new code.
- Deliver opening a local `.vital` as a converted copy in stages. Preserve the original and explain missing assets or unsupported features. Repeat these checks throughout the engine migration.

## 1. Complete existing modulation (tested in v1.19.0)

Enable self-feedback for the wave warp amount first. Handle spectral warp separately at its native update cadence. Keep both algorithm selectors outside the modulation graph. Audit amount ranges, inactive modes, mixed external and self inputs, and FM/RM conflicts.

**Exit check** — test zero and signed depths, held-note algorithm changes, voice reuse, stereo unison, oversampling, disconnect and save/reload. Verify recovery after a cycle clears and compare performance to the baseline.

## 2. Remove fixed-slot assumptions

Phase 2 reached main in v1.21.1. Patch mode shares 24 places among oscillators and filters. The sampler is separate. The host retains the parameter list introduced in v1.20.0. DSP and editor panels use the lifetime rules in the [architecture notes](ARCHITECTURE.md#phase-2-candidate-1210).

The Windows rack test exercises sparse bindings and preset recall. The portable tests cover every full-budget split and failed publication. Keep the [manual project check](ARCHITECTURE.md#phase-2-manual-checks) for regression testing.

**Exit check** — create, reorder, save and reload a ninth oscillator and fifth filter together. Verify independent audio and modulation, correct automation targets, bounded memory and clean edits under polyphony. Existing patches must still load.

## 3. Unify modulation

Bring native and graph routes into a shared model with explicit signal types, rates and voice scope. Add matrix parity, modulator targets and independently modulatable cable depths. Verify that an imported route sounds once and appears consistently across views.

### First Phase 3 build (v1.22.0)

Open **Matrix → Routes +** to inspect both route types. Select a native entry to jump to its row. The native matrix still owns envelope, LFO, random and modulation amount targets. Patch entries let you adjust the signed depth, invert it, assign a macro or disconnect the cable. In patch mode, right-click a connection and choose **Scale depth** for the same macro assignment.

Each patch modulation cable can use one of eight global macros. The engine multiplies its signed depth by the macro value at the start of the block. A value of zero silences that contribution. A value of one restores the dial setting. The rate in the patch menu describes the target. Slower control sources hold their sample. Audio connections to filters and outputs retain unity gain. Removing a macro restores constant depth on affected routes.

The route list reads existing connections without creating any. Graph schema 2 stores macro assignments only when used. Graphs with constant depths still encode as schema 1. Keep a separate copy before saving with a newer version.

### Per-voice depth control (v1.23.0)

In **Matrix → Routes +**, choose a patch route, then choose a depth source in the right column. In the rack, right-click the connection and choose **Scale depth**. Long menus scroll. Choosing a group does not apply an edit.

External modulation cables accept the 36 existing controls. The eight macros keep their block-rate behavior. Each of the other 28 sources scales the signed depth independently for each voice and stereo channel. For example, use velocity to increase pitch modulation as you play harder. A negative source value reverses polarity. The engine clamps the multiplier to −1 through +1 and holds block-rate sources between updates. In v1.23.0, self-feedback was limited to the eight macros.

Presets that use these additional sources store stable control names in graph schema 3. Schema 1 and 2 remain readable. The rack test checks velocity response, depth recall and a synthetic three-wavetable native preset with a single macro-to-level route. It compares output peaks before inspecting the matrix, after inspection and after saving and reopening.

### Per-voice oscillator feedback (v1.24.0)

Patch an oscillator output to its own pitch, phase, level, wave warp amount or spectral warp amount. Use **Scale depth** to assign any of the 36 control sources. For example, set pitch feedback to a modest positive depth, select velocity and hold two notes struck at different velocities. Each note scales its own feedback. The warp algorithm selectors stay unpatchable.

This uses the existing schema 3 control bindings. Keep the synthetic native preset and previous VitaMod recall tests running during engine changes. Collect genuine Vital exports when available. Phase 5 covers conversion reporting and broader migration work.

### Remaining checks

- Compare a genuine imported Vital preset with a deterministic native route before and after viewing Routes and after saving and reopening. Confirm the row occurs once and the render matches. Check for missing assets separately.
- Verify the filter labels and half-covered jacks while scrolling at different display scales. Confirm that visible jack pixels remain interactive above the shelf.
- Profile the empty rack, one oscillator to FX and eight oscillators to FX at matched sample rate, buffer size, quality, voices and UI state. v1.21.1 reduced redundant clearing. The fixed CPU cost still needs measurement.
- Listen for cross-voice leakage during voice steals and held notes. Verify matrix parity for modulator targets, including modulation amounts.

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
