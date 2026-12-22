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
stay outside it. This build retains the fixed upstream module counts, original
tab-selection behavior, and stock audio routing architecture. Independent
oscillator/filter scrolling and expandable module counts remain next steps. Standalone and VST3 compile in parallel. The VST3 target uses a distinct plugin identity, not Vital’s. CLAP is deferred because the bundled JUCE version predates CLAP integration.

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

The workflow's command-line version smoke test is not an interactive UI or DSP
validation. A Windows visual/audio smoke test is necessary. Do not install this
as a replacement for Vital or previous VitaMod builds. No bundled commercial
preset library is included. The companion exact corresponding-source artifact
contains the patched source used to produce the executable with license headers.
