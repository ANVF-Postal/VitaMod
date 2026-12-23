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

## Modular redesign — milestone 2: compiled audio routing (1.3.0)

The authoring graph now has a real audio bridge. A validated graph compiles on the authoring thread to a fixed-width routing word, atomically published and latched once per engine processing block. All polyphonic clones share that block's plan. Rendering reads only fixed masks, uses existing preallocated DSP buffers, and takes no graph lock or heap allocation. An explicit generator output can feed any combination of both physical voice filters, the existing global FX chain, and the direct master bus. The two physical filters can route in either serial direction or parallel, and their outputs can independently feed FX or master. Disabled filters pass through input in explicit mode. No cable means no audio from that generator. The compiler rejects unsupported modules, audio-port ambiguities, duplicate slot bindings, cycles, modulation cables and non-master FX outputs rather than silently dropping them.

The optional top-level `vitamod_audio_graph` field now round-trips through both standalone preset and VST3 state serialization. Unsupported or malformed graphs are rejected before changing parameters. Loading a graph-free preset or Init Preset clears explicit routing, keeping legacy destination automation and filter bypass behavior. New preset feature version 1.3.0 prevents earlier builds from accidentally playing a graph as legacy routing.

The Windows standalone artifact includes `VitaMod-Modular-Routing-Demo.vital`: OSC8 → Filter 2 → Filter 1 → OUT (direct master), using the real graph. Load via Open External Preset. Play notes, change OSC8 level and filter cutoff, bypass one/both filters, save and reopen, then initialize or load an existing preset to restore legacy routing. The original destination selectors and filter input buttons remain visible but do not control explicit graph routing; they are legacy controls, not a cable editor. The graph is authorable through the native API and test preset only until the cable interface is added. Preset occupancy/on-off controls still govern the physical DSP slots; generator omission from the graph means no audible route, not module deletion. Keep copies of original presets. The standalone native self-test exercises the plan compiler, actual direct/FX buses, held-note disconnect/reconnect and fan-out, both serial directions, bypass, graph-state restoration, malformed rejection and legacy migration, plus all previous DSP checks.

Limitations: eight oscillator slots, one sampler slot, two physical filters and one global FX chain remain. No arbitrary module creation, audio-rate parameter cables, multiple effects lanes, visible patch cables, full undo integration, Basic/Empty Init choices, or click-free transitions yet. The next milestone is scalable filter cores and scheduling; the cable interface will follow.

## Modular redesign — milestone 3: four-slot filter engine (1.4.0)

Four physical per-voice filter cores now have stable host identities. Filters 3 and 4 are absent by default, append their DSP and rack-presence parameters at version 1.4.0, and are exposed in the horizontally scrollable filter rack and modulation matrix. They do not carry obsolete legacy route switches. Legacy preset destination controls retain their original two-filter behavior and parameter IDs; added filters require explicit modular connections and are silent if disconnected from the signal graph. Existing 1.3.0 graph presets retain their data and migrate with the new slots absent.

The compiler produces a deterministic topological schedule for all four filters and arbitrary acyclic serial/parallel/fan-out routing among their slots. Two atomic words hold the complete plan; a single serialized authoring writer publishes a sequence-marked snapshot. Audio tries a coherent read once per block, retaining the previous plan if an edit is in flight. No audio-thread locks, allocation or unbounded retries. Filter input buffers are preallocated, unused filter branches with no output routes are skipped, and bypass preserves audio through a connected filter. Physical capacity is still four and backing DSP memory remains allocated for all slots.

The standalone artifact includes `VitaMod-Four-Filter-Demo.vital`, with OSC8 → Filter 4 → Filter 2 → Filter 3 → Filter 1 → OUT. Scroll the filter rack horizontally to reach all four. Adjust cutoff and bypass on each filter, save/reopen the demo, then load Init or an ordinary older preset. Existing `VitaMod-Modular-Routing-Demo.vital` remains included. Native tests check individual raw audio attenuation in filters 3 and 4, four-filter serial and branched routes, held-note disconnect/reconnect, 1.3 graph migration, and new state round-trip. Patch cables and graph-aware add/delete/reorder UI are not yet implemented: adding an extra filter with the legacy rack button will display it, but does not create routes. Click-free repatching, unrestricted capacity and memory pooling remain future tasks.

