# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    base='src/common/synth_base.'
    replace(base+'h','    void loadInitPreset();','''    void resetRemovedModule(bool filter,int slot);
    void loadInitPreset();''')
    replace(base+'cpp','void SynthBase::loadInitPreset() {','''void SynthBase::resetRemovedModule(bool filter,int slot) {
  if(slot<0 || slot>=(filter?vital::kNumFilters:vital::kNumOscillators)) return;
  const auto prefix=std::string(filter?"filter_":"osc_")+std::to_string(slot+1)+"_";
  for(auto& entry:controls_) {
    const auto& key=entry.first;
    if(key.compare(0,prefix.size(),prefix)!=0 || key==prefix+"rack_present") continue;
    float initial=key==prefix+"on"?0.f:vital::Parameters::getDetails(key).default_value;
    if(entry.second->value()!=initial) valueChangedInternal(key,initial);
  }
  if(!filter) if(auto* creator=getWavetableCreator(slot)) {
    pauseProcessing(true);
    creator->init();
    pauseProcessing(false);
  }
}

void SynthBase::loadInitPreset() {''')
    d='src/interface/editor_sections/'
    h=d+'synthesis_interface.h'
    p=d+'synthesis_interface.cpp'
    replace(h,'class SynthBase;','''#include "synth_button.h"
class SynthBase;

class VoicePickerChoice : public OpenGlToggleButton {
 public:
  using OpenGlToggleButton::OpenGlToggleButton;
  std::function<void()> onPinned;
  void mouseDown(const MouseEvent& e) override {
    pinned_=e.mods.isRightButtonDown();
    if(!pinned_) OpenGlToggleButton::mouseDown(e);
  }
  void mouseUp(const MouseEvent& e) override {
    if(!pinned_) { OpenGlToggleButton::mouseUp(e); return; }
    pinned_=false;
    if(isEnabled() && getLocalBounds().contains(e.getPosition()) && onPinned) onPinned();
  }
 private:
  bool pinned_=false;
};''')
    replace(h,'OpenGlToggleButton> picker_types_', 'VoicePickerChoice> picker_types_')
    replace(h,'bool from_picker=false);','bool from_picker=false,bool pinPicker=false);')
    replace(p,'type=std::make_unique<OpenGlToggleButton>(i==0?"Add oscillator','type=std::make_unique<VoicePickerChoice>(i==0?"Add oscillator')
    replace(p,'type->onClick=[this,i]', '''type->onPinned=[this,i]{addVoiceModule(i==1,-1,true,true);};
    type->onClick=[this,i]''')
    replace(p,'bool filter,int after,bool from_picker) {','bool filter,int after,bool from_picker,bool pinPicker) {')
    replace(p,'  picker_adding_=from_picker && picker_open_;','''  picker_adding_=from_picker && picker_open_;
  if(picker_adding_ && !pinPicker) picker_extra_=0;''')
    replace(p,'''  if(from_picker && picker_open_) {
    int target=''','''  if(!presence->getToggleState()) { picker_adding_=false; return; }
  const auto prefix=std::string(filter?"filter_":"osc_")+std::to_string((filter?id-kGenerators:id)+1)+"_";
  rack_synth_->valueChangedInternal(prefix+"on",1.f);
  if(auto* card=voiceCard(id)) {
    auto& controls=rack_synth_->getControls();
    if(filter) card->SynthSection::setAllValues(controls);
    card->setAllValues(controls);
    card->setActive(true);
  }
  if(from_picker && picker_open_ && !pinPicker) {
    rack_viewport_.setViewPosition(0,voiceCard(id)->getY());
  } else if(from_picker && picker_open_) {
    int target=''')
    replace(p,'''    // Reveal the expanded list once. Subsequent adds preserve the exact
    // header's on-screen position rather than jumping to the latest card.''','    // Reveal the expanded list once when opening the picker.')
    replace(p,'''    if(!presence->getToggleState()) return;
    if(auto* gui=''','''    if(!presence->getToggleState() || !rack_synth_) return;
    presence->setToggleState(false,sendNotificationSync);
    if(presence->getToggleState()) return;
    if(auto* gui=''')
    replace(p,'''      for(const auto& c:remove) gui->disconnectModulation(c.first,c.second);
    }
    presence->setToggleState(false,sendNotificationSync);''','''      for(const auto& c:remove) gui->disconnectModulation(c.first,c.second);
    }
    rack_synth_->resetRemovedModule(filter,slot);''')
    s=read(p)
    write(p,s[:s.index('static String patchFeedbackLabel')]+s[s.index('void SynthesisInterface::hidePatchDepth()'):])
    replace(p,'+patchFeedbackLabel(visible_patch_,c)','')
    replace(d+'modulation_manager.cpp','kDisconnect, "Remove"','kDisconnect, "Disconnect"')
    replace(p,'  if(add_target.module) options.addItem(30000,"Add graph modulation");','')
    replace(p,'''    if(vita_mod::parameterEndpoint(visible_patch_,matches[i].to.module,matches[i].to.port).module)
    {

      options.addItem(int(40000+i),"Scale depth: "+label);
    }
    options.addItem(int(i+1),"Disconnect "+label);
  }''','''    options.addItem(int(i+1),"Disconnect "+label);
    if(vita_mod::parameterEndpoint(visible_patch_,matches[i].to.module,matches[i].to.port).module)
      options.addItem(int(40000+i),"Scale depth: "+label);
  }
  if(add_target.module) options.addItem(30000,"Add graph modulation");''')
    replace(p,'  patch_overlay_->onConnect =','''  patch_overlay_->onDisconnect=[this](vita_mod::Cable cable) {
    if(!patch_mode_ || !rack_synth_ || rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
    vita_mod::PatchGraph graph;
    if(graph.load(visible_patch_) && vita_mod::disconnectAudioCables(graph,{cable}) &&
       publishPatch(graph.state())) hidePatchDepth();
  };
  patch_overlay_->onConnect =''')
