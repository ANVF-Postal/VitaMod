// SPDX-License-Identifier: GPL-3.0-or-later
#include "GraphSynth.h"
#include "VitalPrimitives.h"
#include <algorithm>
#include <cmath>
#include <numbers>

namespace vitamod {
namespace {
constexpr int tableSize=1024, bands=8, frames=4;
struct Tables {
    using Wave=std::array<float,tableSize>;
    std::array<std::array<Wave,bands>,frames> data{};
    Tables() {
        // Original additive mipmaps: sine, triangle, saw, square. Vital's
        // scalar sine and Catmull interpolation are used in rendering.
        for(int f=0;f<frames;++f) for(int b=0;b<bands;++b) {
            auto& w=data[f][b]; int harmonics=1<<b;
            for(int i=0;i<tableSize;++i) {
                double y=0, a=2*std::numbers::pi*i/tableSize;
                for(int h=1;h<=harmonics;++h) {
                    double weight=0;
                    if(f==0) weight=h==1?1:0;
                    if(f==1 && h%2) weight=((h/2)%2?-1.:1.)/(h*h);
                    if(f==2) weight=(h%2?1.:-1.)/h;
                    if(f==3 && h%2) weight=1./h;
                    y+=weight*std::sin(a*h);
                }
                w[i]=float(y)*(f==1?0.98f:f==2?0.63f:f==3?0.78f:1.f);
            }
        }
    }
};
const Tables& tables() {static const Tables t;return t;}
double wrap(double x) noexcept {return x-std::floor(x);}
float clamp(float x,float a,float b) noexcept {return std::clamp(x,a,b);}
float safe(float x) noexcept {return std::isfinite(x)?clamp(x,-8,8):0;}
float wave(float position,double phase,double hz,double rate) noexcept {
    double samples=wrap(phase)*tableSize;
    int i=int(samples); float t=float(samples-i);
    int band=0; while(band+1<bands && (1<<(band+1))*hz<rate*.44) ++band;
    auto read=[&](int f) {
        auto& w=tables().data[f][band]; auto at=[&](int x){return w[(x+tableSize)&(tableSize-1)];};
        return vital_dsp::catmull(at(i-1),at(i),at(i+1),at(i+2),t);
    };
    float pos=clamp(position,0,1)*(frames-1);
    int f=std::min(int(pos),frames-2);float frac=pos-f;
    float a=read(f),b=read(f+1);return a+(b-a)*frac;
}
float randomBipolar(uint32_t& state) noexcept {
    state^=state<<13;state^=state>>17;state^=state<<5;
    return float(state>>8)*(2.f/16777215.f)-1.f;
}
}
GraphSynth::GraphSynth() { (void)tables(); Compiled c; compile(Patch::initial(),c); apply(c); reset(); }
void GraphSynth::prepare(double sampleRate) noexcept {rate=std::isfinite(sampleRate)&&sampleRate>=8000?sampleRate:48000;reset();}
void GraphSynth::startState(NodeState& s,const Node& n,uint32_t seed) noexcept {
    s={};s.rng=seed?seed:1;s.held=randomBipolar(s.rng);
    if(n.kind==Kind::oscillator) s.phase=n.p[3];
    if(n.kind==Kind::lfo) s.phase=n.p[2];
}
void GraphSynth::reset() noexcept {
    voices={};clock=0;
    for(int i=0;i<graph.patch.nodeCount;++i) startState(globals[i],graph.patch.nodes[i],graph.patch.nodes[i].id*2654435761u);
}
void GraphSynth::apply(const Compiled& c) noexcept {
    // Remap live DSP state by stable ID, not list index. Newly added nodes
    // are initialized; removed nodes disappear at the next block boundary.
    auto remap=[&](State& states,uint32_t seed) {
        State next{};
        for(int i=0;i<c.patch.nodeCount;++i) {
            auto& n=c.patch.nodes[i];int old=graph.patch.find(n.id);
            if(old>=0 && graph.patch.nodes[old].kind==n.kind && graph.patch.nodes[old].scope==n.scope) next[i]=states[old];
            else startState(next[i],n,seed^n.id*2654435761u);
        } states=next;
    };
    remap(globals,15);for(auto& v:voices) remap(v.state,uint32_t(v.age));
    graph=c;
    for(int i=0;i<graph.patch.nodeCount;++i) if(graph.patch.nodes[i].kind==Kind::output) outputIndex=i;
}
void GraphSynth::setParameters(float g,float a,float r) noexcept {
    gain=std::isfinite(g)?clamp(g,0,1):0;
    attack=std::isfinite(a)?clamp(a,.001f,2):.01f;
    releaseTime=std::isfinite(r)?clamp(r,.005f,5):.2f;
}
void GraphSynth::noteOn(int channel,int note,float velocity) noexcept {
    if(channel<1||channel>16||note<0||note>127||!std::isfinite(velocity)) return;
    if(velocity<=0){noteOff(channel,note);return;}
    Voice* v=nullptr;
    for(auto& x:voices) if(x.channel==channel && x.note==note && x.gate){v=&x;break;}
    if(!v) for(auto& x:voices) if(x.note<0){v=&x;break;}
    if(!v){v=&voices.front();for(auto& x:voices) if((!x.gate&&v->gate)||(x.gate==v->gate&&x.age<v->age))v=&x;}
    *v={};v->channel=channel;v->note=note;v->velocity=clamp(velocity,0,1);v->gate=true;v->age=++clock;
    for(int i=0;i<graph.patch.nodeCount;++i)startState(v->state[i],graph.patch.nodes[i],uint32_t(v->age)^graph.patch.nodes[i].id*2654435761u);
}
void GraphSynth::release(Voice& v) noexcept {
    if(!v.gate) return;
    v.gate=false;float duration=releaseTime;
    for(int i=0;i<graph.patch.nodeCount;++i) if(graph.patch.nodes[i].kind==Kind::envelope) duration=std::max(duration,graph.patch.nodes[i].p[3]);
    v.releaseStep=v.life/float(rate*duration);
}
void GraphSynth::noteOff(int channel,int note) noexcept {for(auto& v:voices)if(v.note==note&&v.channel==channel)release(v);}
void GraphSynth::allNotesOff(int channel,bool immediate) noexcept {for(auto& v:voices) if(v.note>=0&&(channel==0||v.channel==channel)){if(immediate)v={};else release(v);}}
float GraphSynth::tickNode(int i,State& states,const Voice* voice) noexcept {
    const auto& n=graph.patch.nodes[i];auto& s=states[i];const auto& p=n.p;
    std::array<float,int(Port::count)> input{};
    for(int j=graph.begin[i];j<graph.begin[i+1];++j) {
        int edge=graph.incoming[j],from=graph.source[edge];auto& e=graph.patch.edges[edge];
        auto& src=graph.patch.nodes[from].scope==Scope::global?globals[from]:states[from];
        input[int(e.port)]+=(e.delayed?src.previous:src.value)*e.depth;
    }
    auto in=[&](Port port){return safe(input[int(port)]);};
    auto level=[&](float base){return clamp(base+in(Port::level),0,2);};
    float value=0;
    switch(n.kind) {
        case Kind::oscillator:{
            double hz=440*std::exp2((double(voice->note)-69+p[0])/12+clamp(in(Port::pitch),-8,8));
            hz=std::min(hz,rate*.45);
            value=wave(p[1]+in(Port::position),s.phase+in(Port::phase),hz,rate)*level(p[2]);
            s.phase=wrap(s.phase+hz/rate);break;}
        case Kind::envelope:{
            if(!voice->gate && s.stage!=3){s.stage=3;s.releaseStep=s.envelope/float(rate*p[3]);}
            if(s.stage==0){s.envelope+=1/float(rate*p[0]);if(s.envelope>=1){s.envelope=1;s.stage=1;}}
            else if(s.stage==1){s.envelope-= (1-p[2])/float(rate*p[1]);if(s.envelope<=p[2]){s.envelope=p[2];s.stage=2;}}
            else if(s.stage==2)s.envelope=p[2];
            else s.envelope=std::max(0.f,s.envelope-s.releaseStep);
            value=s.envelope;break;}
        case Kind::lfo:{
            value=vital_dsp::sin(float(wrap(s.phase+.5)-.5))*level(p[1]);
            s.phase=wrap(s.phase+std::min(double(p[0])*std::exp2(clamp(in(Port::rate),-8,8)),rate*.45)/rate);break;}
        case Kind::random:{
            value=s.held*level(p[1]);
            s.phase+=std::min(double(p[0])*std::exp2(clamp(in(Port::rate),-8,8)),rate*.45)/rate;
            if(s.phase>=1){s.phase=wrap(s.phase);s.held=randomBipolar(s.rng);}break;}
        case Kind::note:value=(float(voice->note)-60)/60;break;
        case Kind::velocity:value=voice->velocity;break;
        case Kind::macro:value=p[0];break;
        case Kind::filter:{
            float hz=clamp(p[0]*std::exp2(4*in(Port::cutoff)),20,float(rate*.45));
            value=vital_dsp::onePole(in(Port::audio),vital_dsp::coefficient(hz,float(rate)),s.memory)*level(p[1]);
            s.memory=safe(s.memory);break;}
        case Kind::gain:case Kind::output:value=in(Port::audio)*level(p[0]);break;
        default:break;
    }
    s.value=safe(value);return s.value;
}
float GraphSynth::nextSample() noexcept {
    for(int i=0;i<graph.patch.nodeCount;++i)globals[i].previous=globals[i].value;
    for(int i=0;i<graph.patch.nodeCount;++i){int n=graph.order[i];if(graph.patch.nodes[n].scope==Scope::global)tickNode(n,globals,nullptr);}
    float sum=0;
    for(auto& v:voices) {
        if(v.note<0)continue;
        if(v.gate)v.life=std::min(1.f,v.life+1/float(rate*attack));
        else {v.life-=v.releaseStep;if(v.life<=.000001f){v={};continue;}}
        for(int i=0;i<graph.patch.nodeCount;++i)v.state[i].previous=v.state[i].value;
        for(int i=0;i<graph.patch.nodeCount;++i){int n=graph.order[i];if(graph.patch.nodes[n].scope==Scope::voice)tickNode(n,v.state,&v);}
        sum+=v.state[outputIndex].value*v.life*v.velocity;
    }
    return std::tanh(sum*.125f)*gain;
}
float GraphSynth::voiceSignal(int voice,Id id)const noexcept {
    int i=graph.patch.find(id);if(i<0||voice<0||voice>=maxVoices)return 0;
    return graph.patch.nodes[i].scope==Scope::global?globals[i].value:voices[voice].state[i].value;
}
}
