# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    d='src/interface/editor_sections/'
    p=d+'oscillator_section.cpp'
    for label in ['distortion_type_text_', 'spectral_morph_type_text_']:
        anchor='  addOpenGlComponent('+label+'.get());'
        replace(p,anchor,anchor+'\n  '+label+'->setScissor(true);')
    replace('src/synthesis/modules/producers_module.h','      Sample* getSecondSample()', '''      Output* sampleModulationOutput(bool second) {
        return (second?second_sampler_:sampler_)->output(SampleModule::kRaw);
      }
      Sample* getSecondSample()''')
    # IDs are looked up at menu-open time and checked again before committing.
    replace(d+'oscillator_section.h','    void setCableRoutingMode(bool enabled);','''    void setCableRoutingMode(bool enabled);
    std::function<uint64_t(int)> playerId;
    std::function<int()> selectedPlayer;
    std::function<bool(int,uint64_t)> choosePlayer;
    void refreshWarpLabel();''')
    replace(p,'      options.addItem(i, getDistortionMenuString(i, index_).toStdString());','''      if(playerId && (i==vital::SynthOscillator::kFmSample || i==vital::SynthOscillator::kRmSample)) {
        for(int slot=0;slot<2;++slot) if(players[slot])
          options.addItem(i+100*(slot+1),std::string(i==vital::SynthOscillator::kFmSample?"FM from SMP ":"RM from SMP ")+std::to_string(slot+1));
      } else options.addItem(i, getDistortionMenuString(i, index_).toStdString());''')
    replace(p,'    for (int i = 0; i < vital::SynthOscillator::kNumDistortionTypes; ++i) {','''    const uint64_t players[2]={playerId?playerId(0):0,playerId?playerId(1):0};
    for (int i = 0; i < vital::SynthOscillator::kNumDistortionTypes; ++i) {''')
    replace(p,'    showPopupSelector(this, position, options, [=](int selection) { setDistortionSelected(selection); });','''    showPopupSelector(this, position, options, [=](int selection) {
      if(selection<0) return;
      if(selection>=100) {
        int slot=selection/100-1;
        if(slot>1 || !choosePlayer || !choosePlayer(slot,players[slot])) return;
        selection%=100;
      }
      setDistortionSelected(selection);
    });''')
    replace(p,'  distortion_type_text_->setText(getDistortionString(current_distortion_type_, index_));','''  refreshWarpLabel();
}

void OscillatorSection::refreshWarpLabel() {
  using Osc=vital::SynthOscillator;
  if(selectedPlayer && (current_distortion_type_==Osc::kFmSample || current_distortion_type_==Osc::kRmSample)) {
    String label=current_distortion_type_==Osc::kFmSample?"FM <- SMP ":"RM <- SMP ";
    distortion_type_text_->setText(label+String(selectedPlayer()+1));
  } else distortion_type_text_->setText(getDistortionString(current_distortion_type_, index_));''')
    replace(p,'  current_distortion_type_ = selection;', '''  using Osc=vital::SynthOscillator;
  if((selection==Osc::kFmSample || selection==Osc::kRmSample) && playerId && choosePlayer && selectedPlayer) {
    int slot=selectedPlayer();
    if(!playerId(slot)) slot=1-slot;
    if(!playerId(slot)) {
      // Arrow navigation skips sample modes in a rack without a player.
      int count=Osc::kNumDistortionTypes;
      int direction=(current_distortion_type_+1)%count==selection?1:-1;
      selection=(selection+direction+count)%count;
    } else if(!choosePlayer(slot,playerId(slot))) return;
  }
  current_distortion_type_ = selection;''')
    p=d+'synthesis_interface.cpp'
    replace(p,'    oscillators_[i]->setCableRoutingMode(patch_mode_);','''    auto* editor=oscillators_[i].get();
    editor->playerId=[this](int slot)->uint64_t {
      if(!patch_mode_) return slot==0 && voicePresent(vital::kNumOscillators)?1:0;
      return vita_mod::boundModule(visible_patch_,vita_mod::audioModule(vita_mod::Kind::Sampler,slot));
    };
    editor->selectedPlayer=[this,i] {
      if(!patch_mode_) return 0;
      auto second=vita_mod::boundModule(visible_patch_,vita_mod::audioModule(vita_mod::Kind::Sampler,1));
      if(second) for(const auto& node:visible_patch_.modules)
        if(node.host_binding=="osc_"+std::to_string(i+1) && node.sample_source==second) return 1;
      return 0;
    };
    editor->choosePlayer=[this,i,editor](int slot,uint64_t id) {
      if(!id || editor->playerId(slot)!=id) return false;
      if(!patch_mode_) return slot==0;
      if(!rack_synth_ || rack_synth_->modularGraphRevision()!=observed_graph_revision_) return false;
      auto state=visible_patch_;
      for(auto& node:state.modules) if(node.host_binding=="osc_"+std::to_string(i+1)) {
        if(node.sample_source==id) return true;
        node.sample_source=id;
        return publishPatch(state);
      }
      return false;
    };
    oscillators_[i]->setCableRoutingMode(patch_mode_);''')
    replace(p,'  for (auto& oscillator:oscillators_) if(oscillator) oscillator->setCableRoutingMode(active);','''  for (auto& oscillator:oscillators_) if(oscillator) {
    oscillator->setCableRoutingMode(active);
    oscillator->refreshWarpLabel();
  }''')
    replace(p,'  if(present) slot=voicePresent(vital::kNumOscillators)?1:0;', '''  uint64_t second_users=0;
  if(!present && patch_mode_) {
    AudioPlan plan;
    if(!compileAudioPlan(visible_patch_,plan)) return;
    second_users=plan.second_sampler_mask;
  }
  if(present) slot=voicePresent(vital::kNumOscillators)?1:0;''')
    replace(p,'rack_synth_->resetRemovedSampler(slot!=0);','rack_synth_->resetRemovedSampler(slot!=0,second_users);')
    replace('src/common/synth_base.h','void resetRemovedSampler(bool second=false);','void resetRemovedSampler(bool second=false,uint64_t second_users=0);')
    replace('src/common/synth_base.cpp','void SynthBase::resetRemovedSampler(bool second) {','void SynthBase::resetRemovedSampler(bool second,uint64_t second_users) {')
    replace('src/common/synth_base.cpp','  if(!second) for(int i=0;i<vital::kNumOscillators;++i) {','''  for(int i=0;i<vital::kNumOscillators;++i) {
    if(bool(second_users&(1ull<<i))!=second) continue;''')
