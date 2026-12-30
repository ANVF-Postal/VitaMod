# VitaMod development roadmap

The baseline on `main` is v1.35.1. Phase 5 is in progress on `phase/5-patch-management`. This plan puts engine work ahead of new modules. See [architecture and preset conversion](ARCHITECTURE.md) for the current constraints and [build notes](docs/Vital-fork-first-build.md) for the implementation history and manual checks.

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

This uses the existing schema 3 control bindings. Keep the synthetic native preset and previous VitaMod recall tests running during engine changes. Collect genuine Vital exports when available. Keep conversion fixtures through the FX redesign. Final conversion reporting follows in Phase 8.

### Matrix editing (v1.25.0)

Enable Patch mode first. Open **Matrix → Routes +**, choose **Add to** for an oscillator or filter, select a parameter, then select a source. Each target shows its occupied inputs out of four. Full targets are omitted. New patch modulation starts at +50%. Edit the signed depth in steps of 1% or 5%, invert it or set it to zero while keeping the assignment. **Change source** and **Change destination** preserve the cable’s position, depth and scaling control. A rejected change leaves the graph untouched.

Native rows still use Vital's editor. The Windows rack test opens a mixed preset with native envelope attack, LFO rate, random rate and matrix amount targets alongside a velocity-scaled patch cable. Check that the five entries appear exactly once after recall.

### Remaining checks

- Compare a genuine imported Vital preset with a deterministic native route before and after viewing Routes and after saving and reopening. Confirm the row occurs once and the render matches. Check for missing assets separately.
- Verify the filter labels and half-covered jacks while scrolling at different display scales. Confirm that visible jack pixels remain interactive above the shelf.
- Profile the empty rack, one oscillator to FX and eight oscillators to FX at matched sample rate, buffer size, quality, voices and UI state. v1.21.1 reduced redundant clearing. The fixed CPU cost still needs measurement.
- Listen for cross-voice leakage during voice steals and held notes. Verify matrix parity for modulator targets, including modulation amounts.

## 4. Generalize delayed feedback

### Direct filter returns (v1.26.0)

In Patch mode, connect OSC 1 OUT to FILTER 1 IN and FILTER 1 OUT to the output shelf. Connect FILTER 1 OUT back to OSC 1 PHASE. Start at zero depth and increase slowly. The same direct pair supports pitch, level and both warp amounts. The matrix marks the delayed routes. Bypassing the filter returns the dry input. Removing the return restores normal block processing.

In v1.26.0 one oscillator could pair with one filter and vice versa. Additional sources can feed the filter. A paired oscillator cannot simultaneously drive a parameter on that same filter. A second feedback pair sharing either endpoint, an indirect return through another filter and arbitrary cycles remain unsupported. Test new patches in v1.26.0 or later. Keep copies for older versions.

### Modulation editing (v1.27.0)

Hover a patched parameter to see a separate dial for each cable. Native rotary modulation and patch controls share a circular layout. Extra dials move outwards when space runs out. Hover a patch dial to see the source, destination, signed amount and any depth scaling. Right-click that dial and choose **Scale depth**. Pick **Constant depth** to clear scaling. Each target still accepts four patch cables in addition to native matrix routes.

The matrix and patch menus now use the rack's current envelopes, LFOs, random generators and macros. Performance controls stay available. A preset stores the ordered modulator names so that a newly added, unused LFO is retained. Older presets still reveal modulators referenced by routes and controls.

### Rack editing (v1.28.0)

Left-click a module choice to follow the added card or right-click to keep the picker in place. Middle-click a cable to disconnect it. Right-click a modulation dial for Disconnect and depth options.

### Branched returns (v1.35.0)

Connect OSC 1 to FILTER 1, FILTER 1 to FILTER 2, and FILTER 2 to OUT. Patch FILTER 2 OUT to OSC 1 PHASE and raise the depth slowly. For parallel feedback, add a second path from OSC 1 through FILTER 3 into FILTER 2. Intermediate filter outputs can still feed the shelf. Disconnecting the return restores normal processing. Keep a copy of the preset for older builds, which cannot schedule these paths.

A carrier can receive multiple parameter cables from one terminal filter. Independent loops can coexist. Each feedback filter belongs to one loop. Instantaneous cycles, internal parameter dependencies, shared feedback stages and multiple return endpoints on one carrier are rejected. Arbitrary oscillator loops still need an explicit delay module. Spectral updates retain their existing block timing.