## Modular redesign — milestone 4a: live audio cable editor (1.5.0)

Audio routing can now be edited directly in the Voice rack. Click PATCH to convert an ordinary legacy preset's current destinations and serial filter settings into an explicit graph. Existing graph presets open in patch mode automatically. In patch mode the old routing switches are hidden, generators have purple output jacks, filters have gold input/output jacks and the right end of the rack has fixed OUT and FX 1 inputs. Drag an output to an available input. Multiple outgoing connections are allowed; duplicates and cycles are rejected. Right-click a jack to disconnect individual incident routes or select cable opacity. Off-screen endpoints fade toward their rack edge; move near a scroll edge while dragging to reveal another module. New rack slots are disconnected, and deleting a generator or filter destroys its incident cables. Save and reload to preserve the graph; Init Preset returns to original legacy mode.

Testing: open an older preset, play it before and after conversion, then open the four-filter demo and compare. Disconnect the last filter from OUT (silence), reconnect it, add a second branch to FX 1, add and delete a filter, attempt a cycle, scroll horizontally and vertically, change opacity, and save/reload. Check that controls under cables remain usable, including on resize and in the VST3 editor. Keep backup presets.

This is the audio-routing phase only. FX 1 is the existing single global effects chain, not a new parallel effects rack. Cable opacity is session-local. Audio-rate parameter modulation, full control dimming, hover-only visibility, cursor deadzone, off-screen jump menus, automatic serial reroute, module renaming/reordering, undo/redo UI, Basic/Empty initial choices and click-free changes remain future milestones. Automated tests exercise legacy conversion and graph slot edits; interactive Windows UI and DAW validation still require manual testing.

## Modular redesign — milestone 4b: cable settings and audio-rate gain modulation (1.6.0)

The CABLES button at the right of the Voice filter rack opens dedicated cable settings. Curved cables are the default: they hang in a smooth single arc; S cables preserve the previous geometry; Straight lines draw directly between endpoints. Geometry is shared by stored cables, dragging and right-click hit testing. Opacity is adjustable from 10–100%, including 25% and 75%. Style and opacity are stored in a separate user-level VitaMod cable-view.settings file (no change to presets or DSP). New editors load the saved preferences; already open instances do not automatically synchronize.

Oscillator LEVEL is the first cable-modulatable parameter. With patch mode enabled, drag a generator (oscillator or sampler) output onto another oscillator's LEVEL knob. A colored ring indicates the connection, and the initial depth is 50%. Right-click the connected knob or the source jack to change signed depth in 25% steps or disconnect. A source can still feed the regular audio paths at the same time, but does not need an audio output route to act as a modulator. The existing level knob and automation retain their baseline gain. The post-level signal is applied sample by sample as a bounded gain multiplier (1 + depth * clamped signal); this is bipolar amplitude modulation around the existing level, not true phase/FM or a replacement for all legacy modulation assignments. Each oscillator accepts one audio-rate level source for now. Current compiler validates drag targets; filter-to-parameter, other parameters, extra inputs, depth flyout knobs, click-free editing and arbitrary feedback are deferred. Existing graph IDs and routes migrate; old graph-free presets still require PATCH. A cycle arising from a combination of the legacy FM/RM controls and new AM routes silences the blocked branch until resolved.

The lock-free block-latched plan now carries four words (including two for fixed-point source/depth). Native tests cover cable geometry, compiler validation, publication, signed depth, actual sample-rate gain modulation and preset state. See source for exact test conditions. Interactive testing: switch cable style while patched, check cable hit targets; restart to verify the preferences, drag OSC 8 onto OSC 1 LEVEL, listen at different pitches and depths, try sampler-to-level, toggle the source off and back on, save/reload and try in standalone and VST3. Keep backup presets. Existing visible modulation assignments are not converted to new audio-rate cables.

## 1.6.1 — cable UI regression fixes

The CABLES popup now uses the existing dual-column menu selector (the same selector used for nested filter choices). Previously the single-column selector was supplied nested items, so clicking style/opacity entries did not invoke the intended leaf callbacks. Changes redraw the existing overlay immediately; opacity is still respected when a cable is highlighted. Persisted values continue to use the same user settings file.

