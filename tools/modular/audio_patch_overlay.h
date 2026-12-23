// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "open_gl_image_component.h"
#include "modular_audio_editor.h"
#include <cmath>

class AudioPatchOverlay : public OpenGlImageComponent {
 public:
  struct Jack {
    vita_mod::Endpoint endpoint;
    Point<float> position;
    bool input=false;
    bool visible=false; // off-screen endpoints are clamped for cable continuation
    Colour color;
    String label; // only permanent destination jacks need text
  };
  std::function<void(const vita_mod::Cable&)> onConnect;
  std::function<void(Point<int>,std::vector<vita_mod::Cable>)> onContext;
  std::function<void(Point<int>)> onDragScroll;

  AudioPatchOverlay() : OpenGlImageComponent("Audio patch cables") {
    setUseAlpha(true);
    setAlwaysOnTop(true);
    setInterceptsMouseClicks(true,false);
    paintEntireComponent(false);
  }
  void update(vita_mod::GraphState graph, std::vector<Jack> jacks, Rectangle<int> destination_panel) {
    graph_=std::move(graph); jacks_=std::move(jacks); destination_panel_=destination_panel;
    if(dragging_ && !find(source_)) cancelDrag();
    redrawImage(true);
  }
  void setCableOpacity(float opacity) { opacity_=jlimit(0.15f,1.f,opacity); redrawImage(true); }
  float cableOpacity() const { return opacity_; }
  void cancelDrag() {
    dragging_=false; source_={}; allowed_.clear(); redrawImage(true);
  }
  bool hitTest(int x,int y) override {
    if(dragging_ || jackAt(Point<float>(float(x),float(y)))) return true;
    // The transparent overlay must not obstruct underlying knobs. Cables are
    // context-selectable only with right click; the jack opens the same menu.
    if(ModifierKeys::getCurrentModifiersRealtime().isRightButtonDown())
      return !cablesAt(Point<float>(float(x),float(y))).empty();
    return false;
  }
  void paintToImage(Graphics& g) override {
    if(!destination_panel_.isEmpty()) {
      g.setColour(Colour(0xff30363a));
      g.fillRoundedRectangle(destination_panel_.toFloat(),5.f);
    }
    for(const auto& c:graph_.cables) {
      auto* a=find(c.from); auto* b=find(c.to);
      if(!a || !b || (!a->visible && !b->visible)) continue;
      bool highlight=(hovered_==a->endpoint || hovered_==b->endpoint);
      auto path=curve(a->position,b->position);
      float alpha=highlight?1.f:opacity_;
      if(dragging_ && !(source_==c.from)) alpha*=0.35f;
      if(!a->visible || !b->visible) alpha*=0.5f;
      g.setColour(Colours::black.withAlpha(alpha*0.55f));
      g.strokePath(path,PathStrokeType(4.5f,PathStrokeType::curved,PathStrokeType::rounded));
      g.setColour(a->color.withAlpha(alpha));
      g.strokePath(path,PathStrokeType(highlight?3.6f:2.6f,PathStrokeType::curved,PathStrokeType::rounded));
    }
    if(dragging_) if(auto* a=find(source_)) {
      auto* target=jackAt(pointer_);
      Point<float> end=target&&isAllowed(target->endpoint)?target->position:pointer_;
      g.setColour(a->color.withAlpha(0.95f));
      g.strokePath(curve(a->position,end),PathStrokeType(3.f,PathStrokeType::curved,PathStrokeType::rounded));
    }
    for(const auto& j:jacks_) if(j.visible) {
      bool valid=dragging_ && isAllowed(j.endpoint);
      bool selected=dragging_ && source_==j.endpoint;
      bool connected=false;
      for(auto& c:graph_.cables) if(c.from==j.endpoint || c.to==j.endpoint) {connected=true;break;}
      float r=valid||selected?7.f:5.5f;
      auto circle=Rectangle<float>(j.position.x-r,j.position.y-r,r*2,r*2);
      g.setColour(Colour(0xff202528)); g.fillEllipse(circle.expanded(2.f));
      Colour outline=connected||valid||selected?j.color:Colour(0xff7e8588);
      float alpha=dragging_&&!valid&&!selected?0.30f:1.f;
      g.setColour(outline.withAlpha(alpha)); g.drawEllipse(circle,valid?2.3f:1.6f);
      if(connected||valid||selected) g.fillEllipse(circle.reduced(2.8f));
      if(j.label.isNotEmpty()) {
        g.setColour(Colours::white.withAlpha(alpha*0.92f));
        g.setFont(11.f);
        g.drawText(j.label,Rectangle<int>(int(j.position.x)+10,int(j.position.y)-8,
                   jmax(24,destination_panel_.getRight()-int(j.position.x)-11),16),
                   Justification::centredLeft,false);
      }
    }
  }
  void mouseMove(const MouseEvent& e) override { updateHover(e.position); }
  void mouseEnter(const MouseEvent& e) override { updateHover(e.position); }
  void mouseExit(const MouseEvent&) override { hovered_={}; if(!dragging_) redrawImage(true); }
  void mouseDown(const MouseEvent& e) override {
    auto* jack=jackAt(e.position);
    if(e.mods.isPopupMenu()) {
      std::vector<vita_mod::Cable> matches;
      if(jack) {
        for(const auto& c:graph_.cables) if(c.from==jack->endpoint || c.to==jack->endpoint) matches.push_back(c);
      } else matches=cablesAt(e.position);
      if(onContext) onContext(e.getPosition(),matches);
      return;
    }
    if(!jack || jack->input) return;
    vita_mod::PatchGraph g;
    if(!g.load(graph_)) return;
    source_=jack->endpoint; allowed_=g.compatibleDestinations(source_);
    pointer_=e.position; dragging_=true;
    redrawImage(true);
  }
  void mouseDrag(const MouseEvent& e) override {
    if(!dragging_) return;
    pointer_=e.position;
    if(onDragScroll) onDragScroll(e.getPosition());
    redrawImage(true);
  }
  void mouseUp(const MouseEvent& e) override {
    if(!dragging_) return;
    auto* jack=jackAt(e.position);
    vita_mod::Endpoint from=source_,to;
    if(jack && jack->input && isAllowed(jack->endpoint)) to=jack->endpoint;
    cancelDrag();
    if(to.module && onConnect) onConnect({from,to,1.f});
  }

