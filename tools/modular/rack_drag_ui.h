// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "synth_section.h"
#include "rack_drag_order.h"

class RackGrabHandle : public OpenGlImageComponent {
 public:
  explicit RackGrabHandle(bool right) : OpenGlImageComponent("Reorder module"), right_(right) {
    setInterceptsMouseClicks(true,false);
    setMouseCursor(MouseCursor::DraggingHandCursor);
    setAlwaysOnTop(true);
  }
  std::function<void(Point<int>)> onStart,onDrag,onDrop;
  std::function<void(const MouseEvent&)> onContext;
  void paint(Graphics& g) override {
    float w=float(getWidth()),h=float(getHeight());
    Path shape;
    if(right_) {
      shape.startNewSubPath(w,0); shape.lineTo(0,h*.19f);
      shape.lineTo(0,h*.81f); shape.lineTo(w,h);
    } else {
      shape.startNewSubPath(0,0); shape.lineTo(w,h*.19f);
      shape.lineTo(w,h*.81f); shape.lineTo(0,h);
    }
    shape.closeSubPath();
    g.setColour(findColour(Skin::kWidgetBackground,true)); g.fillPath(shape);
    g.setColour(findColour(Skin::kBodyText,true).withAlpha(.65f));
    float d=std::max(1.5f,w*.16f);
    for(int x=0;x<2;++x) for(int y=0;y<3;++y)
      g.fillEllipse(w*.26f+x*d*1.6f,h*.5f+(y-1)*d*1.6f-d/2,d,d);
  }
  void mouseDown(const MouseEvent& e) override {
    started_=false; armed_=!e.mods.isPopupMenu(); origin_=e.getScreenPosition();
    if(!armed_ && onContext) onContext(e);
  }
  void mouseDrag(const MouseEvent& e) override {
    if(!armed_) return;
    auto screen=e.getScreenPosition();
    if(!started_ && screen.getDistanceFrom(origin_)>=3.f) {
      started_=true; if(onStart) onStart(origin_);
    }
    if(started_ && onDrag) onDrag(screen);
  }
  void mouseUp(const MouseEvent& e) override {
    if(started_ && onDrop) onDrop(e.getScreenPosition());
    armed_=started_=false;
  }
 private:
  bool right_,armed_=false,started_=false;
  Point<int> origin_;
};

// Draw an opaque copy of the lifted card background after the stationary
// cards' GL controls, before the lifted card's live controls. It clips to
// the real card's viewport and needs no framebuffer readback.
class RackDragBackdrop : public OpenGlImageComponent {
 public:
  RackDragBackdrop() : OpenGlImageComponent("Rack drag backing") {
    setInterceptsMouseClicks(false,false); setVisible(false);
  }
  void lift(SynthSection* card) {
    card_=card; setComponent(card);
    setSize(card->getWidth(),card->getHeight());
    setVisible(true); redrawImage(true);
  }
  void lower() { setVisible(false); setComponent(nullptr); card_=nullptr; }
  void paintToImage(Graphics& g) override {
    if(!card_) return;
    g.fillAll(card_->findColour(Skin::kBackground,true));
    card_->paintBackground(g);
  }
 private:
  SynthSection* card_=nullptr;
};

// Same motion engine for both racks. Slot IDs are immutable; only the
// presentation vector changes. The stationary targets are never derived
// from animated coordinates, so smooth motion cannot destabilize ordering.
class RackDragMotion {
 public:
  using CardLookup=std::function<SynthSection*(int)>;
  bool active() const { return slot_>=0; }
  int slot() const { return slot_; }
  bool held() const { return held_; }
  void begin(int slot,Point<int> screen,Component& content,SynthSection* card,RackDragBackdrop& backing) {
    if(active() || !card || !card->isVisible()) return;
    slot_=slot; held_=true; pointer_=screen;
    offset_=content.getLocalPoint(nullptr,screen).y-card->getY();
    card->setAlwaysOnTop(true); card->toFront(false); backing.lift(card);
  }
  void pointer(Point<int> screen) { pointer_=screen; }
  void release() { held_=false; }
  void cancel(const CardLookup& card,RackDragBackdrop& backing) {
    if(active()) if(auto* section=card(slot_)) section->setAlwaysOnTop(false);
    backing.lower(); slot_=-1; held_=false;
  }
  bool tick(std::vector<int>& order,int capacity,int gap,Component& content,Viewport& viewport,
            const CardLookup& card,RackDragBackdrop& backing) {
    if(!active()) return false;
    if(std::find(order.begin(),order.end(),slot_)==order.end()) { cancel(card,backing); return true; }
    std::vector<int> heights(capacity,0);
    int total=0;
    for(int i:order) { heights[i]=card(i)->getHeight(); total+=heights[i]+gap; }
    int top=card(slot_)->getY();
    bool changed=false;
    if(held_) {
      auto p=viewport.getLocalPoint(nullptr,pointer_);
      int edge=std::max(10,viewport.getHeight()/12);
      int old=viewport.getViewPositionY();
      int delta=0;
      if(p.y<edge) delta=-std::max(1,std::min(edge/2,(edge-p.y)/3));
      else if(p.y>viewport.getHeight()-edge) delta=std::max(1,std::min(edge/2,(p.y-viewport.getHeight()+edge)/3));
      if(delta) viewport.setViewPosition(0,old+delta);
      changed=old!=viewport.getViewPositionY();
      top=std::max(0,std::min(total-gap-heights[slot_],content.getLocalPoint(nullptr,pointer_).y-offset_));
      changed=vita_mod::reorderRackAt(order,heights,gap,slot_,top)||changed;
    }
    auto targets=vita_mod::rackTargets(order,heights,gap);
    bool settled=!held_;
    for(int i:order) {
      auto* section=card(i);
      int y=held_ && i==slot_ ? top : vita_mod::slideRackY(section->getY(),targets[i]);
      if(y!=section->getY()) { section->setTopLeftPosition(section->getX(),y); changed=true; }
      if(y!=targets[i]) settled=false;
    }
    if(settled) { cancel(card,backing); changed=true; }
    return changed;
  }
 private:
  int slot_=-1,offset_=0;
  bool held_=false;
  Point<int> pointer_;
};
