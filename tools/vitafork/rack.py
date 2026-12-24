# VitaMod contributors. GPL-3.0-or-later.

def apply(read, write, replace, body, modular):
    # Unified presentation rack: immutable host/DSP bindings, independent layout order.
    for file in ["voice_rack_layout.h","voice_rack_test.h"]:
        write("src/common/"+file,(modular/file).read_text())
    p="src/common/synth_base.h"
    replace(p,'    void setFilterRackOrder(const String& order) { save_info_["vitamod_filter_order"]=order; }','''    void setFilterRackOrder(const String& order) { save_info_["vitamod_filter_order"]=order; }
    String getVoiceRackOrder() const {
      auto it=save_info_.find("vitamod_voice_order");
      return it==save_info_.end()?String():it->second;
    }
    void setVoiceRackOrder(const String& order) { save_info_["vitamod_voice_order"]=order; }''')
    p="src/common/load_save.cpp"
    replace(p,'  data["vitamod_filter_order"] = synth->getFilterRackOrder().toStdString();','''  data["vitamod_filter_order"] = synth->getFilterRackOrder().toStdString();
  data["vitamod_voice_order"] = synth->getVoiceRackOrder().toStdString();''')
    replace(p,'  state["vitamod_filter_order"] = data.count','''  state["vitamod_voice_order"] = data.count("vitamod_voice_order") && data["vitamod_voice_order"].is_string()
      ? String(data["vitamod_voice_order"].get<std::string>()) : String();
  state["vitamod_filter_order"] = data.count''')
    replace(p,'  save_info["vitamod_filter_order"] = "1234";','''  save_info["vitamod_filter_order"] = "1234";
  save_info["vitamod_voice_order"] = "";''')
    p="src/interface/editor_sections/synthesis_interface.h"
    replace(p,'#include "rack_drag_ui.h"','#include "rack_drag_ui.h"\n#include "voice_rack_layout.h"')
    s=read(p); a=s.index('    std::vector<int> oscillator_order_'); b=s.index('    void refreshPatchMode();',a)
    s=s[:a]+'''    enum { kGenerators=vital::kNumOscillators+1, kVoiceCards=kGenerators+vital::kNumFilters };
    std::vector<int> voice_order_,drag_order_;
    int drag_slot_=-1,heading_=16,dock_height_=1,sampler_height_=1,osc_height_=1,filter_height_=1;
    bool drag_held_=false;
    Point<int> drag_pointer_,drag_offset_;
    RackDragBackdrop voice_backing_;
    std::unique_ptr<OpenGlToggleButton> half_add_[vital::kNumFilters];
    int half_after_[vital::kNumFilters]={};
    std::unique_ptr<OpenGlToggleButton> enable_patching_;
    SynthSection* generatorAt(int index) const {
      return index==vital::kNumOscillators ? static_cast<SynthSection*>(sample_section_.get()) :
                                            static_cast<SynthSection*>(oscillators_[index].get());
    }
    SynthSection* voiceCard(int id) const;
    bool voicePresent(int id) const;
    std::vector<int> visibleVoiceOrder() const;
    std::vector<int> voiceHeights() const;
    void loadVoiceOrder();
    void saveVoiceOrder();
    int freeVoiceSlot(bool filter) const;
    void showVoiceAdd(Component* anchor,int after,bool half_only);
    Rectangle<int> terminalCard(int i);
    void layoutVoiceCards(const std::vector<int>& order,bool animated);
    void beginVoiceDrag(int id,Point<int> screen);
    void tickVoiceDrag();
    void dropVoiceDrag(Point<int> screen);
    void commitVoiceDrag();
    void cancelVoiceDrag();
'''+s[b:]
    s=s.replace('    std::unique_ptr<OpenGlToggleButton> add_filter_;\n','').replace('add_oscillator_','add_module_')
    s=s.replace('Rectangle<int> patch_panel_; // end-of-list terminal geometry, in filter content coordinates','Rectangle<int> patch_panel_; // pinned terminal content bounds')
    for a,b in [('generator_content_','rack_content_'),('filter_content_','dock_content_'),('generator_viewport_','rack_viewport_'),('filter_viewport_','dock_viewport_'),('generator_scroll_','rack_scroll_'),('filter_scroll_','dock_scroll_')]: s=s.replace(a,b)
    write(p,s)
    p="src/interface/editor_sections/synthesis_interface.cpp"
    s=read(p)
    # Reparent all processor cards and otherwise keep the old terminal viewport.
    s=s.replace('filter_content_.addAndMakeVisible(filter_section_','generator_content_.addAndMakeVisible(filter_section_').replace('filter_content_.addAndMakeVisible(editor.get());','generator_content_.addAndMakeVisible(editor.get());').replace('filter_content_.addAndMakeVisible(filter_presence_[i].get());','generator_content_.addAndMakeVisible(filter_presence_[i].get());')
    a=s.index('  oscillator_order_=',s.index('SynthesisInterface::SynthesisInterface')); b=s.index('  addAndMakeVisible(generator_viewport_);',a)
    s=s[:a]+'  loadVoiceOrder();\n'+s[b:]
    s=s.replace('addOpenGlComponent(&oscillator_backing_);\n  oscillator_backing_.lower();','addOpenGlComponent(&voice_backing_);\n  voice_backing_.lower();').replace('  addOpenGlComponent(&filter_backing_);\n  filter_backing_.lower();\n','')
    s=s.replace('beginOscillatorDrag(i,screen)','beginVoiceDrag(i,screen)').replace('beginOscillatorDrag(vital::kNumOscillators,screen)','beginVoiceDrag(vital::kNumOscillators,screen)').replace('dragOscillator(screen)','if(drag_held_) drag_pointer_=screen').replace('dropOscillator(screen)','dropVoiceDrag(screen)')
    s=s.replace('beginFilterDrag(i,screen)','beginVoiceDrag(kGenerators+i,screen)').replace('dragFilter(screen)','if(drag_held_) drag_pointer_=screen').replace('dropFilter(screen)','dropVoiceDrag(screen)')
    a=s.index('  add_oscillator_ ='); b=s.index('  for (int i = 0; i < vital::kNumFilters;',a)
    s=s[:a]+'''  add_module_=std::make_unique<OpenGlToggleButton>("Add voice module");
  add_module_->setLookAndFeel(TextLookAndFeel::instance());
  add_module_->setText("+ ADD MODULE");
  add_module_->setClickingTogglesState(false);
  generator_content_.addAndMakeVisible(add_module_.get());
  addOpenGlComponent(add_module_->getGlComponent());
  add_module_->onClick=[this]{showVoiceAdd(add_module_.get(),-1,false);};
'''+s[b:]
    a=s.index('  add_filter_='); b=s.index('  for(int i=0;i<2;++i) {\n    terminal_env_',a)
    s=s[:a]+'''  for(int i=0;i<vital::kNumFilters;++i) {
    auto& button=half_add_[i];
    button=std::make_unique<OpenGlToggleButton>("Add half-width module "+String(i));
    button->setText("+"); button->setLookAndFeel(TextLookAndFeel::instance());
    button->setClickingTogglesState(false);
    button->setTooltip("Add a half-width module here");
    generator_content_.addAndMakeVisible(button.get()); addOpenGlComponent(button->getGlComponent());
    button->onClick=[this,i]{showVoiceAdd(half_add_[i].get(),half_after_[i],true);};
    button->setVisible(false); button->getGlComponent()->setVisible(false);
  }
  enable_patching_=std::make_unique<OpenGlToggleButton>("Enable patch routing");
  enable_patching_->setText("ENABLE PATCH MODE");
  enable_patching_->setLookAndFeel(TextLookAndFeel::instance());
  enable_patching_->setClickingTogglesState(false);
  filter_content_.addAndMakeVisible(enable_patching_.get()); addOpenGlComponent(enable_patching_->getGlComponent());
  enable_patching_->onClick=[this]{activatePatchMode();};
'''+s[b:]
    s=s.replace('  oscillator_drag_.cancel([this](int i){return generatorAt(i);},oscillator_backing_);\n  filter_drag_.cancel([this](int i){return filterAt(i);},filter_backing_);','  if(drag_slot_>=0) voiceCard(drag_slot_)->setAlwaysOnTop(false);\n  voice_backing_.lower();')
    a=s.index('  cancelOscillatorDrag();',s.index('void SynthesisInterface::setAllValues')); b=s.index('  setting_patch_values_ = true;',a)
    s=s[:a]+'  cancelVoiceDrag();\n  loadVoiceOrder();\n'+s[b:]
    s=s.replace('if(oscillator_drag_.active() || filter_drag_.active()) startTimerHz(60);','if(drag_slot_>=0) startTimerHz(60);')
    s=s.replace('  if(!isShowing() && oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); resized(); }\n  if(!isShowing() && filter_drag_.active()) { commitFilterOrder(); cancelFilterDrag(); resized(); }','  if(!isShowing() && drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); resized(); }')
    s=s.replace('  if(oscillator_drag_.active()) { tickOscillatorDrag(); return; }\n  if(filter_drag_.active()) { tickFilterDrag(); return; }','  if(drag_slot_>=0) { tickVoiceDrag(); return; }')
    a=s.index('void SynthesisInterface::beginOscillatorDrag('); b=s.index('void SynthesisInterface::showRemoveModule(',a)
    s=s[:a]+(modular/"voice_rack_ui.inc").read_text()+'\n'+s[b:]
    # Replace original layout and painting, keeping existing control and graph functions.
    write(p,s)
    body(p,"void SynthesisInterface::restoreModule(SynthSection* section)",'''
  generator_content_.addAndMakeVisible(section);
  section->setParent(this);
  resized();
''')
    body(p,"void SynthesisInterface::paintBackground(Graphics& g)",'''
  g.fillAll(findColour(Skin::kBackground,true));
  g.saveState();
  g.reduceClipRegion(generator_viewport_.getBounds());
  for(int id:voice_order_) {
    auto* card=voiceCard(id);
    if(id!=drag_slot_ && card->isVisible() && generator_content_.isParentOf(card)) {
      paintChildShadow(g,card); paintChildBackground(g,card);
    }
  }
  if(drag_slot_>=0) {
    auto* card=voiceCard(drag_slot_);
    paintChildShadow(g,card); paintChildBackground(g,card);
  } else if(freeVoiceSlot(true)>=0) {
    auto layout=vita_mod::layoutVoiceRack(visibleVoiceOrder(),voiceHeights(),kGenerators,
        generator_viewport_.getWidth(),std::max(1,(int)getPadding()));
    g.setColour(oscillators_[0]->findColour(Skin::kBody,true).withAlpha(.36f));
    for(const auto& vacancy:layout.vacancies) {
      const auto& r=vacancy.rect;
      auto bounds=getLocalArea(&generator_content_,Rectangle<int>(r.x,r.y,r.w,r.h));
      g.fillRoundedRectangle(bounds.toFloat(),findValue(Skin::kBodyRounding));
    }
  }
  g.restoreState();
  if(patch_mode_) {
    g.saveState();
    g.reduceClipRegion(filter_viewport_.getBounds());
    for(int i=0;i<2;++i) {
      auto card=getLocalArea(&filter_content_,terminalCard(i));
      g.setColour(oscillators_[0]->findColour(Skin::kBody,true));
      g.fillRoundedRectangle(card.toFloat(),findValue(Skin::kBodyRounding));
      setLabelFont(g);
      g.setColour(findColour(Skin::kBodyText,true));
      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23).withTrimmedBottom(card.getHeight()/2),Justification::centred,false);
    }
    g.restoreState();
  }
  paintOpenGlChildrenBackgrounds(g);
''')
    body(p,"void SynthesisInterface::resized()",'''
  if(getWidth()<=0 || getHeight()<=0 || !add_module_ || !enable_patching_) return;
  if(drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); }
  laying_out_=true;
  int gap=std::max(1,(int)getPadding());
  int knob=std::max(1,(int)getKnobSectionHeight());
  heading_=std::max(16,(int)findValue(Skin::kTextButtonHeight));
  int scroll=std::max(8,(int)findValue(Skin::kLargePadding));
  int width=std::max(1,getWidth()-scroll);
  sampler_height_=knob;
  osc_height_=std::max(1,2*knob-(int)oscillators_[0]->findValue(Skin::kWidgetMargin));
  // Keep the former filter rack's card height at the same window/zoom size.
  int lower=std::max(2*knob+heading_+scroll+gap,getHeight()*32/100);
  int old_filter_y=std::max(knob+gap,getHeight()-lower);
  filter_height_=std::max(1,getHeight()-old_filter_y-scroll);
  dock_height_=std::max(heading_*2+gap,knob/2+heading_);
  dock_height_=std::min(dock_height_,std::max(1,getHeight()/3));
  int dock_y=std::max(1,getHeight()-dock_height_-scroll);
  int rack_height=std::max(1,dock_y-gap);
  int old_y=generator_viewport_.getViewPositionY(),old_x=filter_viewport_.getViewPositionX();
  generator_viewport_.setBounds(0,0,width,rack_height);
  filter_viewport_.setBounds(0,dock_y,getWidth(),dock_height_);
  generator_scroll_->setBounds(width+1,0,scroll-2,rack_height);
  filter_scroll_->setBounds(0,dock_y+dock_height_+1,getWidth(),scroll-2);
  if(patch_overlay_) patch_overlay_->setBounds(getLocalBounds());
  for(int i=0;i<vital::kNumOscillators;++i) {
    oscillator_presence_[i]->setVisible(false); oscillator_presence_[i]->getGlComponent()->setVisible(false);
  }
  for(int i=0;i<vital::kNumFilters;++i) {
    filter_presence_[i]->setVisible(false); filter_presence_[i]->getGlComponent()->setVisible(false);
  }
  layoutVoiceCards(visibleVoiceOrder(),false);
  int total_dock=std::max(getWidth(),terminalCard(1).getRight());
  patch_panel_=patch_mode_?Rectangle<int>(0,0,total_dock,dock_height_):Rectangle<int>();
  enable_patching_->setVisible(!patch_mode_); enable_patching_->getGlComponent()->setVisible(!patch_mode_);
  enable_patching_->setBounds(0,0,std::min(getWidth(),heading_*9),dock_height_);
  for(int i=0;i<2;++i) {
    auto* b=terminal_env_[i].get();
    b->setVisible(patch_mode_); b->getGlComponent()->setVisible(patch_mode_);
    auto card=terminalCard(i);
    b->setBounds(card.removeFromBottom(std::max(heading_,dock_height_/2)).reduced(6,3));
  }
  updateTerminalEnvelopes();
  filter_content_.setSize(patch_mode_?total_dock:getWidth(),dock_height_);
  generator_scroll_->setColor(findColour(Skin::kLightenScreen,true));
  filter_scroll_->setColor(findColour(Skin::kLightenScreen,true));
  filter_scroll_->setRangeLimits(0,filter_content_.getWidth(),dontSendNotification);
  generator_viewport_.setViewPosition(0,old_y);
  filter_viewport_.setViewPosition(old_x,0);
  generator_scroll_->setCurrentRange(generator_viewport_.getViewPositionY(),rack_height,dontSendNotification);
  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(),getWidth(),dontSendNotification);
  bool dock_overflow=patch_mode_ && total_dock>getWidth();
  filter_scroll_->setVisible(dock_overflow); filter_scroll_->getGlComponent()->setVisible(dock_overflow);
  laying_out_=false;
  SynthSection::resized();
  refreshPatchOverlay();
''')
    s=read(p)
    a=s.index('  if(lifted) {',s.index('void SynthesisInterface::refreshPatchOverlay')); b=s.index('  auto add=',a)
    s=s[:a]+'''  if(lifted) {
    lifted_bounds=getLocalArea(lifted,lifted->getLocalBounds()).getIntersection(generator_viewport_.getBounds());
    if(drag_slot_>=0) {
      auto spec=drag_slot_>=kGenerators?audioModule(Kind::Filter,drag_slot_-kGenerators):
        drag_slot_==vital::kNumOscillators?audioModule(Kind::Sampler):audioModule(Kind::Oscillator,drag_slot_);
      lifted_id=boundModule(visible_patch_,spec);
    }
  }
'''+s[b:]
    a=s.index('  for(int i=0;i<vital::kNumFilters;++i) {',s.index('void SynthesisInterface::refreshPatchOverlay')); b=s.index('  auto terminals=',a)
    s=s[:a]+s[a:b].replace('filter_content_','generator_content_').replace('filter_viewport_','generator_viewport_')+s[b:]
    a=s.index('  auto terminals=',a); b=s.index('  patch_overlay_->update',a)
    s=s[:a]+'''  auto terminals=filter_viewport_.getBounds();
  if(!patch_panel_.isEmpty()) {
    for(int i=0;i<2;++i) {
      auto card=getLocalArea(&filter_content_,terminalCard(i));
      add(boundModule(visible_patch_,audioModule(i==0?Kind::Master:Kind::FxLane)),true,
          {card.getX()+10,card.getY()+std::max(10,card.getHeight()/4)},filter_viewport_.getBounds(),
          neutral,String(),0.f,"",{},card,1);
    }
  }
'''+s[b:]
    # Graph/UI mode changes rebuild the terminal dock immediately, including while reloading presets.
    s=s.replace('  patch_mode_=active;','  bool mode_changed=patch_mode_!=active;\n  patch_mode_=active;')
    s=s.replace('  for(int i=0;i<vital::kNumFilters;++i) if(filterAt(i)) filterAt(i)->setCableRoutingMode(active);','  for(int i=0;i<vital::kNumFilters;++i) if(filterAt(i)) filterAt(i)->setCableRoutingMode(active);\n  if(mode_changed && !setting_patch_values_) updateRackVisibility();')
    # A native presence automation edit during drag cannot invalidate the active layout.
    s=s.replace('  if (button->getName().endsWith("_rack_present") && !setting_patch_values_) {','  if (button->getName().endsWith("_rack_present") && !setting_patch_values_) {\n    if(drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); }')
    # Change old field names now that all voice modules share one viewport.
    for a,b in [('generator_content_','rack_content_'),('filter_content_','dock_content_'),('generator_viewport_','rack_viewport_'),('filter_viewport_','dock_viewport_'),('generator_scroll_','rack_scroll_'),('filter_scroll_','dock_scroll_')]: s=s.replace(a,b)
    write(p,s)
    p="src/standalone/main.cpp"
    replace(p,'#include "rack_drag_test.h"','#include "rack_drag_test.h"\n#include "voice_rack_test.h"')
    replace(p,'        bool drag_ok=vita_mod::rackDragTest();','        bool drag_ok=vita_mod::rackDragTest() && vita_mod::voiceRackTest();')
    replace(p,'        auto ordered_state=synth.saveToJson();','        synth.setVoiceRackOrder("A193B824C567D");\n        auto ordered_state=synth.saveToJson();')
    replace(p,'synth.getFilterRackOrder()=="3142";','synth.getFilterRackOrder()=="3142" && synth.getVoiceRackOrder()=="A193B824C567D";')
    replace(p,'        ordered_state.erase("vitamod_filter_order");','''        drag_ok=drag_ok && !synth.getVoiceRackOrder().isEmpty();
        synth.loadInitPreset();
        drag_ok=drag_ok && synth.getVoiceRackOrder().isEmpty();
        ordered_state.erase("vitamod_filter_order");
        ordered_state.erase("vitamod_voice_order");''')
    replace(p,'synth.getFilterRackOrder()=="1234";','synth.getFilterRackOrder()=="1234" && synth.getVoiceRackOrder().isEmpty();')
    replace(p,'Animated rack ordering and oscillator order state: ','Animated unified voice rack ordering and preset state: ')

    # Whole-row movement and persistent inline add module picker.
    p="src/interface/editor_sections/synthesis_interface.h"
    replace(p,'class SynthBase;', '''class SynthBase;

// Native GL chevrons sit on the button and pass clicks through to it.
class VoicePickerChevron : public OpenGlImageComponent {
 public:
  VoicePickerChevron() : OpenGlImageComponent("Voice picker chevron") {
    setInterceptsMouseClicks(false,false);
    setUseAlpha(true); setScissor(true);
  }
  void setExpanded(bool expanded) {
    if(expanded_==expanded) return;
    expanded_=expanded; redrawImage(true);
  }
  void paint(Graphics& g) override {
    float x=getWidth()*.5f,y=getHeight()*.5f,w=std::max(2.f,getHeight()*.22f);
    float sign=expanded_?-1.f:1.f;
    Path chevron;
    chevron.startNewSubPath(x-w,y-sign*w*.5f);
    chevron.lineTo(x,y+sign*w*.5f);
    chevron.lineTo(x+w,y-sign*w*.5f);
    g.setColour(Colour(0xffc1c5ca));
    g.strokePath(chevron,PathStrokeType(std::max(1.5f,getHeight()*.08f),PathStrokeType::curved,PathStrokeType::rounded));
  }
 private:
  bool expanded_=false;
};''')
    replace(p,'    void showVoiceAdd(Component* anchor,int after,bool half_only);','''    void toggleVoicePicker();
    void addVoiceModule(bool filter,int after=-1,bool from_picker=false);
    bool picker_open_=false;
    int picker_extra_=0;
    std::unique_ptr<OpenGlToggleButton> picker_types_[2];
    std::unique_ptr<VoicePickerChevron> picker_arrows_[2];''')
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,'  add_module_->onClick=[this]{showVoiceAdd(add_module_.get(),-1,false);};','''  add_module_->onClick=[this]{toggleVoicePicker();};
  for(int i=0;i<2;++i) {
    auto& arrow=picker_arrows_[i];
    arrow=std::make_unique<VoicePickerChevron>();
    addOpenGlComponent(arrow.get());
    add_module_->addAndMakeVisible(arrow.get());
    auto& type=picker_types_[i];
    type=std::make_unique<OpenGlToggleButton>(i==0?"Add oscillator from picker":"Add filter from picker");
    type->setText(i==0?"OSCILLATOR":"FILTER");
    type->setLookAndFeel(TextLookAndFeel::instance());
    type->setClickingTogglesState(false);
    rack_content_.addAndMakeVisible(type.get()); addOpenGlComponent(type->getGlComponent());
    type->onClick=[this,i]{addVoiceModule(i==1,-1,true);};
    type->setVisible(false); type->getGlComponent()->setVisible(false);
  }''')
    replace(p,'    button->onClick=[this,i]{showVoiceAdd(half_add_[i].get(),half_after_[i],true);};',
              '    button->onClick=[this,i]{addVoiceModule(true,half_after_[i],false);};')
    replace(p,'  for(int id:voice_order_) {\n    auto* card=voiceCard(id);','  for(int id:voice_order_) {\n    if(id==vita_mod::kVoiceRowBreak) continue;\n    auto* card=voiceCard(id);')
    # Discard temporary scroll padding when a different preset is loaded; the
    # open/closed picker itself remains a UI preference.
    replace(p,'  cancelVoiceDrag();\n  loadVoiceOrder();','  cancelVoiceDrag();\n  picker_extra_=0;\n  loadVoiceOrder();')
    # New rows may trigger an early layout while constructing the picker.
    replace(p,'  if(getWidth()<=0 || getHeight()<=0 || !add_module_ || !enable_patching_) return;',
              '  if(getWidth()<=0 || getHeight()<=0 || !add_module_ || !enable_patching_ || !picker_types_[1]) return;')
    # The modulation glance list should not draw a frame shadow for an empty
    # viewport. Instead it is limited to actual visible source rows.
    p="src/interface/editor_sections/modulation_interface.cpp"
    replace(p,'  paintTabShadow(g, source_viewport_.getBounds());','''  if(!source_order_.empty()) {
    auto occupied=getLocalArea(&source_content_,Rectangle<int>(0,0,source_content_.getWidth(),
        int(source_order_.size())*source_tab_height_)).getIntersection(source_viewport_.getBounds());
    if(!occupied.isEmpty()) paintTabShadow(g,occupied);
  }''')
    replace(p,'  source_scroll_->setRangeLimits(0, source_content_.getHeight(), dontSendNotification);','''  bool source_overflow=y>source_viewport_.getHeight();
  source_scroll_->setVisible(source_overflow);
  source_scroll_->getGlComponent()->setVisible(source_overflow);
  source_scroll_->setRangeLimits(0, source_content_.getHeight(), dontSendNotification);''')


