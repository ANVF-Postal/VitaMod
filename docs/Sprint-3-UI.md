# Sprint 3 — Voice workspace foundation

This draft layers a native JUCE editor over the Sprint 2 engine without changing DSP, patch encoding, dependency pins, brand assets, or license headers. The design is original, using a graphite surface, violet generator diagrams, mint modulation diagrams, amber filter diagrams, and distinct rounded panels. It follows the region structure in the v0.1 VitaMod product specification, rather than duplicating another product's UI.

## Try it

- Open the standalone or plug-in editor. Init remains a playable oscillator/envelope patch. Click **Rack demo** for multiple module types and a populated workspace.
- Add oscillators, low-pass filters, macros, envelopes, LFOs and random sources. The generator, macro and modulator racks scroll vertically; the filter rack scrolls horizontally and the compact mod source navigator scrolls vertically. Each maintains its own scroll position on rack changes.
- Parameter knobs edit the existing graph and show static parameter-derived plots (not live audio scopes). A new oscillator connects to the first gain module or the output; a new filter or modulation source is initially unconnected. Duplicate copies parameter values but not cables. The context menu supports same-type reorder and removal.
- Click a modulation navigator button to locate its card. The hover tooltip shows the number of assignments. Click Route to inspect a module in the existing graph editor. Note and Velocity use existing engine sources; the six other note sources and Effects tab are explicitly disabled. The fixed performance row controls output, master attack and release, and MIDI keyboard.
- Routing preserves the Sprint 2 module/edge list, connection validation, patch copy/paste and feedback support.

## Still to implement

Drag-to-assign and modulation-depth rings, cable overlays, detailed graphical envelope/LFO editing, real waveform previews, source rename/bypass/collapse, full note sources, voice/glide controls, macro mappings, effect rack, additional DSP and host automation for arbitrary modules. These are not simulated controls. This milestone is a UI and workflow foundation, not a final instrument.

## Verification checklist

Windows CI must compile all native targets before a release is considered verified. In standalone and FL Studio, visually inspect minimum/default/max window sizes, scroll each rack independently, add/remove/duplicate modules, change each knob, listen to the correct graph changes, connect and disconnect edges in Routing, switch tabs, restore a patch from host state and confirm the rack reflects it, and test MIDI keys/panic. Check empty racks and maximum node count. Confirm the graph test suite still passes.

## Mockup alignment revision

The user's supplied layout is now the spatial reference for voice mode: narrow macro rail at left, approximately half-width generator/filter deck, and a right modulation column. The oscillator cards are landscape with the waveform between two control groups; the filter deck stays under them in an independent horizontal viewport. The modulation area contains a vertical source navigator on its left and a single scrollable editor stack to its right, ordered ENV, LFO, RAND. RAND is a full card in that stack; it is never pinned. The source navigator lists only these addable modulators, not macros or fixed note sources.

Exactly eight fixed-size source tiles span the right column directly below both modulation viewports, in the order Note, Velocity, Lift, Oct Note, Pressure, Slide, Stereo, Rand. They sit above the right-side performance deck; the keyboard spans the center and right columns underneath. The last tile (note Rand) is distinct from the addable RAND module. Only Note and Velocity are currently supported by the graph engine; other fixed sources are visibly disabled. The existing master controls remain functional and Glide is marked planned; no unsupported synth behavior is simulated.

The Rack demo now populates three oscillator cards, two filter cards, four macros, and ENV/LFO/RAND. Init remains unchanged. Original colors and controls remain VitaMod-owned; no Vital logo, preset names or art have been imported.

`vitamod_voice_layout_tests` validates the relative placement and containment of all fixed regions and exactly eight note tiles at minimum, default and maximum editor sizes. Native rendering and interactive scrolling still require a Windows visual smoke test.
