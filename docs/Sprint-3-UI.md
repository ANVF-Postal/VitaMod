# Sprint 3 — Voice workspace foundation

This draft layers a native JUCE editor over the Sprint 2 engine without changing DSP, patch encoding, dependency pins, brand assets, or license headers. The design is original, using a graphite surface, mint generator diagrams, violet modulation diagrams, amber filter diagrams, and distinct rounded panels. It follows the region structure in the v0.1 VitaMod product specification, rather than duplicating another product's UI.

## Try it

- Open the standalone or plug-in editor. Init remains a playable oscillator/envelope patch. Click **Rack demo** for multiple module types and a populated workspace.
- Add oscillators, low-pass filters, macros, envelopes, LFOs and random sources. The generator, macro and modulator racks scroll vertically; the filter rack and compact mod source navigator scroll horizontally. Each maintains its own scroll position on rack changes.
- Parameter knobs edit the existing graph and show static parameter-derived plots (not live audio scopes). A new oscillator connects to the first gain module or the output; a new filter or modulation source is initially unconnected. Duplicate copies parameter values but not cables. The context menu supports same-type reorder and removal.
- Click a modulation navigator button to locate its card. The hover tooltip shows the number of assignments. Click Route to inspect a module in the existing graph editor. Note and Velocity use existing engine sources; the six other note sources and Effects tab are explicitly disabled. The fixed performance row controls output, master attack and release, and MIDI keyboard.
- Routing preserves the Sprint 2 module/edge list, connection validation, patch copy/paste and feedback support.

## Still to implement

Drag-to-assign and modulation-depth rings, cable overlays, detailed graphical envelope/LFO editing, real waveform previews, source rename/bypass/collapse, full note sources, voice/glide controls, macro mappings, effect rack, additional DSP and host automation for arbitrary modules. These are not simulated controls. This milestone is a UI and workflow foundation, not a final instrument.

## Verification checklist

Windows CI must compile all native targets before a release is considered verified. In standalone and FL Studio, visually inspect minimum/default/max window sizes, scroll each rack independently, add/remove/duplicate modules, change each knob, listen to the correct graph changes, connect and disconnect edges in Routing, switch tabs, restore a patch from host state and confirm the rack reflects it, and test MIDI keys/panic. Check empty racks and maximum node count. Confirm the graph test suite still passes.
