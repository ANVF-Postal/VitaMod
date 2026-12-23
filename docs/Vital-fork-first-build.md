# VitaMod fork — offline standalone and VST3 test

This is an experimental build from the verified public Vital 1.0.6 source
snapshot. The existing VitaMod graph-lab branches remain independent.

## Build approach

The tracked upstream source is retained as a provenance baseline.
`tools/prepare-vitafork.py` creates a separate corresponding source tree with
checked edits. This uses the older bundled JUCE project, VS2022 x64, JUCE's FFT
instead of Intel IPP, and the upstream no-auth compile configuration. Firebase
and the unused legacy SDK are not part of the standalone build. Online account,
content downloads, update and text-to-wavetable transport calls are disabled;
the source preparation gate rejects remaining transport call sites. The
application is renamed, has isolated local settings/preset directories, new
original logo resources and a neutral charcoal VitaMod skin with purple, turquoise and amber accents. The original
copyright notices and licenses are retained.

The note-related modulation sources are now laid out as a single eight-source
row fixed below a scrollable ENV/LFO/RAND rack. The native modulation meters
are wider and RAND has a larger waveform over Mode, Tempo, Sync and Stereo.
The rack uses an actual viewport and vertical scrollbar; the eight note sources
stay outside it. The Voice page has separate scrollable generator and filter racks. The
generator pool has four real wavetable oscillators (OSC4 is absent by default);
the existing sample generator remains fixed. The filter pool has two real slots.
The +/- rack controls change occupancy independently of bypass and retain settings
and modulation assignments on removal/re-add. Absent sources are DSP-muted;
absent filters use existing bypass routing. The modulation rack still uses fixed
upstream counts. This is bounded expansion, not a fully dynamic execution graph.
The Advanced page has its own scrollable oscillator controls. OSC4 can route to
the existing filters/effects and has FM/RM inputs from OSC1 and OSC2; original
three-oscillator FM/RM mappings are unchanged.

Preset feature version is 1.1.0: old three-oscillator presets default OSC4 absent.
Do not try opening new presets in earlier builds. Existing parameter IDs and
sort order are retained; newly added parameters are appended. Removing a slot
preserves its modulation edges and controls for re-add, rather than deleting
the patch data (explicit destructive deletion and reordering are future work). Standalone and VST3 compile in parallel. The VST3 target uses a distinct plugin identity, not Vital’s. CLAP is deferred because the bundled JUCE version predates CLAP integration.

## Test on Windows

After the workflow succeeds, extract the **VitaMod-Fork-Windows-x64** artifact,
and run VitaMod.exe on a system with an OpenGL 3.2-capable graphics driver and
MSVC runtime. Launch with audio output set low first. Confirm the instrument
opens without account/update prompts, notes sound on the keyboard, waveform
selection/warp and filters operate, envelopes/LFOs/RAND display properly, the
eight note sources appear in the expected order, and a locally saved preset
reloads. Scroll the modulation rack with the wheel/scrollbar and verify that
meters, knobs and waveform graphics clip at its edges, never cover the fixed
note row, and real modulation drag/drop works after scrolling. Test RAND 1/2,
all random modes, free/tempo/keytrack controls, Sync and Stereo. Verify scroll
behavior at different UI sizes and with modulation connections active. Verify the UI also opens offline. Report OS, driver, audio device and
any errors/screenshots.

For the **VitaMod-Fork-VST3-Windows-x64** artifact, extract the archive and
copy the whole VitaMod.vst3 folder into C:\Program Files\Common Files\VST3.
Rescan plugins in your DAW and look for VitaMod Fork. Test discovery, opening
and closing the editor, playing MIDI, saving/restoring a DAW session, automation,
and multiple instances. The CI verifies the x64 binary and VST3 factory export,
not loading in an actual DAW. The plugin is experimental.

The workflow checks the command-line version and renders headless notes from OSC4, verifies removal mutes it, checks filter routing/bypass and state restoration. This is not interactive UI or DAW validation. A Windows visual/audio smoke test is necessary. Do not install this
as a replacement for Vital or previous VitaMod builds. No bundled commercial
preset library is included. The companion exact corresponding-source artifact
contains the patched source used to produce the executable with license headers.

Test the +/- buttons, independent scroll positions, OSC4 wavetable editing, modulation and filter routing, bypass versus removal, zoom return, Advanced page scrolling, and preset/project save/reopen. Older three-oscillator presets should keep OSC4 absent.


Rack layout refinement: all oscillator occupancy controls are in the generator footer, after the sampler. Filter additions appear at the right end of the horizontal rack; filter removals remain below their cards. The modulation rack starts empty on Init Preset; ENV1 remains the internal amplitude envelope and still shapes notes even when its editor is hidden. Add ENV, LFO or RAND using the footer in the main editor column. Every revealed source has its own independently sized, labeled editor, all arranged in addition order, with a separate scrollable glance index on the left. Clicking the index navigates to the corresponding editor without hiding other editors. Move up/down in the source context menu reorders both lists without changing engine IDs or connections. Presets reveal connected sources (incoming or outgoing) and sources with nondefault controls; sparse identities do not expose unrelated earlier numbered slots. Empty, unconnected reveals, unconnected LFO shape-only changes and order are not serialized yet; manually reveal those sources as needed. Test independent wheel/scrollbar behavior, navigation and reordering across families, and Init Preset with zero revealed editors but normal keyboard audio.


