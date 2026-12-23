// VitaMod contributors. GPL-3.0-or-later.
// Graph editing happens on the message thread. SynthBase validates and
// atomically publishes the compiled audio plan, never from OpenGL rendering.

void SynthesisInterface::applyPatchMode(bool active) {
  if (!patch_overlay_ || !patch_mode_button_) return;
  patch_mode_=active;
  patch_mode_button_->setText(active ? "PATCH ON" : "PATCH");
  patch_mode_button_->setEnabled(!active);
  patch_overlay_->setVisible(active);
  if (!active) patch_overlay_->cancelDrag();
  for (auto& oscillator:oscillators_) if(oscillator) oscillator->setCableRoutingMode(active);
  if(sample_section_) sample_section_->setCableRoutingMode(active);
  for(int i=0;i<vital::kNumFilters;++i) if(filterAt(i)) filterAt(i)->setCableRoutingMode(active);
}
bool SynthesisInterface::publishPatch(const vita_mod::GraphState& state, bool notify) {
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!gui || !gui->getSynth()->setModularAudioGraph(state)) return false;
  visible_patch_=state; ++patch_revision_;
  if(notify) gui->notifyChange();
  refreshPatchOverlay();
  return true;
}

void SynthesisInterface::refreshPatchMode() {
  if(!patch_overlay_) return;
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!gui) return;
  vita_mod::GraphState state;
  if(!gui->getSynth()->getModularAudioGraph(state)) {
    visible_patch_={}; ++patch_revision_;
    applyPatchMode(false); refreshPatchOverlay(); return;
  }
  // Older explicit demo graphs omitted disconnected visible modules. Add
  // their port identities without touching existing routes or slot state.
  vita_mod::PatchGraph graph;
  if(!graph.load(state)) return;
  auto& controls=gui->getSynth()->getControls();
  auto present=[&](const std::string& key) {
    auto it=controls.find(key); return it!=controls.end() && it->second->value()>0.5f;
  };
  bool changed=false, item=false;
  using namespace vita_mod;
  for(int i=0;i<vital::kNumOscillators;++i)
    if(present("osc_"+std::to_string(i+1)+"_rack_present")) {
      if(!editAudioSlot(graph,audioModule(Kind::Oscillator,i),true,item)) return;
      changed=changed||item;
    }
  for(int i=0;i<vital::kNumFilters;++i)
    if(present("filter_"+std::to_string(i+1)+"_rack_present")) {
      if(!editAudioSlot(graph,audioModule(Kind::Filter,i),true,item)) return;
      changed=changed||item;
    }
  if(!editAudioSlot(graph,audioModule(Kind::Sampler),true,item)) return;
  changed=changed||item;
  if(!boundModule(graph.state(),audioModule(Kind::FxLane))) {
    auto fx=graph.add(audioModule(Kind::FxLane));
    auto master=boundModule(graph.state(),audioModule(Kind::Master));
    if(!fx || !master || !audioConnect(graph,fx,master)) return;
    changed=true;
  }
  if(changed && !publishPatch(graph.state(),false)) return;
  visible_patch_=graph.state(); ++patch_revision_;
  applyPatchMode(true);
  refreshPatchOverlay();
}

void SynthesisInterface::activatePatchMode() {
  if(patch_mode_) return;
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!gui) return;
  auto& controls=gui->getSynth()->getControls();
  auto value=[&](const std::string& name) {
    auto it=controls.find(name); return it==controls.end()?0.f:it->second->value();
  };
  using namespace vita_mod;
  LegacyAudioRouting legacy;
  for(int i=0;i<vital::kNumOscillators;++i) {
    auto prefix="osc_"+std::to_string(i+1);
    legacy.generator_present[i]=value(prefix+"_rack_present")>0.5f;
    legacy.destinations[i]=static_cast<LegacyDestination>(int(value(prefix+"_destination")));
  }
  legacy.generator_present[vital::kNumOscillators]=true;
  legacy.destinations[vital::kNumOscillators]=static_cast<LegacyDestination>(int(value("sample_destination")));
  for(int i=0;i<vital::kNumFilters;++i) {
    auto prefix="filter_"+std::to_string(i+1);
    legacy.filter_present[i]=value(prefix+"_rack_present")>0.5f;
    if(i<2) legacy.filter_on[i]=value(prefix+"_on")>0.5f;
  }
  legacy.serial_into_first=value("filter_1_filter_input")>0.5f;
  legacy.serial_into_second=value("filter_2_filter_input")>0.5f;
  GraphState state;
  if(convertLegacyAudio(legacy,state) && publishPatch(state)) {
    applyPatchMode(true); updateRackVisibility();
  }
}

void SynthesisInterface::editPatchSlot(const vita_mod::Module& spec, bool present) {
  if(!patch_mode_) return;
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!gui) return;
  vita_mod::GraphState state;
  vita_mod::PatchGraph graph;
  if(!gui->getSynth()->getModularAudioGraph(state) || !graph.load(state)) return;
  bool changed=false;
  if(vita_mod::editAudioSlot(graph,spec,present,changed) && changed)
    publishPatch(graph.state());
}
void SynthesisInterface::connectPatch(const vita_mod::Cable& cable) {
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!patch_mode_ || !gui) return;
  vita_mod::GraphState state;
  vita_mod::PatchGraph graph;
  if(gui->getSynth()->getModularAudioGraph(state) && graph.load(state) && graph.connect(cable))
    publishPatch(graph.state());
}