Connected LEVEL rings now derive their center and diameter from the same skin offset, arc size, thickness and per-knob scale as OpenGlSlider's actual rotary shader, rather than the full rectangular control bounds. Cable endpoints terminate at the ring circumference. Hovering over a connected LEVEL reveals a small native OpenGlSlider modulation-knob shader dial adjacent to it. Drag vertically or horizontally to change signed depth continuously (-100% to +100%, 0.1% slider resolution). Double-click resets to zero, and right-click the dial to disconnect. The flyout remains visible while dragging and briefly while crossing from the parent knob; scroll/resize and preset changes update its target. No legacy modulation slot or fake host parameter is registered. The main LEVEL knob remains independently editable.

Tests: open the standalone, enter PATCH mode, connect two oscillators (source output to carrier LEVEL), hover over the carrier and move onto the small depth dial, drag through positive and negative values, double-click to zero, right-click to disconnect, and test ordinary LEVEL knob drag. Verify the ring is concentric at different zoom levels, the cable meets the ring, and changing CABLES > Cable style or opacity immediately changes already connected cables. Save/reopen a preset, and restart VitaMod to check appearance preferences. The geometry and DSP tests are automated; interactive Windows editor behavior is not covered by the command-line smoke test and needs manual verification. No new audio-rate destination or preset schema was introduced.

## 1.7.0 — audio-rate pitch and phase, and Disconnect all

Right-clicking a physical patch jack now offers Disconnect all, which removes all editable incident connections in one graph publication, preserving unrelated routes. The internal FX 1 -> master bus is fixed and not offered for deletion. The same action applies to the matches when right-clicking a cable or depth dial.

Oscillator PITCH (the coarse transpose number on the left) and PHASE (the phase number, not random phase) now advertise independent audio-rate destinations alongside LEVEL. Rectangular highlights follow the text controls, while LEVEL retains the circular mod ring. Hover the connected target to reveal the existing pie depth dial. Each parameter can accept one oscillator or sampler signal independently; an oscillator can therefore receive three simultaneous audio-rate connections. At full signed depth, pitch modulation offsets the quantized base pitch by up to 12 semitones per sample, and phase modulation offsets the wavetable read position by up to 180 degrees per sample. Both use the post-level stereo source, preserve existing controls/automation, and are applied before oscillator waveform generation rather than to its rendered output. The pitch path chooses a conservative highest-increment wavetable bin per block. Extreme audio-rate modulation can still create aliasing; this is not through-zero FM and does not replace legacy warp modes. Out-of-order generator dependencies are scheduled before the target; cycles are rejected by graph compilation, while cycles involving legacy FM/RM controls silence the blocked branch. Filters cannot yet be used as modulation sources.

The graph plan atomically publishes eight fixed-size words with the existing sequence marker; no authoring containers or allocations are introduced to the audio callback. Old graph presets acquire the new destination ports when opened without changing connections. Native tests cover compiler validation, simultaneous destinations, bulk deletion including the protected FX link, actual per-sample pitch/phase changes, source bypass and state. Interactive tests: connect oscillator 2 output to oscillator 1 PITCH, then PHASE, set signed depths while playing, change the source pitch, use all three targets simultaneously, and right-click the source output to disconnect all (unrelated routes should remain).

## 1.8.0 — expandable macro rack

The left macro lane is independently scrollable; the pitch/mod wheel sources remain pinned below it. Init Preset starts with no macro cards. Use + MACRO at the end of the list to create up to eight independent macros. Existing presets without macro-order metadata restore their original four macro slots; macros referenced by routing or non-zero automation are automatically revealed. Each card uses the original rotary value control and pencil rename editor. The modulation source panel starts at one row of three native amount dials, and adds a row for each additional three destinations. Dials remain the actual legacy modulation amounts, not drawn placeholders. Drag the left trapezoid grip to rearrange cards; right-click it to remove the macro and its incoming/outgoing legacy modulation assignments, reset its value and restore its default name. Drag the source panel rather than the grip to assign modulation. Reordering changes only presentation, not host parameter IDs or the signal path.

