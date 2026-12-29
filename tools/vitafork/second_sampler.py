# VitaMod contributors. GPL-3.0-or-later.
import re

def apply(read,write,replace):
    modules='src/synthesis/modules/'
    base='src/common/synth_base.'
    p='src/common/synth_parameters.cpp'
    replace(p,'    static const ValueDetails terminal_envelopes[]', '''    // Mirror Vital's control ranges under private patch-only names.
    for(int i=0;i<num_parameters;++i) {
      auto detail=parameter_list[i];
      if(detail.name.compare(0,7,"sample_")!=0) continue;
      detail.name="smp2_"+detail.name.substr(7);
      detail.display_name=std::string("SMP 2 ")+detail.display_name;
      detail.version_added=0x011e00;
      details_lookup_[detail.name]=detail;
      details_list_.push_back(&details_lookup_[detail.name]);
    }
    static const ValueDetails terminal_envelopes[]''')
    p=modules+'sample_module.h'
    replace(p,'      SampleModule();','      explicit SampleModule(bool second=false);')
    replace(p,'      SampleSource* sampler_;','      bool second_;\n      SampleSource* sampler_;')
    p=modules+'sample_module.cpp'
    replace(p,'SampleModule::SampleModule() :','SampleModule::SampleModule(bool second) :')
    replace(p,'    sampler_ = new SampleSource();','    second_=second;\n    sampler_ = new SampleSource();')
    replace(p,'    on_ = createBaseControl','    std::string prefix=second_?"smp2_":"sample_";\n    on_ = createBaseControl')
    write(p,read(p).replace('Control("sample_', 'Control(prefix+"'))
    p=modules+'producers_module.h'
    replace(p,'      SampleModule* sampler_;','      SampleModule* second_sampler_;\n      SampleModule* sampler_;')
    replace(p,'      Sample* getSample()', '''      Sample* getSecondSample() { return second_sampler_->getSample(); }
      Output* secondPhaseOutput() { return second_sampler_->getPhaseOutput(); }
      Sample* getSample()''')
    for ext in ['h','cpp']:
        replace(modules+'producers_module.'+ext,'preparePatch(int num_samples,bool has_sampler)','preparePatch(int num_samples,bool has_sampler,bool second)')
    p=modules+'producers_module.cpp'
    replace(p,'    sampler_->enable(false);','''    sampler_->enable(false);
    second_sampler_=new SampleModule(true);
    addSubmodule(second_sampler_);
    addProcessor(second_sampler_);
    second_sampler_->enable(false);''')
    replace(p,'    sampler_->useInput(input(kMidi), SampleModule::kMidi);','''    sampler_->useInput(input(kMidi), SampleModule::kMidi);
    createBaseControl("smp2_destination");
    second_sampler_->useInput(input(kReset),SampleModule::kReset);
    second_sampler_->useInput(input(kNoteCount),SampleModule::kNoteCount);
    second_sampler_->useInput(input(kMidi),SampleModule::kMidi);''')
    replace(p,'    if(has_sampler) getLocalProcessor', '''    if(second) getLocalProcessor(second_sampler_)->process(num_samples);
    if(has_sampler) getLocalProcessor''')
    replace(p,'    return slot==kNumOscillators ?', '''    if(slot==kNumOscillators+1) return second_sampler_->output(SampleModule::kLevelled)->buffer;
    return slot==kNumOscillators ?''')
    p=modules+'synth_voice_handler.h'
    replace(p,'slot-kNumOscillators-1','slot-vita_mod::AudioPlan::kGenerators')
    replace(p,'      Sample* getSample()', '''      Sample* getSecondSample() { return producers_->getSecondSample(); }
      Sample* getSample()''')
    replace(modules+'synth_voice_handler.cpp','    createStatusOutput("sample_phase",','''    createStatusOutput("smp2_phase", producers_->secondPhaseOutput());
    createStatusOutput("sample_phase",''')
    engine='src/synthesis/synth_engine/sound_engine.'
    replace(engine+'h','      Sample* getSample();','      Sample* getSecondSample();\n      Sample* getSample();')
    replace(engine+'cpp','  Sample* SoundEngine::getSample() {','''  Sample* SoundEngine::getSecondSample() {
    return voice_handler_->getSecondSample();
  }
  Sample* SoundEngine::getSample() {''')
    replace('src/synthesis/effects_engine/sound_engine.h','      Sample* getSample();','      Sample* getSecondSample() { return nullptr; }\n      Sample* getSample();')
    replace(base+'h','    vital::Sample* getSample();','    vital::Sample* getSecondSample();\n    vital::Sample* getSample();')
    replace(base+'cpp','vital::Sample* SynthBase::getSample() {','''vital::Sample* SynthBase::getSecondSample() { return engine_->getSecondSample(); }
vital::Sample* SynthBase::getSample() {''')
    replace(base+'cpp','    engine_->getSample()->init();','    engine_->getSample()->init();\n    if(getSecondSample()) getSecondSample()->init();')
    replace(base+'h','void resetRemovedSampler();','void resetRemovedSampler(bool second=false);')
    replace(base+'cpp','void SynthBase::resetRemovedSampler() {','''void SynthBase::resetRemovedSampler(bool second) {
  const std::string prefix=second?"smp2_":"sample_";''')
    replace(base+'cpp','key.compare(0,7,"sample_")','key.compare(0,prefix.size(),prefix)')
    replace(base+'cpp','  for(int i=0;i<vital::kNumOscillators;++i) {\n    auto key="osc_"','  if(!second) for(int i=0;i<vital::kNumOscillators;++i) {\n    auto key="osc_"')
    replace(base+'cpp','if(auto* sample=getSample())','if(auto* sample=second?getSecondSample():getSample())')
    p='src/common/load_save.cpp'
    replace(p,'  data["settings"] = settings_data;\n  vita_mod::GraphState graph;', '  vita_mod::GraphState graph;')
    replace(p,'    data["vitamod_audio_graph"] = vita_mod::encodePatchGraph<json>(graph);','''    data["vitamod_audio_graph"] = vita_mod::encodePatchGraph<json>(graph);
  if(vita_mod::boundModule(graph,vita_mod::audioModule(vita_mod::Kind::Sampler,1)) && synth->getSecondSample())
    settings_data["smp2_asset"]=synth->getSecondSample()->stateToJson();
  data["settings"] = settings_data;''')
    replace(p,'  loadSample(synth, sample);','''  loadSample(synth, sample);
  if(auto* second=synth->getSecondSample()) {
    second->setLastBrowsedFile("");
    if(has_graph && vita_mod::boundModule(patch.state(),vita_mod::audioModule(vita_mod::Kind::Sampler,1)) &&
       settings.count("smp2_asset")) second->jsonToState(settings["smp2_asset"]);
    else second->init();
  }''')
    d='src/interface/editor_sections/'
    viewer='src/interface/editor_components/sample_viewer.'
    replace(viewer+'h','    void setSample(', '    bool second_player=false;\n    void setSample(')
    replace(viewer+'cpp','getStatusOutput("sample_phase")','getStatusOutput(second_player?"smp2_phase":"sample_phase")')
    replace(d+'sample_section.h','    SampleSection(String name);','    SampleSection(String name,bool second=false);')
    replace(d+'sample_section.h','    vital::Sample* sample_;','    std::string binding_;\n    vital::Sample* sample_;')
    p=d+'sample_section.cpp'
    replace(p,'SampleSection::SampleSection(String name) :','SampleSection::SampleSection(String name,bool second) :')
    replace(p,'sample_(nullptr) {','binding_(second?"smp2_":"sample_"), sample_(nullptr) {')
    replace(p,'  sample_viewer_ = std::make_unique<SampleViewer>();','''  sample_viewer_ = std::make_unique<SampleViewer>();
  sample_viewer_->second_player=second;''')
    replace(p,'sample_ = parent->getSynth()->getSample();','sample_ = sample_viewer_->second_player?parent->getSynth()->getSecondSample():parent->getSynth()->getSample();')
    write(p,re.sub(r'"sample_(transpose_quantize|transpose|tune|level|pan|destination|keytrack|random_phase|loop|bounce|on)"',r'binding_+"\1"',read(p)))
    h=d+'synthesis_interface.h'
    replace(h,'kGenerators=vital::kNumOscillators+1','kGenerators=vital::kNumOscillators+2')
    replace(h,'      return index==vital::kNumOscillators ?', '''      if(index==vital::kNumOscillators+1) return second_sample_.get();
      return index==vital::kNumOscillators ?''')
    replace(h,'    std::unique_ptr<SampleSection> sample_section_;','    std::unique_ptr<SampleSection> sample_section_,second_sample_;')
    replace(h,'void changeSampler(bool present,bool pin);','void changeSampler(bool present,bool pin,int slot=-1);')
    p=d+'synthesis_interface.cpp'
    s=read(p)
    a=s.index('  sample_section_ = std::make_unique<SampleSection>')
    b=s.index('\n',s.index('  sample_grab->onDrop=',a))
    body=s[a:b].replace('sample_section_', 'player').replace('("SMP")','(slot?"SMP 2":"SMP 1",slot!=0)')
    body=body.replace('  player->addListener(this);','  if(!slot) player->addListener(this);')
    body=body.replace('[this,sample_grab]', '[this,sample_grab,slot]').replace('[this,revision]', '[this,revision,slot]').replace('changeSampler(false,false)','changeSampler(false,false,slot)').replace('[this](Point<int> screen){beginVoiceDrag(vital::kNumOscillators,','[this,slot](Point<int> screen){beginVoiceDrag(vital::kNumOscillators+slot,')
    write(p,s[:a]+'''  for(int slot=0;slot<2;++slot) {
    auto& player=slot?second_sample_:sample_section_;
'''+ '\n'.join('  '+line for line in body.splitlines())+'\n  }'+s[b:])
    replace(p,'  if(sample_section_) sample_section_->setCableRoutingMode(active);','''  if(sample_section_) sample_section_->setCableRoutingMode(active);
  if(second_sample_) second_sample_->setCableRoutingMode(true);''')
    replace(p,'drag_slot_==vital::kNumOscillators?audioModule(Kind::Sampler):','drag_slot_>=vital::kNumOscillators?audioModule(Kind::Sampler,drag_slot_-vital::kNumOscillators):')
    replace(p,'''  if(sample_section_ && sample_section_->isVisible() && rack_content_.isParentOf(sample_section_.get())) {
    auto* editor=sample_section_.get(); auto owner=''','''  for(int slot=0;slot<2;++slot) {
    auto* editor=slot?second_sample_.get():sample_section_.get();
    if(!editor || !editor->isVisible() || !rack_content_.isParentOf(editor)) continue;
    auto owner=''')
    replace(p,'add(boundModule(visible_patch_,audioModule(Kind::Sampler)),','add(boundModule(visible_patch_,audioModule(Kind::Sampler,slot)),')
    replace(p,'''  if(id==vital::kNumOscillators)
    return !patch_mode_ || vita_mod::boundModule(visible_patch_,vita_mod::audioModule(vita_mod::Kind::Sampler))!=0;''','''  if(id>=vital::kNumOscillators && id<kGenerators) {
    int slot=id-vital::kNumOscillators;
    return patch_mode_ ? vita_mod::boundModule(visible_patch_,vita_mod::audioModule(vita_mod::Kind::Sampler,slot))!=0 : slot==0;
  }''')
    replace(p,'id==vital::kNumOscillators?sampler_height_', 'id>=vital::kNumOscillators?sampler_height_')
    replace(p,'''void SynthesisInterface::changeSampler(bool present,bool pin) {
  using namespace vita_mod;
  const int id=vital::kNumOscillators;''','''void SynthesisInterface::changeSampler(bool present,bool pin,int slot) {
  using namespace vita_mod;
  if(present) slot=voicePresent(vital::kNumOscillators)?1:0;
  if(slot<0 || slot>1) return;
  const int id=vital::kNumOscillators+slot;
  auto* player=slot?second_sample_.get():sample_section_.get();
  const std::string prefix=slot?"smp2_":"sample_";''')
    replace(p,'editAudioSlot(graph,audioModule(Kind::Sampler),present','editAudioSlot(graph,audioModule(Kind::Sampler,slot),present')
    replace(p,'valueChangedInternal("sample_on",1.f)','valueChangedInternal(prefix+"on",1.f)')
    replace(p,'''    sample_section_->setAllValues(rack_synth_->getControls());
    sample_section_->setActive(true);
    sample_section_->reset();''','''    player->setAllValues(rack_synth_->getControls());
    player->setActive(true);
    player->reset();''')
    replace(p,'destination_name.compare(0,7,"sample_")','destination_name.compare(0,prefix.size(),prefix)')
    replace(p,'rack_synth_->resetRemovedSampler();','rack_synth_->resetRemovedSampler(slot!=0);')
    replace(p,'bool available=patch_mode_ && !voicePresent(vital::kNumOscillators);','bool available=patch_mode_ && (!voicePresent(vital::kNumOscillators) || !voicePresent(vital::kNumOscillators+1));')
    replace(p,'"SAMPLER (IN RACK)"','"SAMPLER (2/2)"')
    replace('src/standalone/main.cpp','#include "macro_rack_test.h"','#include "macro_rack_test.h"\n#include "sample_source.h"')
    # Check the new embedded payload before touching live controls or waveforms.
    replace('src/common/load_save.cpp','    if(!vita_mod::compileAudioPlan(patch.state(), plan)) return false;', '''    if(!vita_mod::compileAudioPlan(patch.state(), plan)) return false;
    if(plan.instances[vita_mod::AudioPlan::kOscillators+1]) {
      auto& asset=data["settings"]["smp2_asset"];
      if(!asset.is_object() || !asset["length"].is_number_integer() ||
         !asset["sample_rate"].is_number_integer() || !asset["name"].is_string()) return false;
      double frames=asset["length"].get<double>(), rate=asset["sample_rate"].get<double>();
      if(frames<4 || frames>17640000 || rate<1 || rate>2147483647) return false;
      auto validChannel=[&](const char* key) {
        if(!asset[key].is_string()) return false;
        auto encoded=asset[key].get<std::string>();
        size_t bytes=size_t(frames)*2;
        if(encoded.size()!=4*((bytes+2)/3)) return false;
        MemoryOutputStream stream;
        return Base64::convertFromBase64(stream,String(encoded)) && stream.getDataSize()==bytes;
      };
      if(!validChannel("samples") || (asset.count("samples_stereo") && !validChannel("samples_stereo"))) return false;
    }''')
    replace('src/interface/editor_sections/synthesis_interface.cpp',
            'if(i!=vital::kNumOscillators && voicePresent(i)) ++used;',
            'if((i<vital::kNumOscillators || i>=kGenerators) && voicePresent(i)) ++used;')
