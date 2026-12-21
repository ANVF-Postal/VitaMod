// SPDX-License-Identifier: GPL-3.0-or-later
#include "Graph.h"
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <limits>
#include <locale>
#include <sstream>

namespace vitamod {
const char* name(Kind k) noexcept {
    constexpr const char* names[] = {"Wavetable", "Envelope", "LFO", "Random", "Note", "Velocity", "Macro", "Low-pass", "VCA / Mix", "Output"};
    return k < Kind::count ? names[static_cast<int>(k)] : "?";
}
const char* name(Port p) noexcept {
    constexpr const char* names[] = {"Audio", "Phase (cycles)", "Pitch (octaves)", "Wave position", "Level", "Cutoff (4 octaves)", "Rate (octaves)"};
    return p < Port::count ? names[static_cast<int>(p)] : "?";
}
Param parameter(Kind k, int i) noexcept {
    constexpr Param none{"",0,0,0};
    constexpr Param osc[]={{"Tune (st)",-48,48,0},{"Wave position",0,1,0},{"Level",0,1,.8f},{"Initial phase",0,1,0}};
    constexpr Param env[]={{"Attack (s)",.001f,5,.01f},{"Decay (s)",.001f,5,.15f},{"Sustain",0,1,1},{"Release (s)",.005f,5,.2f}};
    constexpr Param lfo[]={{"Rate (Hz)",.01f,100,1},{"Amplitude",0,1,1},{"Phase",0,1,0},none};
    constexpr Param random[]={{"Rate (Hz)",.01f,100,3},{"Amplitude",0,1,1},none,none};
    constexpr Param filter[]={{"Cutoff (Hz)",20,20000,1800},{ "Level",0,1,1},none,none};
    constexpr Param level[]={{"Level",0,1,1},none,none,none};
    constexpr Param macro[]={{"Value",-1,1,0},none,none,none};
    if (i < 0 || i >= 4) return none;
    switch(k) {
        case Kind::oscillator:return osc[i]; case Kind::envelope:return env[i];
        case Kind::lfo:return lfo[i]; case Kind::random:return random[i];
        case Kind::filter:return filter[i]; case Kind::gain:case Kind::output:return level[i];
        case Kind::macro:return macro[i]; default:return none;
    }
}
bool allowsGlobal(Kind k) noexcept { return k==Kind::lfo || k==Kind::random || k==Kind::macro; }
bool accepts(Kind k, Port p) noexcept {
    switch(k) {
        case Kind::oscillator:return p==Port::phase || p==Port::pitch || p==Port::position || p==Port::level;
        case Kind::filter:return p==Port::audio || p==Port::cutoff || p==Port::level;
        case Kind::gain:case Kind::output:return p==Port::audio || p==Port::level;
        case Kind::lfo:case Kind::random:return p==Port::rate || p==Port::level;
        default:return false;
    }
}
int Patch::find(Id id) const noexcept {
    for(int i=0;i<nodeCount && i<maxNodes;++i) if(nodes[i].id==id) return i;
    return -1;
}
Id Patch::add(Kind k, Scope s) noexcept {
    if(nodeCount>=maxNodes || nodeCount<0 || k>=Kind::count || nextId==0 || nextId>=1000000000u ||
       (s==Scope::global && !allowsGlobal(k))) return 0;
    if(k==Kind::output) for(int i=0;i<nodeCount;++i) if(nodes[i].kind==k) return 0;
    Node n; n.id=nextId++; n.kind=k; n.scope=s;
    for(int i=0;i<4;++i) n.p[i]=parameter(k,i).initial;
    nodes[nodeCount++]=n; return n.id;
}
bool Patch::disconnect(int i) noexcept {
    if(i<0 || i>=edgeCount) return false;
    for(int j=i+1;j<edgeCount;++j) edges[j-1]=edges[j];
    --edgeCount; return true;
}
bool Patch::remove(Id id) noexcept {
    int at=find(id); if(at<0 || nodes[at].kind==Kind::output) return false;
    for(int i=edgeCount-1;i>=0;--i) if(edges[i].source==id || edges[i].dest==id) disconnect(i);
    for(int i=at+1;i<nodeCount;++i) nodes[i-1]=nodes[i];
    --nodeCount; return true;
}
bool Patch::connect(Edge e) noexcept {
    if(edgeCount>=maxEdges || edgeCount<0) return false;
    edges[edgeCount++]=e; return true;
}
Patch Patch::initial() noexcept {
    Patch p;
    auto osc=p.add(Kind::oscillator), env=p.add(Kind::envelope), vca=p.add(Kind::gain), out=p.add(Kind::output);
    p.nodes[p.find(vca)].p[0]=0;
    p.connect({osc,vca,Port::audio,1,false});
    p.connect({env,vca,Port::level,1,false});
    p.connect({vca,out,Port::audio,1,false});
    return p;
}
const char* message(Error e) noexcept {
    switch(e) {
        case Error::none:return "OK"; case Error::capacity:return "Module or cable limit exceeded";
        case Error::id:return "Invalid or duplicate module ID"; case Error::kind:return "Unknown module type";
        case Error::scope:return "Invalid scope (voice to global is not supported)";
        case Error::parameter:return "Parameter out of range"; case Error::port:return "Destination port not supported";
        case Error::edge:return "Invalid cable"; case Error::duplicate:return "Cable already exists";
        case Error::cycle:return "Zero-delay cycle: enable 1-sample delay on a cable";
        case Error::output:return "Patch must have exactly one Output (no outgoing cables)";
    } return "Invalid patch";
}
Error compile(const Patch& p, Compiled& into) noexcept {
    if(p.nodeCount<1 || p.nodeCount>maxNodes || p.edgeCount<0 || p.edgeCount>maxEdges) return Error::capacity;
    Compiled c; c.patch=p; int outputs=0;
    std::array<int,maxNodes> degree{}, counts{};
    for(int i=0;i<p.nodeCount;++i) {
        const auto& n=p.nodes[i];
        if(!n.id || n.id>=p.nextId || p.nextId>1000000000u) return Error::id;
        for(int j=0;j<i;++j) if(p.nodes[j].id==n.id) return Error::id;
        if(n.kind>=Kind::count) return Error::kind;
        if(n.scope!=Scope::voice && n.scope!=Scope::global) return Error::scope;
        if(n.scope==Scope::global && !allowsGlobal(n.kind)) return Error::scope;
        if(n.kind==Kind::output) ++outputs;
        for(int k=0;k<4;++k) { auto d=parameter(n.kind,k); if(!std::isfinite(n.p[k]) || n.p[k]<d.min || n.p[k]>d.max) return Error::parameter; }
    }
    if(outputs!=1) return Error::output;
    for(int i=0;i<p.edgeCount;++i) {
        const auto& e=p.edges[i]; int s=p.find(e.source), d=p.find(e.dest);
        if(s<0 || d<0 || !std::isfinite(e.depth) || std::abs(e.depth)>4) return Error::edge;
        if(p.nodes[s].kind==Kind::output) return Error::output;
        if(!accepts(p.nodes[d].kind,e.port)) return Error::port;
        if(p.nodes[s].scope==Scope::voice && p.nodes[d].scope==Scope::global) return Error::scope;
        for(int j=0;j<i;++j) {const auto& other=p.edges[j]; if(e.source==other.source && e.dest==other.dest && e.port==other.port && e.delayed==other.delayed) return Error::duplicate;}
        c.source[i]=s; c.dest[i]=d; ++counts[d]; if(!e.delayed) ++degree[d];
    }
    for(int i=0;i<p.nodeCount;++i) c.begin[i+1]=c.begin[i]+counts[i];
    auto cursor=c.begin;
    for(int i=0;i<p.edgeCount;++i) c.incoming[cursor[c.dest[i]]++]=i;
    for(int i=0;i<p.nodeCount;++i) {
        int n=-1;
        for(int j=0;j<p.nodeCount;++j) if(degree[j]==0) {n=j;break;}
        if(n<0) return Error::cycle;
        c.order[i]=n; degree[n]=-1;
        for(int j=0;j<p.edgeCount;++j) if(c.source[j]==n && !p.edges[j].delayed) --degree[c.dest[j]];
    }
    into=c; return Error::none;
}
std::string encode(const Patch& p) {
    std::ostringstream out; out.imbue(std::locale::classic());
    out<<"VITAMOD 1 "<<p.nextId<<' '<<p.nodeCount<<' '<<p.edgeCount<<'\n'<<std::setprecision(std::numeric_limits<float>::max_digits10);
    for(int i=0;i<p.nodeCount;++i) {const auto& n=p.nodes[i]; out<<n.id<<' '<<int(n.kind)<<' '<<int(n.scope); for(float x:n.p) out<<' '<<x; out<<'\n';}
    for(int i=0;i<p.edgeCount;++i) {const auto& e=p.edges[i]; out<<e.source<<' '<<e.dest<<' '<<int(e.port)<<' '<<e.depth<<' '<<int(e.delayed)<<'\n';}
    return out.str();
}
bool decode(std::string_view text, Patch& into, std::string& error) {
    if(text.size()>65536) {error="Patch too large";return false;}
    std::istringstream in{std::string(text)}; in.imbue(std::locale::classic());
    Patch p; std::string magic; int version=0;
    auto bad=[&](){error="Invalid or unsupported patch format";return false;};
    if(!(in>>magic>>version>>p.nextId>>p.nodeCount>>p.edgeCount) || magic!="VITAMOD" || version!=1 ||
        p.nodeCount<1 || p.nodeCount>maxNodes || p.edgeCount<0 || p.edgeCount>maxEdges) return bad();
    for(int i=0;i<p.nodeCount;++i) {auto& n=p.nodes[i];int k,s;
        if(!(in>>n.id>>k>>s) || k<0 || k>=int(Kind::count) || s<0 || s>1) return bad();
        n.kind=Kind(k);n.scope=Scope(s);for(auto& x:n.p) if(!(in>>x)) return bad();
    }
    for(int i=0;i<p.edgeCount;++i) {auto& e=p.edges[i];int port,d;
        if(!(in>>e.source>>e.dest>>port>>e.depth>>d) || port<0 || port>=int(Port::count) || d<0 || d>1) return bad();
        e.port=Port(port);e.delayed=d==1;
    }
    in>>std::ws; if(!in.eof()) return bad();
    Compiled c;auto result=compile(p,c);if(result!=Error::none){error=message(result);return false;}
    into=p;error.clear();return true;
}
bool Mailbox::publish(const Compiled& graph) noexcept {
    for(int i=0;i<3;++i) {
        bool expected=false;
        if(!used[i].compare_exchange_strong(expected,true,std::memory_order_acq_rel)) continue;
        slots[i]=graph;
        int old=pending.exchange(i,std::memory_order_acq_rel);
        if(old>=0) used[old].store(false,std::memory_order_release);
        return true;
    }
    return false;
}
bool Mailbox::consume(Compiled& graph) noexcept {
    int i=pending.exchange(-1,std::memory_order_acq_rel); if(i<0) return false;
    graph=slots[i];used[i].store(false,std::memory_order_release);return true;
}
}