def picker_scroll(replace):
    # Temporary picker tail shrinks with upward user scrolling; suppress absorption
    # during insertion/relayout so the anchored menu remains stable.
    p="src/interface/editor_sections/synthesis_interface.h"
    replace(p,'    int picker_extra_=0;','''    int picker_extra_=0,picker_natural_height_=0,picker_last_scroll_=0;
    bool picker_adding_=false;''')
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,'  rack_scroll_->setCurrentRange(rack_viewport_.getViewPositionY(), rack_viewport_.getHeight(), dontSendNotification);','''  int position=rack_viewport_.getViewPositionY();
  if(picker_open_ && !picker_adding_ && picker_extra_>0 && position<picker_last_scroll_) {
    int needed=std::max(0,position+rack_viewport_.getHeight()-picker_natural_height_);
    if(needed<picker_extra_) {
      laying_out_=true;
      picker_extra_=needed;
      int height=picker_natural_height_+picker_extra_;
      rack_content_.setSize(rack_content_.getWidth(),height);
      rack_scroll_->setRangeLimits(0,height,dontSendNotification);
      rack_viewport_.setViewPosition(0,position);
      laying_out_=false;
    }
  }
  picker_last_scroll_=rack_viewport_.getViewPositionY();
  rack_scroll_->setCurrentRange(picker_last_scroll_, rack_viewport_.getHeight(), dontSendNotification);''',1)
    replace(p,'  rack_viewport_.setViewPosition(0,old_y);','  rack_viewport_.setViewPosition(0,old_y);\n  picker_last_scroll_=rack_viewport_.getViewPositionY();')
    replace(p,'  int old_header=add_module_->getY(),old_scroll=rack_viewport_.getViewPositionY();','  picker_adding_=from_picker && picker_open_;\n  int old_header=add_module_->getY(),old_scroll=rack_viewport_.getViewPositionY();')
    replace(p,'  rackScrolled();\n}\nRectangle<int> SynthesisInterface::terminalCard','  picker_adding_=false;\n  picker_last_scroll_=rack_viewport_.getViewPositionY();\n  rackScrolled();\n}\nRectangle<int> SynthesisInterface::terminalCard')
    replace(p,'  int total=std::max(rack_viewport_.getHeight(),layout.end+heading_+gap+(picker_open_?2*(heading_+gap)+picker_extra_:0));','''  picker_natural_height_=std::max(rack_viewport_.getHeight(),layout.end+heading_+gap+(picker_open_?2*(heading_+gap):0));
  int total=picker_natural_height_+(picker_open_?picker_extra_:0);''')
    replace(p,'  patch_depth_dial_->setTooltip(source_name+String(target.cable.to.port)+": "+String(int(std::round(target.cable.amount*100.f)))+"%");','''  String feedback_label=target.cable.from.module==target.cable.to.module?" (1-sample feedback)":"";
  patch_depth_dial_->setTooltip(source_name+String(target.cable.to.port)+feedback_label+": "+String(int(std::round(target.cable.amount*100.f)))+"%");''')


def glance_outline(replace):
    # Full-height glance panel, no empty tab or scrollbar artifacts.
    p="src/interface/editor_sections/modulation_interface.cpp"
    replace(p,'''  g.saveState();
  g.reduceClipRegion(source_viewport_.getBounds());
  for (auto* button : source_order_)''','''  auto source_panel=source_viewport_.getBounds();
  g.setColour(Colour(0xff161819));
  g.drawRoundedRectangle(source_panel.toFloat().reduced(.5f),findValue(Skin::kBodyRounding),1.f);
  g.saveState();
  g.reduceClipRegion(source_panel);
  for (auto* button : source_order_)''')
    replace(p,'''  if(!source_order_.empty()) {
    auto occupied=getLocalArea(&source_content_,Rectangle<int>(0,0,source_content_.getWidth(),
        int(source_order_.size())*source_tab_height_)).getIntersection(source_viewport_.getBounds());
    if(!occupied.isEmpty()) paintTabShadow(g,occupied);
  }''','  // The glance panel has its own single outline, even with no rows.')
