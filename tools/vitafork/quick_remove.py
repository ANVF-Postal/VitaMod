# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace):
    # Native projects retain their original routing when hiding the player.
    replace('src/common/synth_parameters.cpp','    static const ValueDetails terminal_envelopes[] = {','''    static const ValueDetails terminal_envelopes[] = {
      { "smp1_present", 0x011e01, 0.0, 1.0, 1.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "Sampler in rack", strings::kOffOnNames },''')
    m='src/synthesis/modules/producers_module.'
    replace(m+'h','      Value* sample_destination_;','      Value* sample_present_=nullptr;\n      Value* sample_destination_;')
    replace(m+'cpp','    sample_destination_ = createBaseControl','    sample_present_=createBaseControl("smp1_present");\n    sample_destination_ = createBaseControl')
    replace(m+'cpp','    getLocalProcessor(sampler_)->process(num_samples);','''    if(sample_present_->value()>.5f) getLocalProcessor(sampler_)->process(num_samples);
    else {
      utils::zeroBuffer(sampler_->output(SampleModule::kRaw)->buffer,num_samples);
      utils::zeroBuffer(sampler_->output(SampleModule::kLevelled)->buffer,num_samples);
    }''')
    d='src/interface/editor_sections/'
    replace(d+'rack_drag_ui.h','  std::function<void(const MouseEvent&)> onContext;', '  std::function<void(const MouseEvent&)> onContext,onMiddle;')
    replace(d+'rack_drag_ui.h','    started_=false; armed_=!e.mods.isPopupMenu();','''    if(e.mods.isMiddleButtonDown()) {
      started_=armed_=false;
      auto action=onMiddle;
      if(action) action(e);
      return;
    }
    started_=false; armed_=!e.mods.isPopupMenu();''')
    replace(d+'macro_knob_section.cpp','    grab->onContext = [this,grab,i]', '''    grab->onMiddle = [this,i](const MouseEvent&) { removeMacro(i); };
    grab->onContext = [this,grab,i]''')
    replace(d+'modulation_interface.cpp','  anchor->onContext=[this,anchor,button]', '''  if(button->getName()!="env_1")
    anchor->onMiddle=[this,button](const MouseEvent&){ removeModulator(button); };
  anchor->onContext=[this,anchor,button]''')
    h=d+'synthesis_interface.h'
    p=d+'synthesis_interface.cpp'
    replace(h,'    void showRemoveModule(Component* anchor, Point<int> position, bool filter, int slot);','''    std::unique_ptr<RackGrabHandle> sample_titles_[2];
    void bindRemoval(RackGrabHandle* handle,int id);
    void removeVoiceCard(int id);
    bool showSampleChoice() const { return patch_mode_ || !voicePresent(vital::kNumOscillators); }
''')
    s=read(p)
    import re
    for handle,slot in [('grip','kGenerators+i'),('grab','i'),('title','i')]:
        s,n=re.subn('    '+handle+r'->onContext=.*showRemoveModule.*', '    bindRemoval('+handle+('.get()' if handle=='title' else '')+','+slot+');',s)
        assert n==1
    a=s.index('    sample_grab->onContext=')
    b=s.index('    sample_grab->onStart=',a)
    s=s[:a]+'''    auto& title=sample_titles_[slot];
    title=std::make_unique<RackGrabHandle>(false,false);
    title->setMouseCursor(MouseCursor::NormalCursor);
    player->addAndMakeVisible(title.get());
    bindRemoval(sample_grab,vital::kNumOscillators+slot);
    bindRemoval(title.get(),vital::kNumOscillators+slot);
'''+s[b:]
    a=s.index('void SynthesisInterface::showRemoveModule(')
    b=s.index('    auto* presence=',a)
    c=s.index('  });\n}',b)
    s=s[:a]+'''void SynthesisInterface::bindRemoval(RackGrabHandle* handle,int id) {
  handle->onMiddle=[this,id](const MouseEvent& e) {
    if(drag_slot_>=0) return;
    if(patch_mode_ && patch_overlay_) {
      auto point=e.getEventRelativeTo(patch_overlay_.get()).position;
      if(patch_overlay_->consumeCableClick(point)) return;
    }
    removeVoiceCard(id);
  };
  handle->onContext=[this,id,handle](const MouseEvent& e) {
    PopupItems options;
    options.addItem(1,id>=kGenerators?"Remove filter":id>=vital::kNumOscillators?"Remove sampler":"Remove oscillator");
    auto revision=patch_revision_;
    showPopupSelector(handle,e.getPosition(),options,[this,id,revision](int action) {
      if(action==1 && revision==patch_revision_) removeVoiceCard(id);
    });
  };
}

void SynthesisInterface::removeVoiceCard(int id) {
    if(!rack_synth_ || drag_slot_>=0 || !voicePresent(id)) return;
    if(patch_mode_ && rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
    if(id>=vital::kNumOscillators && id<kGenerators) {
      changeSampler(false,false,id-vital::kNumOscillators);
      return;
    }
    bool filter=id>=kGenerators;
    int slot=filter?id-kGenerators:id;
'''+s[b:c]+s[c+5:]
    write(p,s)
    replace(p,'      oscillator_title_actions_[id]->toFront(false);','''      oscillator_title_actions_[id]->toFront(false);
    } else if(id<kGenerators) {
      auto& title=sample_titles_[id-vital::kNumOscillators];
      int w=std::max(1,int(card->findValue(Skin::kTitleWidth)));
      title->setBounds(0,w,w,std::max(1,r.h-w));
      title->toFront(false);''')
    replace(p,'legacy.generator_present[vital::kNumOscillators]=true;', 'legacy.generator_present[vital::kNumOscillators]=value("smp1_present")>.5f;')
    replace(p,'!=0 : slot==0;', '!=0 :\n        slot==0 && rack_synth_ && rack_synth_->getControls().at("smp1_present")->value()>.5f;')
    replace(p,'picker_types_[patch_mode_?2:1]', 'picker_types_[showSampleChoice()?2:1]')
    replace(p,'(i<2 || patch_mode_)','(i<2 || showSampleChoice())')
    replace(p,'bool available=patch_mode_ && (!voicePresent(vital::kNumOscillators) || !voicePresent(vital::kNumOscillators+1));','bool available=!voicePresent(vital::kNumOscillators) || (patch_mode_ && !voicePresent(vital::kNumOscillators+1));')
    replace(p,'picker_open_?(patch_mode_?3:2)','picker_open_?(showSampleChoice()?3:2)')
    replace(p,'''  if(!patch_mode_ || !gui || !rack_synth_ || drag_slot_>=0 || voicePresent(id)==present ||
     rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
  PatchGraph graph;
  bool changed=false;
  if(!graph.load(visible_patch_) || !editAudioSlot(graph,audioModule(Kind::Sampler,slot),present,changed) || !changed) return;
  int header=add_module_->getY(), scroll=rack_viewport_.getViewPositionY();
  if(!publishPatch(graph.state(),false)) return;''','''  if(!gui || !rack_synth_ || drag_slot_>=0 || voicePresent(id)==present) return;
  int header=add_module_->getY(), scroll=rack_viewport_.getViewPositionY();
  if(patch_mode_) {
    if(rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
    PatchGraph graph;
    bool changed=false;
    if(!graph.load(visible_patch_) || !editAudioSlot(graph,audioModule(Kind::Sampler,slot),present,changed) ||
       !changed || !publishPatch(graph.state(),false)) return;
  } else {
    if(slot!=0) return;
    rack_synth_->valueChangedInternal("smp1_present",present?1.f:0.f);
  }''')
    replace('src/standalone/main.cpp','#include "full_interface.h"','''#include "full_interface.h"
#include "synthesis_interface.h"
#include "synth_slider.h"''')