## Dynamic synthesis engine — stage 1

The oscillator producer now derives a bounded, allocation-free execution plan from the active oscillator identities and their FM/RM dependencies on every processing block. Empty or bypassed slots are omitted from synthesis and mixing; their source outputs are explicitly cleared. Cyclic or invalid dependency branches and their dependents are silenced rather than mixing stale audio; unrelated branches continue rendering and break-cycle recovery is automatic. Existing acyclic FM/RM mappings, summation order, wavetable storage, preset IDs, and VST3 parameter IDs are retained. The planner is generic over capacity, but the host-facing four-slot pool still exists: heap creation/destruction of per-voice DSP and arbitrary routing are not yet implemented.

The standalone smoke test now checks the planner across 625 graph configurations, real FM cycle/recovery and absent-source cases, and removing/re-adding an oscillator during a held note. For interactive testing, hold a MIDI note, remove and restore slots, compare ordinary patches, test FM/RM with missing source, and confirm that a mutual FM/RM cycle silences only the blocked branch and recovers when broken. Abrupt topology changes may click; transition smoothing is future work.

## Dynamic synthesis engine — stage 2 (1.2.0)

Eight stable oscillator identities are now available. Slots 5–8 are absent by default and append their VST3 parameters at version 1.2.0; 1.1.0 and older parameter IDs and sort order are preserved. The new generic + OSC action reveals the lowest unused identity, and present-slot removal actions remain at the generator rack footer. Both filters and the modulation matrix recognize all eight. Presets containing newer eight-slot data are versioned 1.2.0; keep a backup before loading an older preset in this experimental build.

The stable oscillator processor ports now own a reusable, prepared per-voice DSP core through a dynamic adapter. On a first active render the core attaches, on rack removal it detaches into standby, and on re-add it resets and attaches again. Bypass and cycle blocking preserve the attached DSP core. Ownership moves happen without heap allocation/deallocation in the audio callback. An inactive voice may park its core the next time it is processed. This deliberately retains prepared backing memory rather than freeing it, and the host-facing capacity is still bounded at eight; arbitrary module counts, shared backing resource pooling and transition fades are future work.

The native self-test verifies the new OSC5–8 audio outputs and removal, four-slot preset migration, and actual attach/detach events during a held note, in addition to the previous graph, routing and preset checks. Visual tests: add all eight from the generic footer, remove/re-add a sparse slot, route OSC5–8 through both filters, test matrix destinations and reload an eight-slot preset. Do not confuse runtime DSP ownership with unrestricted dynamic DAW parameter creation.

## Modular redesign — milestone 1: authoring graph foundation

The new independent C++ model in `tools/modular/` is copied into the prepared source and exercised in the native standalone rack test. It defines immutable per-instance IDs, optional legacy host parameter bindings, stable named endpoints, per-voice/global scopes, audio and control outputs, audio inputs and audio-rate-capable parameters. Connection validation, destination discovery during cable dragging and upstream/downstream path queries share this model. Unsupported connections, duplicate edges, implicit voice-to-global modulation and dependency cycles are rejected; voice-to-global audio summing is allowed. Audio-rate parameter support is declared per port, not assumed for all knobs.

Graph edits are transactional on the authoring thread, with bounded undo/redo (64 snapshots). Reordering preserves IDs and uses either presentation-only order or explicit serial-chain rewiring. Serial rewiring is conservative: if intermediate audio branches, missing links or multiple audio ports make the intended result ambiguous, only presentation order changes. Default deletion destroys all incident cables; explicit Delete and reroute attempts an unambiguous single-input/single-output bypass and otherwise reports deletion without rerouting. Master output cannot be deleted. Renames do not change host binding or connections. An instance ID is never reused within an authoring session, even after undo. The versioned JSON graph codec round-trips graph data and validates before replacing a snapshot; history is deliberately not serialized.

**Scope of this milestone:** the graph model and codec are tested foundations, not yet the authority for synthesis or saved plugin presets. The existing eight-oscillator engine, preset format, UI and VST3 parameter list are unchanged. No visible patch cable UI, graph-driven audio routing, new macros, effects lanes or UI undo shortcuts are enabled yet. The next milestone is a bridge from module identities to legacy DSP cores and a real-time-safe compiled audio schedule, with legacy preset migration and the Basic/Empty initial patch choices. Then the patch model becomes the audio and preset authority. Do not store an independent editable graph alongside active legacy routing until the bridge exists, because the visual and audible state would disagree.
