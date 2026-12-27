# VitaMod contributors. GPL-3.0-or-later.
"""Build rack panels on demand, preserving references held by JUCE listeners."""


def apply(read, write, replace):
    base = 'src/interface/editor_sections/'
    def cut(path, start, end, replacement):
        source = read(path)
        a = source.index(start)
        b = source.index(end, a)
        write(path, source[:a] + replacement + source[b:])
        return source[a:b]

    p=base+'synthesis_interface.h'
    replace(p,'    Slider* getWaveFrameSlider(int index)', '''    std::function<void(bool,int)> requestPanel;
    std::function<SynthSection*(bool,int)> createPanel;
    bool loadingRack=false;
    bool hasPanel(bool filter,int i) { return filter?filterAt(i)!=nullptr:oscillators_[i]!=nullptr; }
    bool inRack(bool filter,int i) const { return voicePresent(filter?kGenerators+i:i); }
    Slider* getWaveFrameSlider(int index)''')
    replace(p,'return oscillators_[index]->getBounds();','return oscillators_[index]?oscillators_[index]->getBounds():Rectangle<int>();')
    replace(p,'{ oscillators_[index]->setName(name); }','{ if(oscillators_[index]) oscillators_[index]->setName(name); }')
    p=base+'synthesis_interface.cpp'
    start='  for (int i = 2; i < vital::kNumFilters; ++i) {'
    blocks=cut(p,start,'  sample_section_ =','')
    filt,osc=blocks.split('  for (int i = 0; i < vital::kNumOscillators; ++i) {')
    grip=cut(p,'  for(int i=0;i<vital::kNumFilters;++i) {\n    filterAt(i)->onPatchTargetsChanged=', '  for (int i = 0; i < vital::kNumOscillators; ++i) {','')
    def content(loop):
        return loop[loop.index('{')+1:loop.rindex('}')]
    factory='''  createPanel=[this,auth,mono_modulations,poly_modulations](bool filter,int i)->SynthSection* {
    if(filter) {
      if(i>=2) {
'''+content(filt)+'''
      }
'''+content(grip)+'''
      filterAt(i)->setCableRoutingMode(patch_mode_);
      return filterAt(i);
    }
'''+osc[:osc.rindex('}')]+'''
    oscillators_[i]->setCableRoutingMode(patch_mode_);
    return oscillators_[i].get();
  };
  createPanel(true,0);
  createPanel(true,1);
  createPanel(false,0);

'''
    replace(p,'  sample_section_ =',factory+'  sample_section_ =')
    replace(p,'    if(id!=drag_slot_ && card->isVisible()', '    if(card && id!=drag_slot_ && card->isVisible()')
    replace(p,'      oscillators_[i]->loadBrowserState();','      if(oscillators_[i]) oscillators_[i]->loadBrowserState();')
    replace(p,'    int type = oscillators_[index]->getDistortion();','    if(!oscillators_[index]) return;\n    int type = oscillators_[index]->getDistortion();')
    replace(p,'  oscillators_[index]->toggleFilterInput', '  if(oscillators_[index]) oscillators_[index]->toggleFilterInput')
    replace(p,'voicePresent(id) && voiceCard(id)->','voicePresent(id) && voiceCard(id) && voiceCard(id)->',2)
    replace(p,'    if(card->getParentComponent()!=&rack_content_)','    if(!card || card->getParentComponent()!=&rack_content_)')
    replace(p,'  if(drag_slot_>=0 || !voiceCard(id)->isShowing())','  if(drag_slot_>=0 || !voiceCard(id) || !voiceCard(id)->isShowing())')
    replace(p,'  if (button->getName().endsWith("_rack_present") && !setting_patch_values_) {',
            '''  if (button->getName().endsWith("_rack_present") && !setting_patch_values_ && !loadingRack) {''')
    replace(p,'void SynthesisInterface::updateRackVisibility() {','''void SynthesisInterface::updateRackVisibility() {
  if(requestPanel && !loadingRack) {
    for(int i=0;i<vital::kNumOscillators;++i)
      if(inRack(false,i) && !oscillators_[i]) requestPanel(false,i);
    for(int i=2;i<vital::kNumFilters;++i)
      if(inRack(true,i) && !filterAt(i)) requestPanel(true,i);
  }''')
    replace(p,'  int begin=filter?kGenerators:0,end=filter?kVoiceCards:vital::kNumOscillators;', '''  int used=0;
  for(int i=0;i<kVoiceCards;++i)
    if(i!=vital::kNumOscillators && voicePresent(i)) ++used;
  if(used>=vita_mod::kVoiceBudget) return -1;
  int begin=filter?kGenerators:0,end=filter?kVoiceCards:vital::kNumOscillators;''')
    replace(p,'    if(!available) label+=patch_mode_?" (FULL)":" (ENABLE PATCHING)";',
            '''    if(!available) label+=patch_mode_?" (RACK FULL)":" (ENABLE PATCHING)";''')
    replace(p,'  if(id<0) return;\n  if(drag_slot_>=0)', '''  if(id<0) return;
  if(requestPanel) requestPanel(filter,filter?id-kGenerators:id);
  if(!voiceCard(id)) return;
  if(drag_slot_>=0)''')

    p=base+'master_controls_interface.h'
    replace(p,'    void passOscillatorSection(int index,','''    std::function<SynthSection*(int)> createAdvanced;
    void showAdvanced(int index,bool show) {
      auto& panel=oscillator_advanceds_[index];
      if(panel && panel->isVisible()!=show) panel->setVisible(show);
    }
    void passOscillatorSection(int index,''')
    p=base+'master_controls_interface.cpp'
    old=cut(p,'    for (int i = 0; i < vital::kNumOscillators; ++i) {\n      oscillator_advanceds_', '  }\n\n  voice_settings_', '')
    replace(p,'  if (synth) {\n  }\n\n  voice_settings_', '''  if (synth) {
    createAdvanced=[this,mono_modulations,poly_modulations](int i)->SynthSection* {
'''+content(old)+'''
      return oscillator_advanceds_[i].get();
    };
    createAdvanced(0);
  }

  voice_settings_''')
    replace(p,'    if (editor) { paintChildShadow','    if (editor && editor->isVisible()) { paintChildShadow')
    replace(p,'      editor->setBounds(0, y, width, 2 * knob);','''      if(!editor || !editor->isVisible()) continue;
      editor->setBounds(0, y, width, 2 * knob);''')

    # Reserve GPU indices once. Modulation destinations and their listeners
    # are installed when the corresponding editor is first constructed.
    p=base+'modulation_manager.h'
    replace(p,'    ~ModulationManager();','''    ~ModulationManager();
    void attachPanel(SynthSection* panel);
    vital::output_map rack_mono_,rack_poly_;
    std::map<Viewport*,int> used_rotary_,used_linear_;''')
    p=base+'modulation_manager.cpp'
    replace(p,'  slider_model_lookup_ = sliders;', '''  rack_mono_=mono_modulations;
  rack_poly_=poly_modulations;
  slider_model_lookup_ = sliders;''')
    replace(p,'  for (auto& rotary_meters : num_rotary_meters) {','''  used_rotary_=num_rotary_meters;
  used_linear_=num_linear_meters;
  std::set<Viewport*> rack_views;
  for(auto& entry:sliders)
    if(entry.first.find("osc_1_")==0 || entry.first.find("filter_1_")==0)
      rack_views.insert(entry.second->findParentComponentOfClass<Viewport>());
  for(auto* view:rack_views) {
    num_rotary_meters[view]+=int(rack_mono_.size());
    num_linear_meters[view]+=int(rack_mono_.size());
  }
  for (auto& rotary_meters : num_rotary_meters) {''')
    replace(p,'  for (auto& slider : slider_model_lookup_) {\n    std::string name = slider.first;', '''  num_rotary_meters=used_rotary_;
  num_linear_meters=used_linear_;
  for(auto& group:rotary_meters_) group.second->setNumQuads(used_rotary_[group.first]);
  for(auto& group:linear_meters_) group.second->setNumQuads(used_linear_[group.first]);
  for (auto& slider : slider_model_lookup_) {
    std::string name = slider.first;''')
    replace(p,'ModulationManager::~ModulationManager() { }','''ModulationManager::~ModulationManager() { }

void ModulationManager::attachPanel(SynthSection* panel) {
  for(const auto& item:panel->getAllSliders()) {
    const auto& name=item.first;
    auto found=rack_mono_.find(name);
    if(found==rack_mono_.end() || !found->second || meter_lookup_.count(name)) continue;
    auto* slider=item.second;
    auto* view=slider->findParentComponentOfClass<Viewport>();
    bool rotary=slider->isRotary() && !slider->isTextOrCurve();
    auto& groups=rotary?rotary_meters_:linear_meters_;
    if(!groups.count(view)) continue;
    auto* quads=groups.at(view).get();
    int index=(rotary?used_rotary_:used_linear_)[view]++;
    quads->setNumQuads(index+1);
    slider_model_lookup_[name]=slider;
    auto* poly=rack_poly_[name];
    createModulationMeter(found->second,poly,slider,quads,index);
    slider->addSliderListener(this);
    createModulationSlider(name,slider,poly!=nullptr);
  }
}''')

    p=base+'full_interface.h'
    cut(p,'    bool wavetableEditorsInitialized() {','    Authentication auth_;','''    void ensurePanel(bool filter,int index);
    void registerPanel(SynthSection* panel);
    bool ensureWaveEditor(int index);
    void syncAdvanced();
    Skin panel_skin_;
    vital::control_map panel_controls_;
    WavetableCreator* creators_[vital::kNumOscillators]{};
    Rectangle<int> wave_bounds_;
    std::vector<SynthSection*> pending_gl_;
    bool gl_ready_=false;
    bool creating_panel_=false;

''')
    p=base+'full_interface.cpp'
    cut(p,'    for (int i = 0; i < vital::kNumOscillators; ++i) {\n      wavetable_edits_[i] =',
        '    addSubSection(synthesis_interface_.get());','''    panel_controls_=synth_data->controls;
    for(int i=0;i<vital::kNumOscillators;++i) creators_[i]=synth_data->wavetable_creators[i];
''')
    replace(p,'''    for (int i = 0; i < vital::kNumOscillators; ++i)
      master_controls_interface_->passOscillatorSection(i, synthesis_interface_->getOscillatorSection(i));''',
            '''    master_controls_interface_->passOscillatorSection(0,synthesis_interface_->getOscillatorSection(0));''')
    replace(p,'  setAllValues(synth_data->controls);','''  panel_skin_=default_skin;
  if(synthesis_interface_) {
    synthesis_interface_->requestPanel=[this](bool filter,int index){ensurePanel(filter,index);};
    synthesis_interface_->rackChanged=[this]{syncAdvanced();};
  }
  setAllValues(synth_data->controls);''')
    replace(base+'synthesis_interface.h','    std::function<void(bool,int)> requestPanel;', '''    std::function<void()> rackChanged;
    std::function<void(bool,int)> requestPanel;''')
    replace(base+'synthesis_interface.cpp','  if (getWidth() <= 0 || getHeight() <= 0 || laying_out_) return;\n  resized();',
            '''  if(rackChanged && !loadingRack) rackChanged();
  if (getWidth() <= 0 || getHeight() <= 0 || laying_out_) return;
  resized();''')
    replace(p,'  skin.copyValuesToLookAndFeel(DefaultLookAndFeel::instance());','''  panel_skin_=skin;
  skin.copyValuesToLookAndFeel(DefaultLookAndFeel::instance());''')
    replace(p,'  setting_all_values_ = true;\n  SynthSection::setAllValues(controls);','''  setting_all_values_ = true;
  if(synthesis_interface_) {
    synthesis_interface_->loadingRack=true;
    for(int kind=0;kind<2;++kind) {
      int count=kind?vital::kNumFilters:vital::kNumOscillators;
      for(int i=0;i<count;++i) {
        auto key=std::string(kind?"filter_":"osc_")+std::to_string(i+1)+"_rack_present";
        auto it=controls.find(key);
        if(it!=controls.end() && it->second->value()>.5f) ensurePanel(kind!=0,i);
      }
    }
  }
  SynthSection::setAllValues(controls);
  if(synthesis_interface_) {
    synthesis_interface_->loadingRack=false;
    syncAdvanced();
  }''')
    replace(p,'void FullInterface::setWavetableNames() {','''void FullInterface::registerPanel(SynthSection* panel) {
  auto sliders=panel->getAllSliders();
  auto buttons=panel->getAllButtons();
  all_sliders_.insert(sliders.begin(),sliders.end());
  all_buttons_.insert(buttons.begin(),buttons.end());
  panel->setSkinValues(panel_skin_,false);
  panel->setSizeRatio(getSizeRatio());
  panel->setScrollWheelEnabled(false);
  if(!setting_all_values_) panel->setAllValues(panel_controls_);
  modulation_manager_->attachPanel(panel);
  if(gl_ready_) pending_gl_.push_back(panel);
}

void FullInterface::ensurePanel(bool filter,int index) {
  ScopedLock lock(open_gl_critical_section_);
  if(!synthesis_interface_ || creating_panel_ || synthesis_interface_->hasPanel(filter,index)) return;
  ScopedValueSetter<bool> creating(creating_panel_,true);
  auto* panel=synthesis_interface_->createPanel(filter,index);
  if(!filter) {
    auto* advanced=master_controls_interface_->createAdvanced(index);
    master_controls_interface_->passOscillatorSection(index,synthesis_interface_->getOscillatorSection(index));
    registerPanel(advanced);
    if(creators_[index]) synthesis_interface_->setWavetableName(index,creators_[index]->getName());
  }
  registerPanel(panel);
  if(!setting_all_values_ && getWidth()>0) modulation_manager_->resized();
}

void FullInterface::syncAdvanced() {
  if(!synthesis_interface_ || creating_panel_) return;
  ScopedLock lock(open_gl_critical_section_);
  for(int i=0;i<vital::kNumOscillators;++i)
    master_controls_interface_->showAdvanced(i,synthesis_interface_->inRack(false,i));
  if(master_controls_interface_->getWidth()>0) master_controls_interface_->resized();
}

bool FullInterface::ensureWaveEditor(int index) {
  ScopedLock lock(open_gl_critical_section_);
  if(index<0 || index>=vital::kNumOscillators || !creators_[index]) return false;
  auto& editor=wavetable_edits_[index];
  if(editor) return true;
  ensurePanel(false,index);
  if(!synthesis_interface_->getOscillatorSection(index)) return false;
  editor=std::make_unique<WavetableEditSection>(index,creators_[index]);
  addSubSection(editor.get(),false);
  addChildComponent(editor.get());
  editor->setWaveFrameSlider(synthesis_interface_->getWaveFrameSlider(index));
  editor->setSkinValues(panel_skin_,false);
  editor->setSizeRatio(getSizeRatio());
  editor->setBounds(wave_bounds_);
  if(gl_ready_) pending_gl_.push_back(editor.get());
  return true;
}

void FullInterface::setWavetableNames() {''')
    replace(p,'''    if (wavetable_edits_[i])
      synthesis_interface_->setWavetableName(i, wavetable_edits_[i]->getName());''','''    if(creators_[i]) synthesis_interface_->setWavetableName(i,creators_[i]->getName());''')
    replace(p,'  background_.init(open_gl_);\n  initOpenGlComponents(open_gl_);','''  ScopedLock lock(open_gl_critical_section_);
  background_.init(open_gl_);
  initOpenGlComponents(open_gl_);
  gl_ready_=true;''')
    replace(p,'  background_.render(open_gl_);','''  for(auto* panel:pending_gl_) panel->initOpenGlComponents(open_gl_);
  pending_gl_.clear();
  background_.render(open_gl_);''')
    replace(p,'  background_.destroy(open_gl_);','''  ScopedLock lock(open_gl_critical_section_);
  gl_ready_=false;
  for(auto* panel:pending_gl_) panel->initOpenGlComponents(open_gl_);
  pending_gl_.clear();
  background_.destroy(open_gl_);''')
    replace(p,'  modulation_manager_->setBounds(bounds);','''  modulation_manager_->setBounds(bounds);
  wave_bounds_=Rectangle<int>(left,0,width,height);''')
    replace(p,'    wavetable_edits_[i]->setVisible(false);','    if(wavetable_edits_[i]) wavetable_edits_[i]->setVisible(false);')
    replace(p,'  if (!wavetableEditorsInitialized())','  if (!synthesis_interface_ || (index>=0 && !ensureWaveEditor(index)))')
    replace(p,'    wavetable_edits_[i]->setVisible(i == index);','    if(wavetable_edits_[i]) wavetable_edits_[i]->setVisible(i == index);')
    replace(p,'return wavetable_edits_[index]->getLastBrowsedWavetable();','return creators_[index]?creators_[index]->getLastFileLoaded():std::string();')
    replace(p,'return wavetable_edits_[index]->getName();','return creators_[index]?creators_[index]->getName():std::string();')
    replace(p,'  if (wavetable_edits_[index])','  if (ensureWaveEditor(index))',6)

    # The standalone regression creates a real component hierarchy without
    # requesting a desktop window or an audio device.
    p='src/standalone/main.cpp'
    replace(p,'#include "full_interface.h"', '''#include "full_interface.h"
#include "synth_gui_interface.h"
#include "default_look_and_feel.h"''')
    # Keep the rack toggle in sync when an edit cannot be prepared.
    p=base+'synthesis_interface.cpp'
    replace(p,'''  if(vita_mod::editAudioSlot(graph,spec,present,changed) && changed)
    publishPatch(graph.state());''','''  if(vita_mod::editAudioSlot(graph,spec,present,changed) &&
     (!changed || publishPatch(graph.state()))) return;
  const std::string key=spec.host_binding+"_rack_present";
  const bool previous=vita_mod::boundModule(state,spec)!=0;
  SynthSection::setValue(key,previous?1.f:0.f,dontSendNotification);
  rack_synth_->valueChangedInternal(key,previous?1.f:0.f);''')

    # Dynamic filter labels are GL images. Use the same ancestor scissor
    # as the rack viewport for Drive/Cut/Peak and Key Trk/Spread.
    p=base+'filter_section.cpp'
    for i in (1,2):
        label=f'filter_label_{i}_'
        anchor=f'  addOpenGlComponent({label}.get());'
        replace(p,anchor,anchor+f'\n  {label}->setScissor(true);')
    replace('src/standalone/main.cpp','#include "default_look_and_feel.h"',
            '#include "default_look_and_feel.h"\n#include "audio_patch_overlay.h"')
