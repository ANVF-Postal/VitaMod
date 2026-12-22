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


Rack layout refinement: oscillator additions follow the last generator (including the sampler); removal controls sit below their corresponding oscillator. Filter controls are in the lower rack footer. Modulation rack footer buttons reveal and select additional preallocated ENV, LFO and RAND sources up to their existing limits; unconnected tab reveals are editor-session state, while connected sources are restored by preset routing. All three modulation families share a common vertical tab height. RAND has a compact waveform-first editor and shorter MODE, TEMPO, SYNC and STEREO controls. Test adding from the footer, scrolling to the new source, reaching capacity, and returning to the footer after resizing.
