// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "open_gl_image_component.h"
#include "modular_audio_editor.h"
#include <cmath>
#include "cable_geometry.h"
#include "depth_layout.h"

class AudioPatchOverlay : public OpenGlImageComponent {
 public:
  struct Jack {
    vita_mod::Endpoint endpoint;
    Point<float> position;
    bool input=false;
    bool visible=false; // off-screen endpoints are clamped for cable continuation
    Colour color;
    String label; // only permanent destination jacks need text
    float parameter_radius=0.f; // knob target, not a physical jack
    Rectangle<int> clip;
    Rectangle<int> parameter_text;
    Rectangle<int> owner;
    int facing=0; // 0 bottom, 1 left, 2 right, 3 free
    bool occluded=false;
  };
  // Clip a socket at its true position, including the 7 px drag ring
  // and 4 px hood. Clamp only the continuation of an off-screen cable.
  static bool placeJack(Point<int> centre,Rectangle<int> clip,Rectangle<int> bounds,Point<float>& pos) {
    if(clip.intersects(bounds)) {
      pos=centre.toFloat();
      return true;
    }
    pos={float(jlimit(clip.getX()+3,std::max(clip.getX()+3,clip.getRight()-4),centre.x)),
         float(jlimit(clip.getY()+3,std::max(clip.getY()+3,clip.getBottom()-4),centre.y))};
    return false;
  }
  struct DepthTarget {
    vita_mod::Cable cable;
    Rectangle<int> bounds;
    Colour color;
  };
  bool isDraggingCable() const { return dragging_; }
  bool depthTargetFor(const vita_mod::Endpoint& endpoint,DepthTarget& target,
                      const vita_mod::Endpoint& preferred={}) const {
    const auto* jack=find(endpoint);
    if(!jack || !jack->visible || jack->occluded || jack->parameter_radius<=0.f) return false;
    const vita_mod::Cable* choice=nullptr;
    for(const auto& c:graph_.cables) if(c.to==endpoint) {
      if(!choice || c.from==preferred) choice=&c;
      if(c.from==preferred) break;
    }
    if(choice) {
      const auto& c=*choice;
      float r=jack->parameter_radius;
      int size=jlimit(24,40,int(std::round(getHeight()*0.043f)));
      if(jack->clip.getWidth()<size || jack->clip.getHeight()<size) return false;
      int right=jack->parameter_text.isEmpty()?int(std::round(jack->position.x+r*.78f)):jack->parameter_text.getRight()-2;
      int x=jlimit(jack->clip.getX(),jack->clip.getRight()-size,right);
      int y=jlimit(jack->clip.getY(),jack->clip.getBottom()-size,int(std::round(jack->position.y-r*0.75f-size*0.5f)));
      target.cable=c; target.bounds={x,y,size,size};
      target.color=sourceColor(c.from,jack->color);
      return true;
    }
    return false;
  }
  // Place every incoming patch cable in authoring order. Choose an evenly
  // spaced ring first, then fill visible arcs near a clipped rack edge.
  using DepthRing=std::array<DepthTarget,vita_mod::AudioPlan::kModInputs>;
  int depthRing(const vita_mod::Endpoint& endpoint,DepthRing& ring,std::vector<Rectangle<int>> reserved={}) const {
    auto* jack=find(endpoint);
    if(!jack || !jack->visible || jack->occluded || jack->parameter_radius<=0.f) return 0;
    int count=0;
    for(const auto& c:graph_.cables) if(c.to==endpoint && count<int(ring.size())) {
      ring[count].cable=c;
      ring[count++].color=sourceColor(c.from,jack->color);
    }
    if(!count) return 0;
    auto clip=jack->clip;
    int size=jlimit(22,36,int(std::round(getHeight()*.04f)));
    auto center=jack->parameter_text.isEmpty()?jack->position:jack->parameter_text.getCentre().toFloat();
    if(!lifted_.isEmpty() && lifted_id_!=endpoint.module) reserved.push_back(lifted_);
    auto bounds=vita_mod::depthLayout(center,jack->parameter_radius,clip,count,size,reserved);
    for(int i=0;i<int(bounds.size());++i) ring[i].bounds=bounds[i];
    return int(bounds.size());
  }
  bool depthTargetAt(Point<float> pos,DepthTarget& target,const vita_mod::Cable& preferred={}) const {
    for(const auto& jack:jacks_) if(jack.visible && !jack.occluded && jack.clip.contains(pos.roundToInt()) && jack.parameter_radius>0.f &&
       (jack.parameter_text.isEmpty()?jack.position.getDistanceFrom(pos)<=jack.parameter_radius+3.f:jack.parameter_text.expanded(3).contains(pos.roundToInt())) &&
       depthTargetFor(jack.endpoint,target,jack.endpoint==preferred.to?preferred.from:vita_mod::Endpoint{})) return true;
    return false;
  }
  std::function<void(const vita_mod::Cable&)> onConnect;
  std::function<void(Point<int>,std::vector<vita_mod::Cable>)> onContext;
  std::function<void(Point<int>,const vita_mod::Endpoint&)> onControlContext;
  std::function<void(Point<int>)> onDragScroll;

