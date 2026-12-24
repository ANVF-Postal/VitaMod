// VitaMod contributors. GPL-3.0-or-later.
void SynthesisInterface::loadVoiceOrder() {
  voice_order_=vita_mod::decodeVoiceRack(rack_synth_->getVoiceRackOrder().toStdString(),
      rack_synth_->getOscillatorRackOrder().toStdString(),rack_synth_->getFilterRackOrder().toStdString(),
      kGenerators,vital::kNumFilters);
}
void SynthesisInterface::saveVoiceOrder() {
  rack_synth_->setVoiceRackOrder(String(vita_mod::encodeVoiceRack(voice_order_)));
  std::vector<int> generators,filters;
  for(int id:voice_order_) {
    if(id<kGenerators) generators.push_back(id);
    else filters.push_back(id-kGenerators);
  }
  rack_synth_->setOscillatorRackOrder(String(vita_mod::encodeRackSlots(generators)));
  rack_synth_->setFilterRackOrder(String(vita_mod::encodeRackSlots(filters)));
  if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
}
SynthSection* SynthesisInterface::voiceCard(int id) const {
  return id<kGenerators?generatorAt(id):const_cast<SynthesisInterface*>(this)->filterAt(id-kGenerators);
}
bool SynthesisInterface::voicePresent(int id) const {
  if(id==vital::kNumOscillators) return true;
  if(id<kGenerators) return oscillator_presence_[id] && oscillator_presence_[id]->getToggleState();
  return filter_presence_[id-kGenerators] && filter_presence_[id-kGenerators]->getToggleState();
}
std::vector<int> SynthesisInterface::visibleVoiceOrder() const {
  std::vector<int> result;
  for(int id:voice_order_) if(voicePresent(id) && voiceCard(id)->getParentComponent()==&rack_content_) result.push_back(id);
  return result;
}
std::vector<int> SynthesisInterface::voiceHeights() const {
  std::vector<int> heights(kVoiceCards,0);
  for(int id=0;id<kVoiceCards;++id)
    if(voicePresent(id) && voiceCard(id)->getParentComponent()==&rack_content_)
      heights[id]=id>=kGenerators?filter_height_:id==vital::kNumOscillators?sampler_height_:osc_height_;
  return heights;
}
int SynthesisInterface::freeVoiceSlot(bool filter) const {
  int begin=filter?kGenerators:0,end=filter?kVoiceCards:vital::kNumOscillators;
  for(int i=begin;i<end;++i) if(!voicePresent(i)) return i;
  return -1;
}
void SynthesisInterface::showVoiceAdd(Component* anchor,int after,bool half_only) {
  PopupItems options;
  if(!half_only && freeVoiceSlot(false)>=0) options.addItem(1,"Oscillator");
  if(freeVoiceSlot(true)>=0) options.addItem(2,"Filter");
  if((half_only || freeVoiceSlot(false)<0) && freeVoiceSlot(true)<0) return;
  showPopupSelector(anchor,{0,anchor->getHeight()},options,[this,after,half_only](int choice) {
    if(choice!=1 && choice!=2) return;
    if(choice==1 && half_only) return;
    int id=freeVoiceSlot(choice==2);
    if(id<0) return;
    if(drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); }
    // Do not use a stale popup's vacant slot following a preset/layout edit.
    if(half_only && (after<kGenerators || after>=kVoiceCards || !voicePresent(after))) return;
    if(half_only) {
      auto layout=vita_mod::layoutVoiceRack(visibleVoiceOrder(),voiceHeights(),kGenerators,
          rack_viewport_.getWidth(),std::max(1,(int)getPadding()));
      if(std::none_of(layout.vacancies.begin(),layout.vacancies.end(),[after](const vita_mod::VoiceRackVacancy& v){return v.after==after;})) return;
    }
    vita_mod::insertVoiceRackAfter(voice_order_,id,after);
    saveVoiceOrder();
    auto* presence=choice==2?filter_presence_[id-kGenerators].get():oscillator_presence_[id].get();
    presence->setToggleState(true,sendNotificationSync);
    rack_viewport_.setViewPosition(0,std::max(0,voiceCard(id)->getBottom()-rack_viewport_.getHeight()));
    rackScrolled();
  });
}
Rectangle<int> SynthesisInterface::terminalCard(int i) {
  int gap=std::max(1,(int)getPadding());
  int width=std::max(92,heading_*5);
  return {i*(width+gap),0,width,dock_height_};
}
void SynthesisInterface::layoutVoiceCards(const std::vector<int>& order,bool animated) {
  int gap=std::max(1,(int)getPadding()),width=rack_viewport_.getWidth();
  if(width<=0) return;
  auto heights=voiceHeights();
  auto layout=vita_mod::layoutVoiceRack(order,heights,kGenerators,width,gap);
  for(int id=0;id<kVoiceCards;++id) {
    auto* card=voiceCard(id);
    if(card->getParentComponent()!=&rack_content_) continue;
    bool visible=heights[id]>0;
    if(card->isVisible()!=visible) card->setVisible(visible);
    if(!visible || (animated && id==drag_slot_ && drag_held_)) continue;
    auto r=layout.cards[id];
    if(animated) {
      r.x=vita_mod::slideRackY(card->getX(),r.x);
      r.y=vita_mod::slideRackY(card->getY(),r.y);
    }
    Rectangle<int> target(r.x,r.y,r.w,r.h);
    if(card->getBounds()!=target) card->setBounds(target);
    if(id<vital::kNumOscillators) {
      int title_width=std::max(1,(int)card->findValue(Skin::kTitleWidth));
      oscillator_title_actions_[id]->setBounds(0,title_width,title_width,std::max(1,r.h-title_width));
      oscillator_title_actions_[id]->toFront(false);
    }
    card->setScrollWheelEnabled(false);
  }
  bool available=freeVoiceSlot(false)>=0 || freeVoiceSlot(true)>=0;
  auto* add=add_module_.get();
  add->setVisible(available && !animated); add->getGlComponent()->setVisible(available && !animated);
  if(available) add->setBounds(0,layout.end,width,heading_);
  for(int i=0;i<vital::kNumFilters;++i) {
    auto* b=half_add_[i].get();
    bool show=!animated && freeVoiceSlot(true)>=0 && i<int(layout.vacancies.size());
    b->setVisible(show); b->getGlComponent()->setVisible(show);
    if(show) {
      const auto& vacancy=layout.vacancies[i];
      half_after_[i]=vacancy.after;
      const auto& r=vacancy.rect;
      int size=std::max(1,std::min({heading_*2,r.w,r.h}));
      b->setBounds(r.x+(r.w-size)/2,r.y+(r.h-size)/2,size,size);
    }
  }
  int total=std::max(rack_viewport_.getHeight(),layout.end+(available?heading_+gap:0));
  if(rack_content_.getWidth()!=width || rack_content_.getHeight()!=total) rack_content_.setSize(width,total);
  rack_scroll_->setRangeLimits(0,total,dontSendNotification);
}
void SynthesisInterface::beginVoiceDrag(int id,Point<int> screen) {
  if(drag_slot_>=0 || !voiceCard(id)->isShowing()) return;
  auto* parent=findParentComponentOfClass<FullInterface>(); if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  drag_order_=visibleVoiceOrder();
  if(drag_order_.size()<2 || std::find(drag_order_.begin(),drag_order_.end(),id)==drag_order_.end()) return;
  hidePatchDepth();
  auto* card=voiceCard(id); drag_slot_=id; drag_held_=true; drag_pointer_=screen;
  drag_offset_=rack_content_.getLocalPoint(nullptr,screen)-card->getPosition();
  card->setAlwaysOnTop(true); card->toFront(false); voice_backing_.lift(card);
  startTimerHz(60);
}
void SynthesisInterface::tickVoiceDrag() {
  if(drag_slot_<0) return;
  auto* parent=findParentComponentOfClass<FullInterface>(); if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  if(std::find(drag_order_.begin(),drag_order_.end(),drag_slot_)==drag_order_.end() || !voicePresent(drag_slot_)) {
    cancelVoiceDrag(); updateRackVisibility(); return;
  }
  laying_out_=true;
  auto* card=voiceCard(drag_slot_);
  int gap=std::max(1,(int)getPadding()),width=rack_viewport_.getWidth();
  auto heights=voiceHeights();
  if(drag_held_) {
    auto p=rack_viewport_.getLocalPoint(nullptr,drag_pointer_);
    int edge=std::max(10,rack_viewport_.getHeight()/12),delta=0;
    if(p.y<edge) delta=-std::max(1,std::min(edge/2,(edge-p.y)/3));
    else if(p.y>rack_viewport_.getHeight()-edge)
      delta=std::max(1,std::min(edge/2,(p.y-rack_viewport_.getHeight()+edge)/3));
    if(delta) rack_viewport_.setViewPosition(0,rack_viewport_.getViewPositionY()+delta);
    auto pos=rack_content_.getLocalPoint(nullptr,drag_pointer_)-drag_offset_;
    pos.x=jlimit(0,std::max(0,width-card->getWidth()),pos.x);
    pos.y=jlimit(0,std::max(0,rack_content_.getHeight()-card->getHeight()),pos.y);
    vita_mod::moveVoiceRackAt(drag_order_,heights,kGenerators,width,gap,drag_slot_,pos.x,pos.y);
    card->setTopLeftPosition(pos);
  }
  layoutVoiceCards(drag_order_,true);
  auto targets=vita_mod::layoutVoiceRack(drag_order_,heights,kGenerators,width,gap);
  bool settled=!drag_held_;
  if(settled) for(int id:drag_order_) {
    auto r=targets.cards[id]; if(voiceCard(id)->getPosition()!=Point<int>(r.x,r.y)) {settled=false;break;}
  }
  laying_out_=false;
  if(settled) {
    cancelVoiceDrag();
    updateRackVisibility();
  } else rackScrolled();
}
void SynthesisInterface::commitVoiceDrag() {
  if(drag_slot_<0 || drag_order_.empty()) return;
  auto next=vita_mod::mergeVoiceRackOrder(voice_order_,drag_order_);
  if(next!=voice_order_) { voice_order_=std::move(next); saveVoiceOrder(); }
}
void SynthesisInterface::cancelVoiceDrag() {
  if(drag_slot_>=0) voiceCard(drag_slot_)->setAlwaysOnTop(false);
  voice_backing_.lower(); drag_slot_=-1; drag_held_=false; drag_order_.clear();
  if(patch_mode_) startTimerHz(30); else stopTimer();
}
void SynthesisInterface::dropVoiceDrag(Point<int> screen) {
  if(!drag_held_) return;
  drag_pointer_=screen; tickVoiceDrag();
  if(drag_slot_<0) return;
  drag_held_=false; commitVoiceDrag(); tickVoiceDrag();
}
SynthSection* SynthesisInterface::liftedCard() const {
  return drag_slot_>=0?voiceCard(drag_slot_):nullptr;
}
