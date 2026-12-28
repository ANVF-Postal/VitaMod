# VitaMod contributors. GPL-3.0-or-later.
def apply(read,write,replace,modular):
    write("src/synthesis/modules/depth_layout.h",(modular/"depth_layout.h").read_text())
    folder="src/interface/editor_sections/"
    p=folder+"synthesis_interface.h"
    def section(p,start,end,value):
        s=read(p)
        i=s.index(start)
        j=s.index(end,i+len(start))
        write(p,s[:i]+value+s[j:])
    section(p,'    void setPatchDepth(float depth);','    void scrollForPatchDrag','''    void setPatchDepth(int index,float depth);
    static constexpr int kDials=vita_mod::AudioPlan::kModInputs;
    std::array<std::unique_ptr<PatchDepthDial>,kDials> depth_dials_;
    AudioPatchOverlay::DepthRing depth_ring_{};
    vita_mod::Endpoint depth_target_;
    int depth_editing_=-1,depth_grace_=0,depth_popup_=-1;
    bool depth_syncing_=false;
    String depth_text_;
''')
    p=folder+"synthesis_interface.cpp"
    section(p,'  patch_depth_dial_ = std::make_unique<PatchDepthDial>();','  patch_overlay_->onConnect', '''  for(int i=0;i<kDials;++i) {
    depth_dials_[i]=std::make_unique<PatchDepthDial>();
    auto* dial=depth_dials_[i].get();
    addAndMakeVisible(dial);
    addOpenGlComponent(dial->getQuadComponent());
    dial->showDial(false);
    dial->onDepthChanged=[this,i](float depth) {
      if(!depth_syncing_) setPatchDepth(i,depth);
    };
    dial->onDragStart=[this,i] { depth_editing_=i; };
    dial->onDragEnd=[this] { depth_editing_=-1; depth_grace_=7; };
    dial->onContext=[this,i] {
      auto cable=depth_ring_[i].cable;
      auto point=depth_dials_[i]->getBounds().getCentre();
      hidePatchDepth();
      showPatchContext(point,{cable});
    };
  }
''')
    replace(p,'  options.addItem(10000,"Disconnect all");','  if(matches.size()>1) options.addItem(10000,"Disconnect all");')
    replace(p,'      options.addItem(int(20000+i),"Adjust depth: "+label);','')
    section(p,'    if(selection>=20000 && size_t(selection-20000)<matches.size()) {','    if(selection!=10000','')
    section(p,'void SynthesisInterface::hidePatchDepth() {','void SynthesisInterface::updateTerminalEnvelopes()', '''void SynthesisInterface::hidePatchDepth() {
  for(auto& dial:depth_dials_) if(dial && dial->isVisible()) dial->showDial(false);
  if(depth_popup_>=0) hidePopupDisplay(false);
  depth_target_={}; depth_editing_=-1; depth_popup_=-1; depth_grace_=0;
  depth_text_=String();
}

''')
    section(p,'  if(!patch_mode_ || !isShowing() || !patch_overlay_ || !patch_depth_dial_', 'void SynthesisInterface::loadVoiceOrder()', '''  if(!patch_mode_ || !isShowing() || !patch_overlay_ || patch_overlay_->isDraggingCable()) {
    hidePatchDepth(); return;
  }
  auto mouse=getMouseXYRelative();
  bool over=false;
  for(auto& dial:depth_dials_) if(dial->isVisible() && dial->getBounds().expanded(2).contains(mouse)) over=true;
  if(!over && depth_editing_<0) {
    AudioPatchOverlay::DepthTarget hovered;
    if(patch_overlay_->depthTargetAt(mouse.toFloat(),hovered)) {
      depth_target_=hovered.cable.to; depth_grace_=8;
    } else if(depth_grace_>0) --depth_grace_;
    else { hidePatchDepth(); return; }
  } else depth_grace_=8;
  AudioPatchOverlay::DepthRing ring{};
  std::vector<Rectangle<int>> reserved;
  if(auto* full=findParentComponentOfClass<FullInterface>()) full->reserveNativeDials(this,reserved);
  int count=patch_overlay_->depthRing(depth_target_,ring,std::move(reserved));
  if(!count) { hidePatchDepth(); return; }
  if(depth_editing_>=0) {
    auto& old=depth_ring_[depth_editing_].cable;
    auto& now=ring[depth_editing_].cable;
    if(!(old.from==now.from && old.to==now.to)) { hidePatchDepth(); return; }
  }
  int hovered=-1;
  for(int i=0;i<kDials;++i) {
    auto* dial=depth_dials_[i].get();
    if(i>=count) { if(dial->isVisible()) dial->showDial(false); continue; }
    const auto& item=ring[i];
    if(dial->getBounds()!=item.bounds) dial->setBounds(item.bounds);
    if(!dial->isVisible() || item.color!=depth_ring_[i].color) dial->setSourceColor(item.color);
    if(i!=depth_editing_ && std::abs(dial->getValue()-item.cable.amount)>.0005) {
      depth_syncing_=true;
      dial->setValue(item.cable.amount,dontSendNotification);
      depth_syncing_=false;
      dial->redoImage();
    }
    if(!dial->isVisible()) { dial->showDial(true); dial->toFront(false); }
    if(item.bounds.contains(mouse)) hovered=i;
  }
  depth_ring_=std::move(ring);
  if(depth_editing_>=0) hovered=depth_editing_;
  if(hovered<0) {
    if(depth_popup_>=0) hidePopupDisplay(false);
    depth_popup_=-1;
  } else {
    const auto& c=depth_ring_[hovered].cable;
    String text;
    for(const auto& m:visible_patch_.modules) if(m.id==c.from.module) { text=String(m.name); break; }
    text+=String(" > ")+String(c.to.port)+patchFeedbackLabel(visible_patch_,c);
    text+=String(c.amount>=0?"  +":"  ")+String(c.amount*100.f,1)+"%";
    if(c.depth_source>0 && c.depth_source<=vita_mod::kControlSources)
      text+=String(" x ")+String(vita_mod::controlSourceSpec(c.depth_source-1).name);
    if(hovered!=depth_popup_ || text!=depth_text_) {
      auto* dial=depth_dials_[hovered].get();
      dial->setTooltip(text);
      showPopupDisplay(dial,text.toStdString(),BubbleComponent::above,false);
      depth_popup_=hovered;
      depth_text_=text;
    }
  }
}

void SynthesisInterface::setPatchDepth(int index,float depth) {
  if(!patch_mode_ || !depth_dials_[index]->isVisible() || !rack_synth_ ||
     rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
  auto cable=depth_ring_[index].cable;
  vita_mod::PatchGraph graph;
  if(graph.load(visible_patch_) && graph.setDepth(cable.from,cable.to,depth) && publishPatch(graph.state()))
    depth_ring_[index].cable.amount=depth;
}

''')
    sig='void reserveNativeDials(Component* owner,std::vector<Rectangle<int>>& bounds);'
    replace(folder+'full_interface.h','    void modulationChanged();','    '+sig+'\n    void modulationChanged();')
    replace(folder+'full_interface.cpp','void FullInterface::modulationChanged() {','''void FullInterface::reserveNativeDials(Component* owner,std::vector<Rectangle<int>>& bounds) {
  if(modulation_manager_) modulation_manager_->reserveNativeDials(owner,bounds);
}
void FullInterface::modulationChanged() {''')
    replace(folder+'modulation_manager.h','    ~ModulationManager();','    ~ModulationManager();\n    '+sig)
    p=folder+'modulation_manager.cpp'
    replace(p,'#include "modulation_manager.h"','#include "modulation_manager.h"\n#include "depth_layout.h"')
    replace(p,'void ModulationManager::makeModulationsVisible(SynthSlider* destination, bool visible) {','''void ModulationManager::reserveNativeDials(Component* owner,std::vector<Rectangle<int>>& bounds) {
  for(auto& dial:modulation_hover_sliders_) if(dial && dial->isShowing())
    bounds.push_back(owner->getLocalArea(dial.get(),dial->getLocalBounds()));
  for(auto& dial:selected_modulation_sliders_) if(dial && dial->isShowing())
    bounds.push_back(owner->getLocalArea(dial.get(),dial->getLocalBounds()));
}
void ModulationManager::makeModulationsVisible(SynthSlider* destination, bool visible) {''')
    replace(p,'  for (ModulationAmountKnob* hover_slider : modulation_hover_sliders) {','''  std::vector<Rectangle<int>> positions;
  if(destination->isRotaryQuad() && visible) {
    std::vector<Rectangle<int>> reserved;
    for(auto& dial:selected_modulation_sliders_) if(dial && dial->isVisible()) reserved.push_back(dial->getBounds());
    int actual=0;
    for(auto* dial:modulation_hover_sliders) if(dial) ++actual;
    auto clip=getLocalBounds();
    if(auto* viewport=destination->findParentComponentOfClass<Viewport>())
      clip=clip.getIntersection(getLocalArea(viewport,viewport->getLocalBounds()));
    float radius=.5f*std::min(destination_bounds.getWidth(),destination_bounds.getHeight());
    positions=vita_mod::depthLayout(destination_bounds.getCentre().toFloat(),radius,clip,actual,hover_slider_width,reserved);
  }
  int placed=0;
  for (ModulationAmountKnob* hover_slider : modulation_hover_sliders) {''')
    replace(p,'      hover_slider->setBounds(x, y, hover_slider_width, hover_slider_width);','''      if(placed<int(positions.size())) hover_slider->setBounds(positions[placed++]);
      else hover_slider->setBounds(x, y, hover_slider_width, hover_slider_width);''')
    p='src/standalone/main.cpp'
    replace(p,'  std::cout<<"Depth ring clip, identity and separation "', '''  auto many=depthLayout({180.f,180.f},21.f,{0,0,360,360},16,24,{});
  auto patch=depthLayout({180.f,180.f},21.f,{0,0,360,360},4,24,many);
  good=good && many.size()==16 && patch.size()==4;
  for(auto dial:patch) for(auto native:many) good=good && !native.intersects(dial);
  std::cout<<"Depth ring clip, identity and separation "''')