  AudioPatchOverlay() : OpenGlImageComponent("Audio patch cables") {
    setUseAlpha(true);
    setAlwaysOnTop(true);
    setInterceptsMouseClicks(true,false);
    paintEntireComponent(false);
    loadViewSettings();
  }
  void update(vita_mod::GraphState graph, std::vector<Jack> jacks, Rectangle<int> destination_panel, Rectangle<int> lifted={}, vita_mod::ModuleId lifted_id=0) {
    graph_=std::move(graph); jacks_=std::move(jacks); destination_panel_=destination_panel;
    lifted_=lifted; lifted_id_=lifted_id;
    if(dragging_) {
      if(!find(source_)) cancelDrag();
      else allowed_=vita_mod::compiledPatchDestinations(graph_,source_);
    }
    redrawImage(true);
  }
  void setCableOpacity(float opacity) { opacity_=jlimit(0.05f,1.f,opacity); saveViewSettings(); redrawImage(true); }
  void setCableStyle(vita_mod::CableStyle style) { style_=style; saveViewSettings(); redrawImage(true); }
  vita_mod::CableStyle cableStyle() const { return style_; }
  float cableOpacity() const { return opacity_; }
  void cancelDrag() {
    dragging_=false; source_={}; allowed_.clear(); redrawImage(true);
  }
  std::function<void(vita_mod::Cable)> onDisconnect;
  bool nearestCable(Point<float> point,vita_mod::Cable& cable) const {
    if(jackAt(point)) return false;
    auto matches=cablesAt(point,true);
    if(matches.empty()) return false;
    cable=matches.front();
    return true;
  }
  // A rack handle may receive the event ahead of the overlay. Never fall
  // through to module deletion if a cable was hit, even on a stale edit.
  bool consumeCableClick(Point<float> point) {
    if(dragging_) return true;
    auto matches=cablesAt(point,true);
    if(matches.empty()) return false;
    if(onDisconnect) onDisconnect(matches.front());
    return true;
  }
  bool hitTest(int x,int y) override {
    if(ModifierKeys::getCurrentModifiersRealtime().isMiddleButtonDown()) {
      vita_mod::Cable cable;
      return nearestCable({float(x),float(y)},cable);
    }
    if(dragging_) return true;
    auto* jack=jackAt(Point<float>(float(x),float(y)));
    if(jack && !jack->parameter_radius) return true;
    if(jack && ModifierKeys::getCurrentModifiersRealtime().isRightButtonDown()) {
      if(jack->parameter_radius>0.f && ModifierKeys::getCurrentModifiersRealtime().isShiftDown()) return true;
      for(const auto& c:graph_.cables) if(c.to==jack->endpoint) return true;
    }
    // The transparent overlay must not obstruct underlying knobs. Cables are
    // context-selectable with right click; the jack opens the same menu.
    if(ModifierKeys::getCurrentModifiersRealtime().isRightButtonDown())
      return !cablesAt(Point<float>(float(x),float(y))).empty();
    return false;
  }
  void paintToImage(Graphics& g) override {

    for(const auto& j:jacks_) if(j.visible && !j.occluded) {
      bool valid=dragging_ && isAllowed(j.endpoint);
      bool selected=dragging_ && source_==j.endpoint;
      bool connected=false;
      for(auto& c:graph_.cables) if(c.from==j.endpoint || c.to==j.endpoint) {connected=true;break;}
      // Parameter targets are painted in their own high-contrast pass.
      if(j.parameter_radius>0.f) continue;
      float r=valid||selected?7.f:5.5f;
      // Recessed socket with a rounded hood flush to the module edge.
      // Filter sockets face sideways; oscillator/sampler sockets face down.
      g.saveState();
      g.reduceClipRegion(j.clip);
      if(j.endpoint.module!=lifted_id_ && !lifted_.isEmpty()) g.excludeClipRegion(lifted_);
      float hood=r+4.f, x=j.position.x, y=j.position.y;
      g.setColour(Colour(0xff292e32));
      if(j.facing==0 && !j.owner.isEmpty()) {
        g.fillRoundedRectangle(x-hood,y-hood,2*hood,2*hood,hood);
        g.fillRect(x-hood,y,2*hood,std::max(0.f,float(j.owner.getBottom())-y));
      } else if(j.facing==1 && !j.owner.isEmpty()) {
        g.fillRoundedRectangle(x-hood,y-hood,2*hood,2*hood,hood);
        g.fillRect(float(j.owner.getX()),y-hood,std::max(0.f,x-j.owner.getX()),2*hood);
      } else if(j.facing==2 && !j.owner.isEmpty()) {
        g.fillRoundedRectangle(x-hood,y-hood,2*hood,2*hood,hood);
        g.fillRect(x,y-hood,std::max(0.f,float(j.owner.getRight())-x),2*hood);
      } else g.fillEllipse(x-hood,y-hood,2*hood,2*hood);

      auto circle=Rectangle<float>(j.position.x-r,j.position.y-r,r*2,r*2);
      g.setColour(Colour(0xff202528)); g.fillEllipse(circle.expanded(1.f));
      Colour outline=connected||valid||selected?j.color:Colour(0xff626c71);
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
      g.restoreState();
    }
    // Draw all valid parameter destinations independently of socket opacity
    // and cable style. In particular, the oscillator level, pitch and phase
    // targets use exactly the same rendering path as filter parameters.
    const auto* hot_target=dragging_?jackAt(pointer_):nullptr;
    for(const auto& j:jacks_) {
      if(!j.visible || j.occluded || j.parameter_radius<=0.f) continue;
      bool valid=dragging_ && isAllowed(j.endpoint);
      const vita_mod::Cable* connected=nullptr;
      for(const auto& c:graph_.cables) if(c.to==j.endpoint) { connected=&c; break; }
      if(!valid && !connected) continue;
      Colour color=valid?j.color:sourceColor(connected->from,j.color);
      color=color.interpolatedWith(Colours::white,0.14f).withAlpha(1.f);
      float radius=j.parameter_radius;
      bool hot=hot_target==&j;
      float width=hot?3.25f:2.5f;
      g.saveState();
      g.reduceClipRegion(j.clip);
      if(j.endpoint.module!=lifted_id_ && !lifted_.isEmpty()) g.excludeClipRegion(lifted_);
      auto outline=[&](float stroke) {
        if(j.parameter_text.isEmpty())
          g.drawEllipse(Rectangle<float>(j.position.x-radius,j.position.y-radius,2*radius,2*radius),stroke);
        else g.drawRoundedRectangle(j.parameter_text.toFloat(),std::min(3.f,radius),stroke);
      };
      g.setColour(Colour(0xff17191b));
      outline(width+2.f);
      g.setColour(color);
      outline(width);
      g.restoreState();
    }
    // Cables sit above the sockets, including the live dragged cable.
    for(const auto& c:graph_.cables) {
      auto* a=find(c.from); auto* b=find(c.to);
      if(!a || !b || (!a->visible && !b->visible)) continue;
      bool highlight=(hovered_==a->endpoint || hovered_==b->endpoint);
      auto path=curve(a->position,ringEndpoint(*a,*b));
      float alpha=highlight?std::min(1.f,opacity_*1.25f):opacity_;
      if(dragging_ && !(source_==c.from)) alpha*=0.35f;
      if(!a->visible || !b->visible) alpha*=0.5f;
      g.saveState();
      if(c.from.module!=lifted_id_ && c.to.module!=lifted_id_ && !lifted_.isEmpty()) g.excludeClipRegion(lifted_);
      g.setColour(Colours::black.withAlpha(alpha*0.55f));
      g.strokePath(path,PathStrokeType(4.5f,PathStrokeType::curved,PathStrokeType::rounded));
      g.setColour(a->color.withAlpha(alpha));
      g.strokePath(path,PathStrokeType(highlight?3.6f:2.6f,PathStrokeType::curved,PathStrokeType::rounded));
      g.restoreState();
    }
    if(dragging_) if(auto* a=find(source_)) {
      auto* target=jackAt(pointer_);
      Point<float> end=target&&isAllowed(target->endpoint)?ringEndpoint(*a,*target):pointer_;
      g.setColour(a->color.withAlpha(0.95f));
      g.strokePath(curve(a->position,end),PathStrokeType(3.f,PathStrokeType::curved,PathStrokeType::rounded));
    }

  }
  void mouseMove(const MouseEvent& e) override { updateHover(e.position); }
  void mouseEnter(const MouseEvent& e) override { updateHover(e.position); }
  void mouseExit(const MouseEvent&) override { hovered_={}; if(!dragging_) redrawImage(true); }
  void mouseDown(const MouseEvent& e) override {
    auto* jack=jackAt(e.position);
    if(e.mods.isMiddleButtonDown()) {
      vita_mod::Cable cable;
      if(!dragging_ && onDisconnect && nearestCable(e.position,cable)) onDisconnect(cable);
      return;
    }
    if(e.mods.isPopupMenu()) {
      if(jack && jack->parameter_radius>0.f && e.mods.isShiftDown()) {
        if(onControlContext) onControlContext(e.getPosition(),jack->endpoint);
        return;
      }
      std::vector<vita_mod::Cable> matches;
      if(jack) {
        for(const auto& c:graph_.cables) if(c.from==jack->endpoint || c.to==jack->endpoint) matches.push_back(c);
      } else matches=cablesAt(e.position);
      if(onContext) onContext(e.getPosition(),matches);
      return;
    }
    if(!jack || jack->input) return;
    source_=jack->endpoint;
    allowed_=vita_mod::compiledPatchDestinations(graph_,source_);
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
    float depth=jack && jack->parameter_radius>0.f ? 0.5f : 1.f;
    cancelDrag();
    if(to.module && onConnect) onConnect({from,to,depth});
  }