void SynthesisInterface::showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches) {
  if(!patch_mode_) return;
  auto name=[&](vita_mod::ModuleId id) {
    for(const auto& m:visible_patch_.modules) if(m.id==id) return m.name;
    return std::string("Module");
  };
  PopupItems options;
  for(size_t i=0;i<matches.size();++i)
    options.addItem(int(i+1),"Disconnect "+name(matches[i].from.module)+" > "+name(matches[i].to.module));
  if(!matches.empty()) options.addItem(-1,"");
  options.addItem(10001,"Cable opacity 25%");
  options.addItem(10002,"Cable opacity 50%");
  options.addItem(10003,"Cable opacity 75%");
  options.addItem(10004,"Cable opacity 100%");
  unsigned revision=patch_revision_;
  showPopupSelector(this,point,options,[this,matches,revision](int selection) {
    if(selection>=10001 && selection<=10004) {
      patch_overlay_->setCableOpacity(0.25f*(selection-10000)); return;
    }
    if(selection<=0 || size_t(selection)>matches.size() || revision!=patch_revision_) return;
    auto* gui=findParentComponentOfClass<SynthGuiInterface>();
    vita_mod::GraphState state;
    vita_mod::PatchGraph graph;
    if(gui && gui->getSynth()->getModularAudioGraph(state) && graph.load(state) &&
       graph.disconnect(matches[size_t(selection-1)]))
      publishPatch(graph.state());
  });
}

void SynthesisInterface::scrollForPatchDrag(Point<int> point) {
  // Incremental edge scrolling while dragging; no waiting or mouse capture
  // outside the rack. Viewport callbacks recalculate clamped cable endpoints.
  auto gen=generator_viewport_.getBounds(), fil=filter_viewport_.getBounds();
  if(gen.contains(point)) {
    int delta=point.y<gen.getY()+18?-18:point.y>gen.getBottom()-18?18:0;
    if(delta) generator_viewport_.setViewPosition(0,generator_viewport_.getViewPositionY()+delta);
  }
  if(fil.contains(point)) {
    int delta=point.x<fil.getX()+18?-18:point.x>fil.getRight()-18?18:0;
    if(delta) filter_viewport_.setViewPosition(filter_viewport_.getViewPositionX()+delta,0);
  }
}

void SynthesisInterface::refreshPatchOverlay() {
  if(!patch_overlay_ || !patch_mode_ || laying_out_ || getWidth()<=0 || getHeight()<=0) return;
  using namespace vita_mod;
  std::vector<AudioPatchOverlay::Jack> jacks;
  auto add=[&](ModuleId id, bool input, Point<int> p, Rectangle<int> clip, Colour color, String label=String()) {
    if(!id || clip.getWidth()<=0 || clip.getHeight()<=0) return;
    Endpoint e=audioEndpoint(visible_patch_,id,input?PortKind::AudioIn:PortKind::AudioOut);
    if(!e.module) return;
    bool visible=clip.reduced(3).contains(p);
    Point<float> pos(float(jlimit(clip.getX()+3,std::max(clip.getX()+3,clip.getRight()-4),p.x)),
                     float(jlimit(clip.getY()+3,std::max(clip.getY()+3,clip.getBottom()-4),p.y)));
    jacks.push_back({e,pos,input,visible,color,label});
  };
  auto purple=Colour(0xffaf8af4), gold=Colour(0xffffb13c), neutral=Colour(0xffb6c0c3);
  for(int i=0;i<vital::kNumOscillators;++i) {
    auto* editor=oscillators_[i].get();
    if(editor && editor->isVisible() && generator_content_.isParentOf(editor))
      add(boundModule(visible_patch_,audioModule(Kind::Oscillator,i)),false,
          getLocalPoint(editor,editor->audioJackPoint()),generator_viewport_.getBounds(),purple);
  }
  if(sample_section_ && sample_section_->isVisible() && generator_content_.isParentOf(sample_section_.get()))
    add(boundModule(visible_patch_,audioModule(Kind::Sampler)),false,
        getLocalPoint(sample_section_.get(),sample_section_->audioJackPoint()),generator_viewport_.getBounds(),purple);
  for(int i=0;i<vital::kNumFilters;++i) {
    auto* editor=filterAt(i);
    if(!editor || !editor->isVisible() || !filter_content_.isParentOf(editor)) continue;
    auto id=boundModule(visible_patch_,audioModule(Kind::Filter,i));
    for(bool input:{true,false})
      add(id,input,getLocalPoint(editor,editor->audioJackPoint(input)),filter_viewport_.getBounds(),gold);
  }
  if(!patch_panel_.isEmpty()) {
    int x=patch_panel_.getX()+14;
    add(boundModule(visible_patch_,audioModule(Kind::Master)),true,
        {x,patch_panel_.getY()+patch_panel_.getHeight()/3},patch_panel_,neutral,"OUT");
    add(boundModule(visible_patch_,audioModule(Kind::FxLane)),true,
        {x,patch_panel_.getY()+2*patch_panel_.getHeight()/3},patch_panel_,neutral,"FX 1");
  }
  patch_overlay_->update(visible_patch_,std::move(jacks),patch_panel_);
}