Windows CI checks preset recall, signed depth, bypass, unison, voice stealing, filter deletion, reconnection, 44.1/48/96 kHz and oversampling settings 0–2. The benchmark runs the pinned upstream engine and explicit patch mode on the same runner. It measures steady-state render cost without a DAW or editor. Reference builds are for timing only.

### Phase 4 release checks (v1.35.1)

The control router caches enabled processors and falls back to the remaining original order if a processor changes enablement during a block. Paired timings compare both paths on the same voices. Continue profiling small patches during Phase 5.

The mixed phase test compares an external oscillator alone with zero return depth and with a zero macro multiplier. It exercises positive and negative returns, then moves through zero during a held note with self feedback and external modulation active together. The impulse check covers block boundaries and inactive lanes.

For the final listening check in standalone and VST3, route OSC 1 through FILTER 1 to OUT. Patch OSC 2 and FILTER 1 into OSC 1 PHASE. Assign Macro 1 to the filter cable depth. Hold a chord, sweep Macro 1 down to zero and compare with removing only the return. Save and reopen the patch, then retrigger the chord and verify that the return and automation still work.

### Sampler ownership before patch migration

In v1.29.0, enable Patch mode and right-click the sampler grip to remove the player. Save and reopen with no sampler. Add Module → Sampler creates an enabled player with the default sound and no cables. Deletion clears native sample modulation and switches sample FM/RM oscillators to None. Legacy patches retain their implicit player and original automation names.

### Independent players (v1.30.0)

In Patch mode, use Add Module → Sampler again to create SMP 2. Each player has its own embedded sample, note playback, waveform, pitch, loop, pan, level and cable output. Place the cards in either order. SMP 1 keeps the original automation IDs and native sample FM/RM input. SMP 2 controls are private preset data. In v1.30.x, removing SMP 1 clears the sample FM/RM selections. Save copies before loading patches in older builds.

The initial limit is two players alongside the 24 oscillator/filter slots. Each player shares its asset across voices and uses a separate playback processor per voice batch. The same 33-voice engine limit applies. No player runs in Patch mode unless the graph contains it. The routing plan measures 7,880 bytes in the Linux test build against an 8,192-byte limit.

Budget approximately 32 bytes per frame per channel for playback and loop buffers including the 2× and downsampled levels. Two 10-second stereo clips at 48 kHz use about 59 MiB in these buffers alone. Decoding, editor buffers, preset encoding and replacement can increase peak usage. Measure long stereo assets and high-polyphony CPU before expanding this pool.

### Sampler FM/RM (v1.31.0)

Open the oscillator waveform warp menu in Patch mode and choose FM or RM from SMP 1 or SMP 2. The list follows rack presence, including powered-off players. The oscillator reads the selected raw sample signal before the player's level control. No output cable is needed. Existing presets keep SMP 1 as their default source.

Explicit selections use graph schema 4 and persist the player ID across reordering. Removing a player switches affected sample warps to None. Replacing that player leaves them off. Older builds cannot read schema 4. Test voice stealing and live asset changes by ear.

Both oscillator warp names now clip to the rack viewport. Scroll the labels behind the output shelf at different zoom levels and check that the visible portion remains legible.

### Expandable modulation sources

In v1.32.0, right-click an envelope, LFO or random generator header and choose Duplicate. The copy appears immediately after its source if a free slot exists. It inherits parameter values and the LFO curve. Existing matrix routes, cable depth sources and OUT/FX envelope assignments stay with the original.

Each rack entry has a patch-local ID independent of its position and native control name. Reusing a deleted slot allocates a new ID. Older presets receive IDs on load. Host automation and audio routes still address native controls. ### Expanded banks (v1.33.0)

Use + ENV, + LFO and + RAND to add up to 12 envelopes, 16 LFOs and 8 random generators. Added sources can drive the native matrix, patch routes and cable depth. The extended slots save with the preset and do not add DAW automation parameters. Existing source indices are unchanged. Loading a shorter preset resets unused LFO shapes to triangles.

OUT and FX can select ENV 1 through ENV 12. Host automation keeps its existing six choices. ENV 7 through ENV 12 are preset-only selections, so an automated host change to a bus selector will override them. Use a copy of your patch for older versions.

The routing plan measures 8,056 bytes in the Linux test build, leaving 136 bytes of the current budget. Before extending the catalog again, review the 64-bit source mask, plan storage and processor cost. Compare CPU for a basic held note and a full rack.