 private:
  vita_mod::GraphState graph_;
  std::vector<Jack> jacks_;
  std::vector<vita_mod::Endpoint> allowed_;
  vita_mod::Endpoint source_,hovered_;
  Point<float> pointer_;
  Rectangle<int> destination_panel_,lifted_;
  vita_mod::ModuleId lifted_id_=0;
  bool dragging_=false;
  float opacity_=0.75f;
  vita_mod::CableStyle style_=vita_mod::CableStyle::Curved;
  static File viewSettingsFile() {
    return File::getSpecialLocation(File::userApplicationDataDirectory)
        .getChildFile("VitaMod").getChildFile("cable-view.settings");
  }
  void loadViewSettings() {
    auto file=viewSettingsFile();
    if(!file.existsAsFile()) return;
    auto values=StringArray::fromTokens(file.loadFileAsString(), " \r\n\t", "");
    if(values.size()!=2) return;
    if(values[0]=="0" || values[0]=="1" || values[0]=="2")
      style_=static_cast<vita_mod::CableStyle>(values[0].getIntValue());
    float alpha=values[1].getFloatValue();
    if(std::isfinite(alpha) && alpha>=0.05f && alpha<=1.f) opacity_=alpha;
  }
  void saveViewSettings() const {
    auto file=viewSettingsFile();
    if(file.getParentDirectory().createDirectory().wasOk())
      file.replaceWithText(String(int(style_))+" "+String(opacity_,3));
  }
  const Jack* find(const vita_mod::Endpoint& endpoint) const {
    for(const auto& j:jacks_) if(j.endpoint==endpoint) return &j;
    return nullptr;
  }
  Colour sourceColor(const vita_mod::Endpoint& endpoint,Colour fallback) const {
    if(auto* jack=find(endpoint)) return jack->color;
    for(const auto& m:graph_.modules) if(m.id==endpoint.module && vita_mod::isControlSourceModule(m))
      return Colour(0xff56d7c7);
    return fallback;
  }
  const Jack* jackAt(Point<float> point) const {
    for(const auto& j:jacks_) {
      if(!j.visible || j.occluded || !j.clip.contains(point.roundToInt())) continue;
      // A nearby invalid socket must not steal a valid parameter drop.
      if(dragging_ && (!j.input || !isAllowed(j.endpoint))) continue;
      if(j.parameter_text.isEmpty()?j.position.getDistanceFrom(point)<=std::max(10.f,j.parameter_radius):j.parameter_text.expanded(3).contains(point.roundToInt())) return &j;
    }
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
  static Point<float> ringEndpoint(const Jack& source,const Jack& target) {
    if(target.parameter_radius<=0.f || !target.visible) return target.position;
    if(!target.parameter_text.isEmpty()) {
      auto d=source.position-target.position;
      float sx=std::abs(d.x)>0.001f?target.parameter_text.getWidth()*.5f/std::abs(d.x):1e6f;
      float sy=std::abs(d.y)>0.001f?target.parameter_text.getHeight()*.5f/std::abs(d.y):1e6f;
      return target.position+d*std::min(sx,sy);
    }
    auto point=vita_mod::cableRingEndpoint({source.position.x,source.position.y},
        {{target.position.x,target.position.y},target.parameter_radius});
    return {point.x,point.y};
  }
  Path curve(Point<float> a,Point<float> b) const {
    auto shape=vita_mod::cableGeometry({a.x,a.y},{b.x,b.y},style_);
    Path p; p.startNewSubPath(a);
    if(shape.straight) p.lineTo(b);
    else p.cubicTo(shape.control1.x,shape.control1.y,shape.control2.x,shape.control2.y,b.x,b.y);
    return p;
  }
  std::vector<vita_mod::Cable> cablesAt(Point<float> point,bool closestOnly=false) const {
    float best=5.f;
    std::vector<vita_mod::Cable> matches;
    for(const auto& c:graph_.cables) {
      auto* a=find(c.from); auto* b=find(c.to);
      if(!a || !b || (!a->visible&&!b->visible)) continue;
      if(lifted_.contains(point.roundToInt()) && c.from.module!=lifted_id_ && c.to.module!=lifted_id_) continue;
      if(vita_mod::fixedAudioCable(graph_,c)) continue;
      Point<float> nearest;
      auto path=curve(a->position,ringEndpoint(*a,*b));
      path.getNearestPoint(point,nearest);
      float distance=nearest.getDistanceFrom(point);
      if(distance>=5.f || distance>best) continue;
      if(closestOnly) {
        best=distance;
        matches.clear(); // Last painted wins an exact tie.
      }
      matches.push_back(c);
    }
    return matches;
  }
};
