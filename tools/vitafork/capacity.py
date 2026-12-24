# VitaMod contributors. GPL-3.0-or-later.
"""Connect the host binding pools to the prepared synth and the editor."""
import re


def apply(write, replace, modular):
    header = (modular / "voice_capacity.h").read_text(encoding="utf-8")
    write("src/common/voice_capacity.h", header)
    oscillators = int(re.search(r'kOscillatorCapacity\s*=\s*(\d+)', header).group(1))
    filters = int(re.search(r'kFilterCapacity\s*=\s*(\d+)', header).group(1))
    assert oscillators >= 9 and filters >= 5
    p = "src/common/synth_constants.h"
    replace(p, '#include "value.h"', '#include "value.h"\n#include "voice_capacity.h"')
    replace(p, 'kNumOscillators = 8;', 'kNumOscillators = vita_mod::kOscillatorCapacity;')
    replace(p, 'kNumFilters = 4;', 'kNumFilters = vita_mod::kFilterCapacity;')

    # Parameter order is (version_added, name). Keep all original versions
    # intact, including presence switches, and append only the new bindings.
    p = "src/common/synth_parameters.cpp"
    replace(p, 'constexpr int kDynamicRackVersion = 0x010200;', '''constexpr int kDynamicRackVersion = 0x010200;
    constexpr int kExpandedPoolVersion = 0x011400;''')
    replace(p, 'kOscNamePrefix, kDynamicRackVersion);',
            'kOscNamePrefix, osc<8?kDynamicRackVersion:kExpandedPoolVersion);', 2)
    replace(p, 'kFilterNamePrefix, kModularFilterVersion);',
            'kFilterNamePrefix, filter<4?kModularFilterVersion:kExpandedPoolVersion);', 2)

    p = "src/interface/editor_sections/modulation_matrix.cpp"
    for key, label, old, limit in [('osc','Oscillator',8,oscillators),('filter','Filter',4,filters)]:
        entries = [f'    {{ "{key}_{i}_", "{label} {i}", true }},' for i in range(old, limit + 1)]
        replace(p, entries[0], '\n'.join(entries))

    p = "src/interface/editor_sections/filter_section.cpp"
    replace(p, '  float input_height = (knob_section_height - 2 * (widget_margin + internal_margin)) / 3.0f;',
            '''  constexpr int rows=(vital::kNumOscillators+3)/4+1;
  int input_height=std::max(1,(knob_section_height-2*widget_margin-(rows-1)*internal_margin)/rows);''')
    replace(p,'  int other_y = knob_y + (knob_section_height - input_height) / 2.0f;', '')
    replace(p,'i < 4 ? osc_y : other_y','osc_y+(i/4)*(input_height+internal_margin)')

    p = "src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,'encodeVoiceRack(voice_order_)','encodeVoiceRack(voice_order_,kGenerators)')
    replace(p,'    if(id<kGenerators) generators.push_back(id);',
            '''    if(id<kGenerators) {
      // The split legacy order reserves character 9 for the sampler.
      if(id<8) generators.push_back(id);
      else if(id==vital::kNumOscillators) generators.push_back(8);
    }''')

    p = "src/standalone/main.cpp"
    test = (modular / "voice_capacity_test.inc").read_text(encoding="utf-8")
    anchor = '          ok=ok&&warp_ok;'
    replace(p, anchor, anchor + '\n' + test)
