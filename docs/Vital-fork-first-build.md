# VitaMod fork — first offline standalone test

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
original logo resources and a dark graphite/blue VitaMod skin. The original
copyright notices and licenses are retained.

The note-related modulation sources are now laid out as a single eight-source
row below a full-width RAND editor. This build retains the fixed upstream
module counts, original tab-selection behavior, and stock audio routing
architecture. Independent scrolling and dynamic module counts are next steps,
not part of this baseline. The standalone build is the first target; VST3 and
CLAP are deferred pending dependency and identity work.

## Test on Windows

After the workflow succeeds, extract the **VitaMod-Fork-Windows-x64** artifact,
and run VitaMod.exe on a system with an OpenGL 3.2-capable graphics driver and
MSVC runtime. Launch with audio output set low first. Confirm the instrument
opens without account/update prompts, notes sound on the keyboard, waveform
selection/warp and filters operate, envelopes/LFOs/RAND display properly, the
eight note sources appear in the expected order, and a locally saved preset
reloads. Verify the UI also opens offline. Report OS, driver, audio device and
any errors/screenshots.

The workflow's command-line version smoke test is not an interactive UI or DSP
validation. A Windows visual/audio smoke test is necessary. Do not install this
as a replacement for Vital or previous VitaMod builds. No bundled commercial
preset library is included. The companion exact corresponding-source artifact
contains the patched source used to produce the executable with license headers.
