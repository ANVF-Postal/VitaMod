// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "synth_section.h"
#include "rack_drag_order.h"

class RackGrabHandle : public OpenGlImageComponent {
 public:
  explicit RackGrabHandle(bool right, bool draw=true) : OpenGlImageComponent("Reorder module"), right_(right),draw_(draw) {
    setInterceptsMouseClicks(true,false);
    setMouseCursor(MouseCursor::DraggingHandCursor);
    setAlwaysOnTop(true);
    setScissor(true);
  }
  std::function<void(Point<int>)> onStart,onDrag,onDrop;
  std::function<void(const MouseEvent&)> onContext;
  void paint(Graphics& g) override {
    if(!draw_) return;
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
  bool right_,draw_,armed_=false,started_=false;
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
  explicit RackDragMotion(bool horizontal=false) : horizontal_(horizontal) {}
  using CardLookup=std::function<SynthSection*(int)>;
  bool active() const { return slot_>=0; }
  int slot() const { return slot_; }
  bool held() const { return held_; }
  void begin(int slot,Point<int> screen,Component& content,SynthSection* card,RackDragBackdrop& backing) {
    if(active() || !card || !card->isVisible()) return;
    slot_=slot; held_=true; pointer_=screen;
    offset_=axis(content.getLocalPoint(nullptr,screen))-cardPosition(card);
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
    for(int i:order) { heights[i]=horizontal_?card(i)->getWidth():card(i)->getHeight(); total+=heights[i]+gap; }
    int top=cardPosition(card(slot_));
    bool changed=false;
    if(held_) {
      auto p=viewport.getLocalPoint(nullptr,pointer_);
      int extent=horizontal_?viewport.getWidth():viewport.getHeight();
      int edge=std::max(10,extent/12);
      int old=horizontal_?viewport.getViewPositionX():viewport.getViewPositionY();
      int coord=axis(p);
      int delta=0;
      if(coord<edge) delta=-std::max(1,std::min(edge/2,(edge-coord)/3));
      else if(coord>extent-edge) delta=std::max(1,std::min(edge/2,(coord-extent+edge)/3));
      if(delta) { if(horizontal_) viewport.setViewPosition(old+delta,0); else viewport.setViewPosition(0,old+delta); }
      changed=old!=(horizontal_?viewport.getViewPositionX():viewport.getViewPositionY());
      top=std::max(0,std::min(total-gap-heights[slot_],axis(content.getLocalPoint(nullptr,pointer_))-offset_));
      changed=vita_mod::reorderRackAt(order,heights,gap,slot_,top)||changed;
    }
    auto targets=vita_mod::rackTargets(order,heights,gap);
    bool settled=!held_;
    for(int i:order) {
      auto* section=card(i);
      int y=held_ && i==slot_ ? top : vita_mod::slideRackY(cardPosition(section),targets[i]);
      if(y!=cardPosition(section)) { if(horizontal_) section->setTopLeftPosition(y,section->getY()); else section->setTopLeftPosition(section->getX(),y); changed=true; }
      if(y!=targets[i]) settled=false;
    }
    if(settled) { cancel(card,backing); changed=true; }
    return changed;
  }
 private:
  int axis(Point<int> p) const { return horizontal_?p.x:p.y; }
  int cardPosition(SynthSection* card) const { return horizontal_?card->getX():card->getY(); }
  bool horizontal_;
  int slot_=-1,offset_=0;
  bool held_=false;
  Point<int> pointer_;
};