The backing pool has eight fixed host parameters, with macros 1–4 retaining their existing IDs and macros 5–8 versioned at 1.8.0. Preset/session metadata stores the visible ordered slot list, including unused cards. The native state test exercises the eighth source and its assignment, value, name and order across reload and Init, plus compact-row sizing and sanitized order parsing. Interactive test: add eight macros, scroll, rename, assign one macro to four and then seven destinations, check that rows grow and shrink after disconnect, reorder via the grip, and save/reload. Delete a connected macro and verify unrelated assignments remain. Check standalone and VST3 automation, and keep backups before opening 1.8 presets in older versions. Full undo/redo and audio-rate cable sources/destinations beyond the existing oscillator/sampler features are unchanged; the macro rack still uses the existing control-rate modulation system.

## 1.9.0 — full-width macros and live vertical rack dragging

The macro lane's scroll bar now occupies the existing gutter between the macro and oscillator lanes. Macro cards and the fixed pitch/mod wheel sources use their original full width. The shared trapezoid grip is left-aligned on macro cards and right-aligned on oscillator cards. Hold the grip and move vertically: the held card follows the cursor, adjacent cards smoothly slide to their new target positions while held, and the card eases into its final position on release. Moving near a viewport edge scrolls the rack. The lifted card is drawn above its neighbors, with its live controls and patch endpoints following its movement. Animation targets update on a 60 Hz UI timer (actual frame rate depends on machine/editor load).

Oscillator display order is independent preset metadata, with all eight backing slots retained. Adding a new oscillator appends it to the visible list; sampler remains pinned below the oscillator list. Moving a card never rewrites DSP parameters, host automation identifiers, original oscillator numbers, legacy routing, or modular audio graph cables. The order restores on save/reload and canonical slot order is used when metadata is absent or Init Preset is loaded. This release does not add sampler/filter reordering, serial rerouting, or global undo. Native tests cover unequal-height and equal-height moves at both endpoints, eased settling, valid stable slot completion, order-state round-trip, migration and prior DSP regressions. Interactive checks: drag a macro with several rows past a one-row macro, drag to the top/bottom and offscreen, then drag oscillators while a note plays and confirm cables follow and the sound is unchanged. Save/reopen and initialize. Verify in standalone and DAW; interactive frame smoothness and visual alignment still need manual Windows testing.

## 1.10.0 — rack UI polish, draggable sampler/filters, inline output sockets

The lifted card now occludes stationary patch sockets, target rings and global modulation dials/meters behind it. Cables unrelated to the lifted module are clipped against the lifted card; its own attached cables continue tracking it. The sampler has the same right-side grip as an oscillator and may be placed anywhere in the generator list, using a ninth presentation slot (no new sampler DSP or parameter). Filters can be reordered horizontally by dragging the FILTER name; no grip is added to their title. Reordering still preserves the graph and stable parameter identities — automatic serial rerouting is not enabled yet. Generator and filter presentation order persist in presets, with missing legacy order entries completed safely.

The filter lane uses its full width. One + FILTER button follows the present filters, and OUT and FX 1 follow that button as inline terminal sockets in patch mode. They scroll away with the lane rather than occupying a fixed pane. Per-filter remove buttons remain beneath their cards; the add button disappears at capacity. Enable patch mode and Cable settings now live in the top preset menu alongside the preset/bank commands. The cable style/opacity options still use the dual popup. Physical sockets have dark rounded hoods flush to the bottom edge of generator modules or the left/right edges of filters, with circular sockets, colored connected indicators and unchanged semantic endpoints.

Mouse-wheel motion over a rack slider or modulation amount dial is redirected to its containing scrollable list unless a mouse button is held (so active modulation drags still work). Scrollbar wheel rate scales with visible range height/width. Wheel interaction outside scrolling lists remains unchanged. No new DSP code or graph schema, no parallel effects lanes, no reverse patch-mode conversion and no automatic serial filter rewiring in this release. Native tests verify sampler/filter presentation-state storage, legacy migration, stable slot completion and existing DSP/graph regressions. Test mouse-wheel motion directly on bars and macro knobs; drag the sampler between oscillators; drag filter names; scroll OUT/FX1 away and back; enter patch mode and change cable appearance in the top menu; verify cable routing and modulation while dragging and after save/reload. Interactive UI behavior remains to be verified on Windows.

