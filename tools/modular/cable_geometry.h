// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <algorithm>
#include <cmath>
namespace vita_mod {
enum class CableStyle { S, Curved, Straight };
struct CablePoint { float x=0, y=0; };
struct CableGeometry {
  CablePoint start, control1, control2, end;
  bool straight=false;
};
inline CableGeometry cableGeometry(CablePoint a, CablePoint b, CableStyle style) {
  CableGeometry path{a,a,b,b,false};
  auto clamp=[](float x,float lo,float hi){return std::max(lo,std::min(hi,x));};
  if(style==CableStyle::Straight) { path.straight=true; return path; }
  float dx=b.x-a.x, dy=b.y-a.y;
  if(style==CableStyle::Curved) {
    // Single smooth hanging arc, irrespective of source/destination order.
    // The two controls follow the chord and share a downward sag.
    float sag=clamp(std::hypot(dx,dy)*0.26f,12.f,105.f);
    path.control1={a.x+dx/3.f,a.y+dy/3.f+sag};
    path.control2={a.x+2.f*dx/3.f,a.y+2.f*dy/3.f+sag};
  } else if(std::abs(dy)<24.f) {
    float sag=clamp(std::abs(dx)*0.20f+12.f,12.f,50.f);
    path.control1={a.x,a.y+sag};path.control2={b.x,b.y+sag};
  } else {
    float reach=clamp(std::abs(dy)*0.45f,18.f,130.f);
    path.control1={a.x,a.y+reach};path.control2={b.x,b.y-reach};
  }
  return path;
}
struct KnobRing { CablePoint center; float radius; };
inline KnobRing knobRing(float x,float y,float width,float height,float offset,
                         float arcSize,float scale,float thickness) {
  return {{x+width*.5f,y+height*.5f+offset},
          (arcSize*scale+thickness+0.5f)*.5f+2.f};
}
inline CablePoint cableRingEndpoint(CablePoint from,KnobRing ring) {
  float dx=from.x-ring.center.x,dy=from.y-ring.center.y;
  float distance=std::hypot(dx,dy);
  if(distance<0.01f) return ring.center;
  return {ring.center.x+dx*ring.radius/distance,ring.center.y+dy*ring.radius/distance};
}
inline bool cableGeometrySelfTest() {
  CablePoint a{10,30}, b{310,130};
  auto s=cableGeometry(a,b,CableStyle::S);
  auto c=cableGeometry(a,b,CableStyle::Curved);
  auto r=cableGeometry(b,a,CableStyle::Curved);
  auto l=cableGeometry(a,b,CableStyle::Straight);
  auto ring=knobRing(10,20,80,60,-9,30,1.5f,3);
  auto end=cableRingEndpoint({50,-50},ring);
  return std::abs(ring.center.x-50.f)<.001f && std::abs(ring.center.y-41.f)<.001f &&
    std::abs(ring.radius-26.25f)<.001f && std::abs(end.y-(ring.center.y-ring.radius))<.001f &&
    std::abs(end.x-ring.center.x)<.001f && !s.straight && s.control1.x==a.x && s.control2.x==b.x &&
    !c.straight && c.control1.y>a.y+(b.y-a.y)/3.f &&
    c.control2.y>a.y+2.f*(b.y-a.y)/3.f &&
    std::abs(c.control1.x-r.control2.x)<0.001f &&
    std::abs(c.control1.y-r.control2.y)<0.001f &&
    l.straight && l.start.x==a.x && l.end.y==b.y;
}
}