 private:
  vita_mod::GraphState graph_;
  std::vector<Jack> jacks_;
  std::vector<vita_mod::Endpoint> allowed_;
  vita_mod::Endpoint source_,hovered_;
  Point<float> pointer_;
  Rectangle<int> destination_panel_;
  bool dragging_=false;
  float opacity_=0.78f;
  const Jack* find(const vita_mod::Endpoint& endpoint) const {
    for(const auto& j:jacks_) if(j.endpoint==endpoint) return &j;
    return nullptr;
  }
  const Jack* jackAt(Point<float> point) const {
    for(const auto& j:jacks_) if(j.visible && j.position.getDistanceFrom(point)<=10.f) return &j;
    return nullptr;
  }
  bool isAllowed(const vita_mod::Endpoint& e) const {
    return std::find(allowed_.begin(),allowed_.end(),e)!=allowed_.end();
  }
  void updateHover(Point<float> point) {
    auto* jack=jackAt(point); vita_mod::Endpoint next;
    if(jack) next=jack->endpoint;
    if(!(hovered_==next)) {hovered_=next; redrawImage(true);}
  }
  static Path curve(Point<float> a,Point<float> b) {
    Path p; p.startNewSubPath(a);
    if(std::abs(a.y-b.y)<24.f) {
      float sag=jlimit(12.f,50.f,std::abs(a.x-b.x)*0.20f+12.f);
      p.cubicTo(a.x,a.y+sag,b.x,b.y+sag,b.x,b.y);
    } else {
      float reach=jlimit(18.f,130.f,std::abs(a.y-b.y)*0.45f);
      p.cubicTo(a.x,a.y+reach,b.x,b.y-reach,b.x,b.y);
    }
    return p;
  }
  std::vector<vita_mod::Cable> cablesAt(Point<float> point) const {
    std::vector<vita_mod::Cable> matches;
    for(const auto& c:graph_.cables) {
      auto* a=find(c.from); auto* b=find(c.to);
      if(!a || !b || (!a->visible&&!b->visible)) continue;
      Point<float> nearest;
      auto path=curve(a->position,b->position);
      path.getNearestPoint(point,nearest);
      if(nearest.getDistanceFrom(point)<5.f) matches.push_back(c);
    }
    return matches;
  }
};