## 1.11.0 — context removal and compact wheel sources

Right-click an oscillator's name or reorder grip, a filter's name, or either the modulator glance tab or editor heading to remove the module. The old per-slot oscillator/filter remove buttons are hidden; the occupancy controls still exist for presets, host automation and DSP. Removing an audio module through its menu also disconnects its ordinary incoming modulation assignments and, in patch mode, deletes the graph module and its incident audio cables. Removing a modulator disconnects its incoming and outgoing assignments and restores the slot's default controls (the first envelope's intrinsic voice-amplitude role remains). Existing LFO curve content is not explicitly reset by this action. OUT and FX 1 have individual gray cards with sideways sockets, matching filter label typography, at the scrollable end of the filter lane. Patch cables, including the live dragged cable, render above socket artwork. Reorder grips use viewport scissoring. Pitch and modulation wheel source tiles now use the same connection-row sizing as the macros; they stay at the bottom, with an independently wheel-scrollable overflow if their rows occupy more than two-thirds of the available height.

Test removal of connected and unconnected cards, including the first envelope, then re-add them. Verify that other routes survive, and that a saved/reopened preset does not bring back unused removed modulators. Scroll the oscillator and sampler grips under the filter area, drag a cable over a socket, and assign 1, 4 and 7 destinations to each wheel source to test expansion/contraction. This is a UI and routing-cleanup pass, not additional DSP or automatic serial rerouting. Interactive Windows graphics still require manual verification.

## 1.11.1 — wheel source label hotfix

Separate compact modulation-row layout from source label visibility. Pitch and modulation wheel tiles retain their own PITCH WHL and MOD WHL titles; only macro source tiles suppress their built-in titles because the editable macro label is painted separately. The native source drag, amount dials and connection-dependent context menu remain available. Manually check labels, drag-to-assign, right-click disconnect and row expansion/contraction on both wheels.

## Development roadmap after the playable rack alpha

Revisit the original Modular Synth Specification v0.1, especially sections 3–5 and the release gates in sections 7–8. The current Windows fork has eight oscillator slots, one sampler, four filters, bounded ENV/LFO/RAND and macro racks, explicit acyclic audio links, sample-resolution oscillator level/pitch/phase modulation from generators, and a working VST3 build. It is not a fully general dynamic graph yet.

Near-term engine work (in order):
1. Complete audio-rate routing proof: filter cutoff modulation at sample resolution, then filter outputs as modulation sources, with multiple compatible sources per destination and per-connection signed depth. Verify at audio frequencies, stereo and overlapping notes; reject illegal cycles and unsupported parameters.
2. Extend the graph to typed audio/modulation/event ports, including LFO/ENV/RAND, macros and note sources in the same graph/matrix; preserve the native control-rate workflow and avoid implicit incompatible conversions. Add modulatable depth and useful gain/mix/scaling utilities.
3. Explicit delayed feedback: verified sample-delay utility, voice-local scheduling, finite/bounded processing, correct latency, and no zero-delay algebraic cycles. Validate graph swaps during playback and CPU under polyphony.
4. Complete patch persistence and workflow: full module presence/order (including unused modulators), stable IDs, automation mapping, basic and empty Init presets, graph/legacy preset migration, graph/matrix parity, and transactional history.
5. Flexible effects rack: named parallel lanes and sends, serial/parallel routing, explicit mix/output, add/remove/bypass and reorder; later support compatible voice-local FX.
6. Expand module catalog: first gain/mix and deliberate delayed feedback utilities; then independent modal resonator/exciter as an extensibility test, followed by additional generators, processors and modulators as prioritized.
7. Compatibility and release gates: user asset imports, performance at multiple sample rates/block sizes and voice counts, long-run graph edits, host automation, DAW/plugin validation, packaging, accessibility and original visual identity.

Deferred workflow backlog (not dropped): module renaming, serial auto-rerouting with preference to preserve signal path, Delete and reroute, global undo/redo (transaction foundation during persistence work), duplicate/collapse, cable hover/visibility/cursor fade, offscreen endpoint navigation, signal-path highlighting, unified type-picker add buttons. Revisit these alongside the relevant engine or persistence phase; avoid another long cosmetic-only pass now.
