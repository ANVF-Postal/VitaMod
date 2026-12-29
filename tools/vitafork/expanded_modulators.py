# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    c='src/common/'
    for bank,old in [('Envelopes',6),('Lfos',8),('RandomLfos',4)]:
        replace(c+'synth_constants.h',f'kNum{bank} = {old};',f'kNum{bank} = {old*2};')
    p='src/synthesis/modules/synth_voice_handler.cpp'
    replace(p,'kNumEnvelopes==6 && kNumLfos==8 && kNumRandomLfos==4',
            'kNumEnvelopes==12 && kNumLfos==16 && kNumRandomLfos==8')
    for arg in ('source','target','binding'):
        replace(c+'synth_base.cpp',f'vita_mod::controlSourceIndex({arg})-14',f'vita_mod::lfoSlot({arg})')
    # Old conversion passes may assume every historical slot exists.
    p=c+'load_save.cpp'
    s=read(p)
    a=s.index('json LoadSave::updateFromOldVersion(')
    b=s.index('bool LoadSave::jsonToState(',a)
    old=s[a:b]
    for name,count in [('Envelopes',6),('Lfos',8),('RandomLfos',4)]:
        old=old.replace('vital::kNum'+name,str(count))
    write(p,s[:a]+old+s[b:])
    replace(p,'''  for (const json& lfo : lfos) {
    LineGenerator* lfo_source''','''  for (const json& lfo : lfos) {
    if(i>=vital::kNumLfos) break;
    LineGenerator* lfo_source''')
    replace(p,'''    lfo_source->render();
    i++;
  }''','''    lfo_source->render();
    i++;
  }
  // Opening a shorter preset must not inherit another patch's extra curves.
  for(;i<vital::kNumLfos;++i) synth->getLfoSource(i)->initTriangle();''')
    # Keep the original six host automation positions. Higher selections
    # are preset-only and are never sent as an out-of-range host value.
    p='src/plugin/value_bridge.h'
    replace(p,'      span_ = details_.max - details_.min;', '''      if(name=="out_envelope" || name=="fx_envelope") details_.max=5.f;
      span_ = details_.max - details_.min;''')
    replace(p,'      return (synth_value - details_.min) / span_;','''      if((name_=="out_envelope" || name_=="fx_envelope") && synth_value>5.f) return 1.f;
      return (synth_value - details_.min) / span_;''')
    d='src/interface/editor_sections/'
    p=d+'synthesis_interface.cpp'
    replace(p,'  const int starts[]={0,8,14,22,26,36};','')
    replace(p,'for(int i=starts[group];i<starts[group+1];++i) {','for(int i=0;i<kControlSources;++i) if(sourceGroup(i)==group) {')
    replace(p,'    rack_synth_->valueChangedInternal(key,float(choice-1));','''    if(choice>vita_mod::kHostEnvelopes) rack_synth_->valueChanged(key,float(choice-1));
    else rack_synth_->valueChangedInternal(key,float(choice-1));''')
    p=d+'modulation_matrix.cpp'
    s=read(p)
    a=s.index('      int base=64*(i+1);')
    b=s.index('vita_mod::editRoute(next,route.cable,id%64)',a)+len('vita_mod::editRoute(next,route.cable,id%64)')
    s=s[:a]+s[a:b].replace('base=64*','base=128*').replace('id/64','id/128').replace('id%64','id%128')+s[b:]
    write(p,s)
