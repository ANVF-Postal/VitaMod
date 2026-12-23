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
inline bool cableGeometrySelfTest() {
  CablePoint a{10,30}, b{310,130};
  auto s=cableGeometry(a,b,CableStyle::S);
  auto c=cableGeometry(a,b,CableStyle::Curved);
  auto r=cableGeometry(b,a,CableStyle::Curved);
  auto l=cableGeometry(a,b,CableStyle::Straight);
  return !s.straight && s.control1.x==a.x && s.control2.x==b.x &&
    !c.straight && c.control1.y>a.y+(b.y-a.y)/3.f &&
    c.control2.y>a.y+2.f*(b.y-a.y)/3.f &&
    std::abs(c.control1.x-r.control2.x)<0.001f &&
    std::abs(c.control1.y-r.control2.y)<0.001f &&
    l.straight && l.start.x==a.x && l.end.y==b.y;
}
}
