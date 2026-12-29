# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    # Keep native Vital's producer unchanged outside explicit patch routing.
    m='src/synthesis/modules/producers_module.'
    replace(m+'h','void preparePatch(int num_samples);','void preparePatch(int num_samples,bool has_sampler);')
    replace(m+'cpp','''void ProducersModule::preparePatch(int num_samples) {
    SynthModule::process(num_samples);
    getLocalProcessor(sampler_)->process(num_samples);''','''void ProducersModule::preparePatch(int num_samples,bool has_sampler) {
    SynthModule::process(num_samples);
    if(has_sampler) getLocalProcessor(sampler_)->process(num_samples);
    else {
      // Native FM/RM reads the raw output outside the graph scheduler.
      utils::zeroBuffer(sampler_->output(SampleModule::kRaw)->buffer,num_samples);
      utils::zeroBuffer(sampler_->output(SampleModule::kLevelled)->buffer,num_samples);
    }''')
    p='src/common/load_save.cpp'
    replace(p,'#include "modular_audio_plan.h"','#include "modular_audio_editor.h"')
    replace(p,'''    if (!vita_mod::decodePatchGraph(data["vitamod_audio_graph"], patch) ||
        !vita_mod::compileAudioPlan(patch.state(), plan))
      return false;''','''    if (!vita_mod::decodePatchGraph(data["vitamod_audio_graph"], patch)) return false;
    // Prior to 1.29 the editor implicitly added a disconnected sample player.
    if(compareVersionStrings(version,"1.29.0")<0) {
      bool changed=false;
      if(!vita_mod::editAudioSlot(patch,vita_mod::audioModule(vita_mod::Kind::Sampler),true,changed)) return false;
    }
    if(!vita_mod::compileAudioPlan(patch.state(), plan)) return false;''')
    base='src/common/synth_base.'
    replace(base+'h','    void resetRemovedModule','''    void resetRemovedSampler();
    void resetRemovedModule''')
    replace(base+'cpp','#include "synth_base.h"','''#include "synth_base.h"
#include "synth_oscillator.h"''')
    replace(base+'cpp','void SynthBase::resetRemovedModule','''void SynthBase::resetRemovedSampler() {
  for(auto& entry:controls_) {
    const auto& key=entry.first;
    if(key.compare(0,7,"sample_")!=0) continue;
    float initial=vital::Parameters::getDetails(key).default_value;
    if(entry.second->value()!=initial) valueChangedInternal(key,initial);
  }
  for(int i=0;i<vital::kNumOscillators;++i) {
    auto key="osc_"+std::to_string(i+1)+"_distortion_type";
    int mode=int(controls_.at(key)->value());
    if(mode==vital::SynthOscillator::kFmSample || mode==vital::SynthOscillator::kRmSample)
      valueChangedInternal(key,vital::SynthOscillator::kNone);
  }
  if(auto* sample=getSample()) {
    pauseProcessing(true);
    sample->init();
    sample->setLastBrowsedFile("");
    pauseProcessing(false);
  }
}

void SynthBase::resetRemovedModule''')
    h='src/interface/editor_sections/synthesis_interface.h'
    p=h[:-1]+'cpp'
    replace(h,'    std::unique_ptr<VoicePickerChoice> picker_types_[2];','''    void changeSampler(bool present,bool pin);
    void finishVoiceAdd(int id,bool from_picker,bool pinPicker,int old_header,int old_scroll);
    std::unique_ptr<VoicePickerChoice> picker_types_[3];''')
    replace(p,'  sample_grab->onStart=', '''  sample_grab->onContext=[this,sample_grab](const MouseEvent& e) {
    if(!patch_mode_) return;
    PopupItems options;
    options.addItem(1,"Remove sampler");
    auto revision=patch_revision_;
    showPopupSelector(sample_grab,e.getPosition(),options,[this,revision](int id) {
      if(id==1 && revision==patch_revision_) changeSampler(false,false);
    });
  };
  sample_grab->onStart=''')
    replace(p,'    auto& type=picker_types_[i];','''  }
  for(int i=0;i<3;++i) {
    auto& type=picker_types_[i];''')
    replace(p,'"Add oscillator from picker":"Add filter from picker"','"Add oscillator from picker":i==1?"Add filter from picker":"Add sampler from picker"')
    replace(p,'type->setText(i==0?"OSCILLATOR":"FILTER");','type->setText(i==0?"OSCILLATOR":i==1?"FILTER":"SAMPLER");')
    replace(p,'[this,i]{addVoiceModule(i==1,-1,true,true);};','[this,i]{if(i==2) changeSampler(true,true); else addVoiceModule(i==1,-1,true,true);};')
    replace(p,'[this,i]{addVoiceModule(i==1,-1,true);};','[this,i]{if(i==2) changeSampler(true,false); else addVoiceModule(i==1,-1,true);};')
    replace(p,'''  if(!editAudioSlot(graph,audioModule(Kind::Sampler),true,item)) return;
  changed=changed||item;''','')
    replace(p,'if(id==vital::kNumOscillators) return true;', '''if(id==vital::kNumOscillators)
    return !patch_mode_ || vita_mod::boundModule(visible_patch_,vita_mod::audioModule(vita_mod::Kind::Sampler))!=0;''')
    replace(p,'int bottom=picker_types_[1]->getBottom();','int bottom=picker_types_[patch_mode_?2:1]->getBottom();')
    replace(p,'''  for(int i=0;i<2;++i) {
    auto* b=picker_types_[i].get();
    bool show=picker_open_ && !animated;''','''  for(int i=0;i<3;++i) {
    auto* b=picker_types_[i].get();
    bool show=picker_open_ && !animated && (i<2 || patch_mode_);''')
    replace(p,'    bool available=freeVoiceSlot(i==1)>=0;', '''    if(i==2) {
      bool available=patch_mode_ && !voicePresent(vital::kNumOscillators);
      b->setEnabled(available);
      String text=available?"SAMPLER":"SAMPLER (IN RACK)";
      if(b->getButtonText()!=text) b->setText(text);
      continue;
    }
    bool available=freeVoiceSlot(i==1)>=0;''')
    replace(p,'picker_open_?2*(heading_+gap)','picker_open_?(patch_mode_?3:2)*(heading_+gap)')
    replace(p,'  if(from_picker && picker_open_ && !pinPicker) {','''  finishVoiceAdd(id,from_picker,pinPicker,old_header,old_scroll);
}

void SynthesisInterface::changeSampler(bool present,bool pin) {
  using namespace vita_mod;
  const int id=vital::kNumOscillators;
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!patch_mode_ || !gui || !rack_synth_ || drag_slot_>=0 || voicePresent(id)==present ||
     rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
  PatchGraph graph;
  bool changed=false;
  if(!graph.load(visible_patch_) || !editAudioSlot(graph,audioModule(Kind::Sampler),present,changed) || !changed) return;
  int header=add_module_->getY(), scroll=rack_viewport_.getViewPositionY();
  if(!publishPatch(graph.state(),false)) return;
  hidePatchDepth();
  picker_adding_=present && picker_open_;
  if(!pin) picker_extra_=0;
  if(present) {
    insertVoiceRackAfter(voice_order_,id,-1);
    saveVoiceOrder();
    rack_synth_->valueChangedInternal("sample_on",1.f);
    sample_section_->setAllValues(rack_synth_->getControls());
    sample_section_->setActive(true);
    sample_section_->reset();
  } else {
    std::vector<std::pair<std::string,std::string>> remove;
    for(auto* c:rack_synth_->getModulationConnections())
      if(c->destination_name.compare(0,7,"sample_")==0)
        remove.emplace_back(c->source_name,c->destination_name);
    for(const auto& c:remove) gui->disconnectModulation(c.first,c.second);
    rack_synth_->resetRemovedSampler();
    for(auto& osc:oscillators_) if(osc) osc->setAllValues(rack_synth_->getControls());
  }
  updateRackVisibility();
  if(present) finishVoiceAdd(id,true,pin,header,scroll);
  gui->notifyChange();
}

void SynthesisInterface::finishVoiceAdd(int id,bool from_picker,bool pinPicker,int old_header,int old_scroll) {
  if(from_picker && picker_open_ && !pinPicker) {''')
