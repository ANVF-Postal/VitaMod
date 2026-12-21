# Sprint 2 — Graph Lab (0.2.0)

A development candidate, not a final interface or a complete Vital DSP port. Sprint 1 was confirmed built by GitHub Actions and the user reported standalone and FL Studio CLAP playback. Keep main on that baseline until the new branch passes verification.

## Engine

- Portable fixed-capacity patch model: 32 nodes, 96 connections, 16 polyphonic voices; stable monotonic IDs; graph version 1. Output is a permanent single per-voice sink. Multiple incoming edges sum. Sources expose one scalar signal, usable at audio or modulation ports. Ports name destination units explicitly.
- Graph compiler validates IDs, types, scopes, ranges, duplicate edges, acyclic instantaneous topology. Delayed cables use the previous sample of the source, including global sources; they break cycles explicitly. Voice-to-global routes are rejected (no implicit voice reduction). Global LFO, Random and Macro run once per sample; other modules are voice-domain.
- Atomic three-slot mailbox (serialized non-audio producer) publishes compiled immutable snapshots; audio thread consumes at a block boundary. No allocations or blocking locks in portable render or graph application. Stable IDs map live node state across edits. Abrupt route/voice changes may click. Parameter editing is not host automation; only the three legacy master parameter IDs remain automatable.
- New wavetable bank: original sine, triangle, saw and square generated from harmonic series, eight harmonic-limit bands, continuous frame interpolation. Band selection is abrupt; phase modulation may alias. Not a full Vital oscillator, spectral warp, unison, SIMD or external table parser.
- ADSR, LFO sine (bipolar), sample-and-hold random (bipolar), note (roughly normalized), velocity, macro, one-pole low-pass, gain/mix, and output. All modulation in the graph is sample-rate. Output is bounded by tanh and master gain; every active voice has a master attack/release safety envelope with a release window at least as long as any ADSR. Voice velocity also scales output. This changes gain/envelope behavior from Sprint 1.
- The host wraps a sample-offset MIDI renderer; onscreen keyboard is available. MIDI pitch bend, sustain, MPE, tempo sync, stereo modulation, effects, global audio processing, oversampling and SIMD are not yet implemented.
- Native patch codec is bounded whitespace-delimited text, versioned, strict, validated before application. DAW state XML includes the patch; old Sprint 1 state loads as Init. Not compatible with Vital .vital, .vitaltable or .vitallfo files yet. Copy/paste round trips are supported. No external asset redistribution.
- Basic original three-panel editor: independent module and cable lists, selected module parameters, add/remove, select source/destination/port, depth +/-4, explicit delay, update/remove cable, Init and PM demo, copy/paste, panic and keyboard. No final scrollable oscillator/filter/modulator racks or cable drawing yet.

## Vital attribution

See THIRD_PARTY_NOTICES.md and src/engine/VitalPrimitives.h. The adapter ports three selected DSP functions to scalar form (fast sine, Catmull interpolation, trapezoidal one-pole tick/coefficient) from the audited public Vital commit; retains the original GPLv3-or-later notice and copyright. The filter coefficient uses std::tan instead of SIMD helper; this is not bit-identical to Vital. All other new graph/allocator/wavetable bank/UI code is VitaMod-owned. No Vital assets or online services.

## Test checklist (Windows / FL Studio)

1. Run the standalone, play its on-screen keyboard. Load Init. Play C4 and chords; note release should end. Test external MIDI and Panic.
2. Click PM demo. It has two oscillators, a global LFO, envelope, VCA, filter and output. Play a note; adjust wavetable position and tune on both oscillators. Select the PM cable (#5 to #1 Phase), reduce depth to zero, Update, then raise it. Listen for timbre changes, not just volume.
3. In Init, add a wavetable and route it directly to Output Audio (depth 0.5). Remove it; its incident cables should disappear. Add a filter, connect oscillator to filter Audio, filter to Output Audio; remove the old direct/VCA-output route if you want only filtered sound. Adjust cutoff.
4. Add a global LFO and connect to a filter Cutoff; vary depth and rate. Add random and connect to wavetable Position; adjust rate. Add a macro and connect to Pitch (units: octaves). Verify negative depths.
5. With PM demo, try connecting the carrier back to the modulator Phase without delay. It must reject with a cycle message. Enable 1-sample delay, connect again: it should work. Keep depth modest; high feedback is bounded but can sound harsh. Try self-PM with delay.
6. Try routing a voice oscillator to a global LFO Rate, even delayed. It must reject. Try to delete Output; rejected.
7. Copy patch, load Init, paste patch; compare modules, routes, parameters and sound. Paste arbitrary text; must reject without replacing current patch.
8. FL Studio: scan CLAP and VST3 separately (remove previous build from scan paths to avoid duplicates). Play chords; tweak parameters while held; save a DAW project, close and reopen. Verify topology, parameters, playback and rendering. Load old Sprint 1 project; expect Init with old master values (sound not identical).
9. Stress test 16 voices, rapid edits, 44.1/48/96 kHz, buffer sizes 64/256/1024; note glitches, CPU, crashes, hanging notes. Try multiple plugin instances. Report build SHA, format, sample rate, buffer and reproduction steps.

## Automated gates

Portable tests exercise source primitive endpoints, pitch, finite output, state codec validation, capacity/type/scope checks, topology/cycles, exact delayed-feedback recurrence, audio-rate PM signal difference, graph state remapping, concurrency mailbox and repeated polyphony. Windows CI builds all formats plus the two CTest targets. DAW tests are manual; no outcome presumed.
