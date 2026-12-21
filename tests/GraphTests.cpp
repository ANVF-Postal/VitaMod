// SPDX-License-Identifier: GPL-3.0-or-later
#include "GraphSynth.h"
#include "VitalPrimitives.h"
#include <atomic>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <thread>

using namespace vitamod;
void require(bool ok,const char* msg){if(!ok){std::cerr<<"FAIL: "<<msg<<'\n';std::exit(1);}}
Compiled checked(const Patch& p){Compiled c;require(compile(p,c)==Error::none,"valid graph");return c;}
int main(){
    require(std::abs(vital_dsp::sin(.25f)-1)<1e-6f,"Vital sine peak");
    require(vital_dsp::catmull(-1,0,1,2,.5f)==.5f,"Vital interpolation linear ramp");
    float state=0;require(vital_dsp::onePole(1,.25f,state)==.25f && state==.5f,"Vital filter recurrence");
    auto p=Patch::initial();auto initial=checked(p);
    std::string error;Patch round;
    require(decode(encode(p),round,error)&&encode(round)==encode(p),"patch round trip");
    require(!decode("VITAMOD 2 9 1 0",round,error),"unknown schema");
    require(!decode(encode(p)+" trailing",round,error),"trailing text");
    require(!decode("VITAMOD 1 999 999 0",round,error),"oversize node count");
    auto invalid=p;invalid.nodes[0].p[0]=std::numeric_limits<float>::quiet_NaN();
    Compiled temp;require(compile(invalid,temp)==Error::parameter,"NaN rejected");
    Id oscillator=p.nodes[0].id, envelope=p.nodes[1].id, vca=p.nodes[2].id,out=p.nodes[3].id;
    auto mod=p.add(Kind::oscillator); p.nodes[p.find(mod)].p[0]=12;
    auto lfo=p.add(Kind::lfo,Scope::global), filter=p.add(Kind::filter);
    require(p.disconnect(2),"disconnect default");
    p.connect({mod,oscillator,Port::phase,.3f,false});
    p.connect({lfo,filter,Port::cutoff,.7f,false});
    p.connect({vca,filter,Port::audio,1,false});
    p.connect({filter,out,Port::audio,1,false});
    auto routed=checked(p);
    auto cycle=p;cycle.connect({oscillator,mod,Port::phase,.4f,false});
    require(compile(cycle,temp)==Error::cycle,"reject instantaneous cycle");
    cycle.edges[cycle.edgeCount-1].delayed=true;auto feedback=checked(cycle);
    auto scope=p;scope.connect({oscillator,lfo,Port::rate,1,true});require(compile(scope,temp)==Error::scope,"voice to global rejected");
    auto wrong=p;wrong.connect({lfo,envelope,Port::audio,1,false});require(compile(wrong,temp)==Error::port,"wrong port");
    wrong=p;wrong.connect(p.edges[0]);require(compile(wrong,temp)==Error::duplicate,"duplicate cable");
    wrong=p;wrong.connect({out,oscillator,Port::phase,1,true});require(compile(wrong,temp)==Error::output,"output cannot source");
    auto deleted=p;require(deleted.remove(mod),"remove module");
    for(int i=0;i<deleted.edgeCount;++i)require(deleted.edges[i].source!=mod&&deleted.edges[i].dest!=mod,"remove incident cables");
    require(deleted.add(Kind::oscillator)>mod,"monotonic IDs");checked(deleted);
    require(!deleted.remove(out),"output permanent");

    GraphSynth a,b;
    for(double rate:{44100.,48000.,96000.}){
        a.apply(initial);a.prepare(rate);a.setParameters(1,.001f,.02f);
        require(a.nextSample()==0,"idle silent");a.noteOn(1,69,1);
        int crossings=0;float prev=0;double energy=0;
        for(int i=0;i<int(rate);++i){float y=a.nextSample();if(prev<=0&&y>0)++crossings;prev=y;energy+=y*y;require(std::isfinite(y),"finite");}
        require(crossings>=439&&crossings<=441&&energy>10,"pitch/energy");
        a.noteOff(2,69);require(a.voiceSignal(0,oscillator)!=0,"channel state");
        a.noteOff(1,69);for(int i=0;i<int(rate*.3);++i)a.nextSample();
        require(a.nextSample()==0,"release ends");
        a.apply(routed);b.apply(routed);a.prepare(rate);b.prepare(rate);
        a.noteOn(1,69,1);b.noteOn(1,69,1);
        double delta=0,modMotion=0;float last=0;
        auto unmod=p;unmod.edges[2].depth=0; // actual PM edge index 2 after removing vca->out
        b.apply(checked(unmod));
        for(int i=0;i<4096;++i){auto y=a.nextSample();auto z=b.nextSample();delta+=std::abs(y-z);float m=a.voiceSignal(0,mod);modMotion+=std::abs(m-last);last=m;}
        require(delta>1&&modMotion>10,"audio-rate phase modulation alters rendered signal");
        auto old=a.voiceSignal(0,oscillator);a.apply(checked(deleted));require(a.voiceSignal(0,oscillator)==old,"preserve node state on edit");
        a.apply(feedback);
        for(int n=0;n<40;++n)a.noteOn(1,40+n,1);
        for(int i=0;i<10000;++i){auto y=a.nextSample();require(std::isfinite(y)&&std::abs(y)<=1,"bounded poly feedback");}
        a.allNotesOff(1,true);require(a.nextSample()==0,"panic");
    }
    // Exact one-sample delayed self edge: VCA receives constant one plus
    // previous output * 0.5; use a global macro as a controlled source.
    Patch loop;Id constant=loop.add(Kind::macro,Scope::global),mix=loop.add(Kind::gain), output=loop.add(Kind::output);
    loop.nodes[0].p[0]=1;
    loop.connect({constant,mix,Port::audio,1,false});loop.connect({mix,mix,Port::audio,.5f,true});loop.connect({mix,output,Port::audio,1,false});
    a.apply(checked(loop));a.prepare(48000);a.noteOn(1,60,1);a.nextSample();require(a.voiceSignal(0,mix)==1,"delay sample 1");
    a.nextSample();require(a.voiceSignal(0,mix)==1.5f,"delay sample 2");a.nextSample();require(a.voiceSignal(0,mix)==1.75f,"delay sample 3");
    // Concurrent single-producer/single-consumer publication.
    Mailbox mailbox;std::atomic<bool> done=false;std::atomic<int> consumed=0;
    std::thread reader([&]{Compiled c;while(true){if(mailbox.consume(c)){require(compile(c.patch,temp)==Error::none,"mailbox coherent");++consumed;}else if(done.load())break;}});
    for(int i=0;i<20000;++i)require(mailbox.publish(i%2?routed:feedback),"mailbox availability");
    done=true;reader.join();require(consumed>0,"mailbox consumed");
    std::cout<<"Graph, modulation, feedback, state, mailbox and render checks passed.\n";
}