### Voice rendering (v1.34.0)

Direct generator patches bypass dependency scheduling when no parameter cables, routed filters or native oscillator FM/RM dependencies require it. The router checks live warp changes every batch. More complex patches still use the regular scheduler. Oscillators without incoming parameter cables skip the modulation scans.

ENV 1–6 keep tracking held notes for host automation. ENV 7–12 run when present, selected for OUT or FX, or used by native or graph modulation. Check switching OUT and FX during held notes. The standalone self-test logs median render time for 64-sample blocks with one and eight held notes and 0, 1 and 8 oscillators through FX. Each run alternates the normal path with a reference that forces general scheduling and all 12 envelopes. It reports the median of 10 paired timing ratios. This isolates the two changes on one machine. It is not a comparison with stock Vital or a DAW CPU meter.

### Disconnected oscillator paths

Skip oscillator DSP outside the active paths to FX and OUT. Follow filter inputs, modulation, native FM/RM and paired returns. Sleeping oscillators stop advancing phase and clear feedback. Voice tracking, envelopes, sampler preparation and effects still have a cost. Benchmark eight enabled oscillators connected and unplugged with held notes.

### Flat envelope sections

Keep the six host envelopes available during held notes. Reuse a single curve value across a section only when every SIMD lane stays constant. Advance position normally and check sustain automation down to silence and back on the same note. This optimization also applies to native presets.

## 5. Complete patch management

### Init presets and cable history (v1.36.0)

- **Init Preset** starts a fresh instance in Patch mode. OSC 1 feeds FX 1, which feeds OUT.
- **Init Empty Preset** leaves the output shelf connected and the voice rack empty.
- **Init Classic Preset** uses three oscillator slots, one sampler and two filters. Each filter uses the original OSC1/OSC2, OSC3/SMP and centered serial input layout. Choose Enable patch mode for more modules. Earlier native presets that use extra oscillators keep the expanded inputs.
- Use Undo Cable Edit and Redo Cable Edit in the preset menu after editing rack cables. The editor keeps 64 steps and treats a depth drag as one edit. New edits clear redo. Loading another preset, changing voice modules or leaving the editor ends this history.

### Next steps

Extend transactions to knobs, module edits, assets, the native matrix and rack order. Add duplication, renaming and intelligent deletion. Preserve unused modules, their settings and host automation identities. Maintain compatibility fixtures throughout development.

## 6. Expand effects routing

Support multiple independent FX lanes with serial effects within each lane, parallel paths, sends, returns and explicit mixing. Define where voice signals become global and preserve existing effect order and tails on import. See the [FX lane design](ARCHITECTURE.md#multiple-fx-lanes-planned).

## 7. Add new modules

Use gain, mixer and sample delay to verify extensibility. Follow with scaling and offset utilities, then resonators and exciters. Require persistence, automation, CPU and routing tests for every new type.

### Ring modulator and four-quadrant multiplier

Add a voice-local module with two audio inputs, A (carrier) and B (modulator), and one output. Either input can take an oscillator, sampler, filter or another module. A signal used for FM elsewhere can feed B directly.

- At full depth and fully wet, ring modulation multiplies the signed signals A × B. In AM mode, map a normalized bipolar B to (1 + B) / 2 before multiplication.
- Depth controls the modulation amount. Mix blends dry A with the processed output. For a linear multiplier these controls can overlap, so evaluate a single amount control before finalizing the panel.
- Verify 440 Hz × 100 Hz sine inputs produce 340 Hz and 540 Hz with no residual carrier in full RM. Check phase inversion with B = −1, silence with B = 0, bypass, live disconnection, voice isolation and preset recall.
- Keep this separate from oscillator warp algorithms. Use the graph’s existing cycle rules and require an explicit delay for feedback.

## 8. Complete original Vital conversion

Convert a copy of each source preset and report unsupported features. Validate imported and reopened patches against original renders after the new FX routing is stable. Keep Classic available as a simpler workflow. Revisit native playback retirement only after conversion fidelity and project recall are verified.

## 9. Release checks

Exercise multiple sample rates, host buffer sizes, voice counts, long editing sessions and user assets. Check standalone and plugin behavior, automation recall, accessibility and packaging. Document any intentional sound differences. Phase numbers describe sequencing, not promised release versions.
