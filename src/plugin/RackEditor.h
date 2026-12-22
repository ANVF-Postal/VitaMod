// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#pragma once
#include <cmath>
#include <functional>
#include <memory>
#include <vector>

namespace rack {
using namespace vitamod;
inline const juce::Colour bg{0xff10141d}, panel{0xff181e2b}, tile{0xff222a39}, line{0xff354153}, ink{0xffe9eef8}, muted{0xffa2afc4}, mint{0xff80e2c1}, violet{0xffb5a4ff}, gold{0xffefbc79};
inline juce::Colour colour(Kind kind) {
    if (kind==Kind::oscillator) return mint;
    if (kind==Kind::filter || kind==Kind::gain || kind==Kind::output) return gold;
    return violet;
}
inline void text(juce::Graphics& g, juce::String s, juce::Rectangle<int> b, float size=13.f, juce::Colour c=ink, juce::Justification alignment=juce::Justification::centredLeft) {
    g.setColour(c);g.setFont(juce::FontOptions(size));g.drawFittedText(s,b,alignment,1);
}
class Theme final : public juce::LookAndFeel_V4 {
public:
    Theme() {
        setColour(juce::TextButton::buttonColourId,tile);setColour(juce::TextButton::buttonOnColourId,mint);
        setColour(juce::TextButton::textColourOffId,ink);setColour(juce::TextButton::textColourOnId,bg);
        setColour(juce::Label::textColourId,muted);setColour(juce::Slider::textBoxTextColourId,ink);
        setColour(juce::Slider::textBoxBackgroundColourId,panel);setColour(juce::Slider::textBoxOutlineColourId,juce::Colours::transparentBlack);
        setColour(juce::ScrollBar::thumbColourId,line);setColour(juce::PopupMenu::backgroundColourId,tile);
        setColour(juce::PopupMenu::textColourId,ink);setColour(juce::PopupMenu::highlightedBackgroundColourId,line);
        setColour(juce::PopupMenu::highlightedTextColourId,ink);
    }
    void drawRotarySlider(juce::Graphics& g,int x,int y,int w,int h,float pos,float start,float end,juce::Slider& s) override {
        float r=juce::jmin(float(w),float(h))*.39f;float cx=x+w*.5f,cy=y+h*.5f;
        auto dial=juce::Rectangle<float>(cx-r,cy-r,r*2,r*2);
        g.setColour(bg);g.fillEllipse(dial.expanded(3));g.setColour(line);g.drawEllipse(dial,1.f);
        juce::Path track;track.addCentredArc(cx,cy,r+2,r+2,0,start,end,true);
        g.setColour(line);g.strokePath(track,juce::PathStrokeType(2.5f,juce::PathStrokeType::curved,juce::PathStrokeType::rounded));
        juce::Path active;active.addCentredArc(cx,cy,r+2,r+2,0,start,start+(end-start)*pos,true);
        auto accent=s.findColour(juce::Slider::rotarySliderFillColourId);g.setColour(accent);g.strokePath(active,juce::PathStrokeType(3.f,juce::PathStrokeType::curved,juce::PathStrokeType::rounded));
        g.setColour(tile);g.fillEllipse(dial.reduced(4));
        const float a=start+(end-start)*pos;g.setColour(ink);g.drawLine(cx+std::sin(a)*r*.35f,cy-std::cos(a)*r*.35f,cx+std::sin(a)*r*.76f,cy-std::cos(a)*r*.76f,2.f);
    }
};
class Plot final : public juce::Component {
public:
    Node node{};
    void paint(juce::Graphics& g) override {
        auto b=getLocalBounds().toFloat().reduced(1);g.setColour(bg);g.fillRoundedRectangle(b,6);g.setColour(line);g.drawRoundedRectangle(b,6,1);
        auto plot=b.reduced(9);auto x=plot.getX(),y=plot.getY(),w=plot.getWidth(),h=plot.getHeight();
        g.setColour(line.withAlpha(.52f));for(int i=1;i<8;++i)g.drawVerticalLine(int(x+w*i/8),y,y+h);for(int i=1;i<4;++i)g.drawHorizontalLine(int(y+h*i/4),x,x+w);
        juce::Path path;auto push=[&](float t,float v,bool first){auto px=x+t*w,py=y+h*(1-v);if(first)path.startNewSubPath(px,py);else path.lineTo(px,py);};
        if(node.kind==Kind::envelope){float a=node.p[0],d=node.p[1],r=node.p[3],sum=a+d+r+.6f;push(0,0,true);push(a/sum,1,false);push((a+d)/sum,node.p[2],false);push((a+d+.6f)/sum,node.p[2],false);push(1,0,false);}
        else for(int i=0;i<=160;++i){float t=float(i)/160.f,v=0.5f;const float a=t*juce::MathConstants<float>::twoPi;
            if(node.kind==Kind::oscillator){float pos=node.p[1]*3.f;int frame=juce::jmin(2,int(pos));auto sample=[&](int f){float value=0;for(int h=1;h<=32;++h){float weight=0;if(f==0)weight=h==1?1.f:0.f;if(f==1&&h%2)weight=(h/2%2?-1.f:1.f)/float(h*h);if(f==2)weight=(h%2?1.f:-1.f)/h;if(f==3&&h%2)weight=1.f/h;value+=weight*std::sin(a*h);}return value*(f==1?.98f:f==2?.63f:f==3?.78f:1.f);};v=.5f+juce::jlimit(-1.f,1.f,sample(frame)+(sample(frame+1)-sample(frame))*(pos-frame))*.42f;}
            else if(node.kind==Kind::lfo)v=.5f+.44f*node.p[1]*std::sin(a+node.p[2]*juce::MathConstants<float>::twoPi);
            else if(node.kind==Kind::random)v=.5f+node.p[1]*.38f*std::sin(float(i/16)*7.81f);
            else if(node.kind==Kind::filter){float freq=20.f*std::pow(1000.f,t);v=.92f-.86f*(1.f-1.f/std::sqrt(1.f+std::pow(freq/node.p[0],2.f)));}
            push(t,v,i==0);}
        g.setColour(colour(node.kind).withAlpha(.10f));auto fill=path;fill.lineTo(x+w,y+h);fill.lineTo(x,y+h);fill.closeSubPath();g.fillPath(fill);
        g.setColour(colour(node.kind));g.strokePath(path,juce::PathStrokeType(1.8f,juce::PathStrokeType::curved));
    }
};
class ModuleCard final : public juce::Component {
public:
    ModuleCard(Node n, std::function<void(Id,int,float)> edit, std::function<void(Id,juce::Component*)> menu, std::function<void(Id)> route): node(n) {
        addAndMakeVisible(actions);actions.onClick=[=,this]{menu(node.id,&actions);};
        addAndMakeVisible(routing);routing.onClick=[=,this]{route(node.id);};
        graphical=n.kind==Kind::oscillator||n.kind==Kind::envelope||n.kind==Kind::lfo||n.kind==Kind::random||n.kind==Kind::filter;
        if(graphical){addAndMakeVisible(plot);plot.node=node;}
        for(int i=0;i<4;++i){auto desc=parameter(node.kind,i);if(desc.max<=desc.min)continue;
            auto& s=knobs[i];auto& l=labels[i];addAndMakeVisible(s);addAndMakeVisible(l);s.setSliderStyle(juce::Slider::RotaryHorizontalVerticalDrag);s.setTextBoxStyle(juce::Slider::TextBoxBelow,false,59,17);
            s.setRange(desc.min,desc.max,0);s.setNumDecimalPlacesToDisplay(desc.max>=100?0:2);if(desc.min>0&&desc.max/desc.min>100)s.setSkewFactorFromMidPoint(std::sqrt(desc.min*desc.max));
            s.setColour(juce::Slider::rotarySliderFillColourId,colour(n.kind));s.setValue(node.p[i],juce::dontSendNotification);s.setDoubleClickReturnValue(true,desc.initial);
            s.setName(desc.name);l.setText(desc.name,juce::dontSendNotification);l.setFont(juce::FontOptions(11.f));l.setJustificationType(juce::Justification::centred);
            s.onValueChange=[this,i,edit]{edit(node.id,i,float(knobs[i].getValue()));};++count;
        }
    }
    void sync(Node n){node=n;plot.node=n;plot.repaint();for(int i=0;i<count;++i)knobs[i].setValue(n.p[i],juce::dontSendNotification);}
    void paint(juce::Graphics& g) override {
        auto b=getLocalBounds().toFloat().reduced(.5f);g.setColour(tile);g.fillRoundedRectangle(b,9);g.setColour(line);g.drawRoundedRectangle(b,9,1);
        g.setColour(colour(node.kind));g.fillRoundedRectangle(10.f,13.f,4.f,18.f,2.f);
        text(g,juce::String(name(node.kind))+"  "+juce::String(int(node.id)),{22,7,getWidth()-31,24},15.f);
        text(g,node.scope==Scope::global?"GLOBAL":"VOICE",{12,32,getWidth()-94,15},10.f,muted);
    }
    void resized() override {
        auto a=getLocalBounds().reduced(10);a.removeFromTop(20);auto head=a.removeFromTop(22);actions.setBounds(head.removeFromRight(25).reduced(1,1));routing.setBounds(head.removeFromRight(45).reduced(1,1));a.removeFromTop(3);
        if(graphical)plot.setBounds(a.removeFromTop(juce::jmax(40,a.getHeight()-90)));a.removeFromTop(4);
        for(int i=0;i<count;++i){auto col=a.removeFromLeft(a.getWidth()/(count-i));labels[i].setBounds(col.removeFromBottom(16));knobs[i].setBounds(col.reduced(2,0));}
    }
    Node node;
private:
    Plot plot;int count=0;bool graphical=false;
    juce::TextButton actions{"..."},routing{"Route"};std::array<juce::Slider,4> knobs;std::array<juce::Label,4> labels;
};
class Rack final : public juce::Component {
public:
    Rack(juce::String title,bool horizontal,int cardHeight): heading(std::move(title)), horizontal(horizontal),cardHeight(cardHeight) {
        addAndMakeVisible(add);addAndMakeVisible(view);view.setViewedComponent(&content,false);view.setScrollBarsShown(!horizontal,horizontal);view.setScrollBarThickness(8);
    }
    void paint(juce::Graphics& g) override {
        auto b=getLocalBounds().toFloat().reduced(.5f);g.setColour(panel);g.fillRoundedRectangle(b,10);g.setColour(line);g.drawRoundedRectangle(b,10,1);
        text(g,heading,{12,4,getWidth()-70,30},13.f,ink);if(cards.empty())text(g,"No modules",{12,46,getWidth()-24,26},12.f,muted);
    }
    void resized() override {auto a=getLocalBounds().reduced(8);auto head=a.removeFromTop(30);add.setBounds(head.removeFromRight(48).reduced(0,2));a.removeFromTop(5);view.setBounds(a);layout();}
    void clear(){cards.clear();}
    void layout(){int w=juce::jmax(1,view.getWidth()-10),h=juce::jmax(1,view.getHeight()-10);if(horizontal){const int cw=juce::jmax(218,w/2-4);content.setSize(juce::jmax(w,int(cards.size())*(cw+7)),h);int x=0;for(auto& c:cards){c->setBounds(x,0,cw,h);x+=cw+7;}}
        else {content.setSize(w,juce::jmax(h,int(cards.size())*(cardHeight+7)));int y=0;for(auto& c:cards){c->setBounds(0,y,w,cardHeight);y+=cardHeight+7;}}}
    void insert(std::unique_ptr<ModuleCard> c){content.addAndMakeVisible(*c);cards.push_back(std::move(c));}
    void jump(Id id){for(const auto& c:cards)if(c->node.id==id){view.setViewPosition(c->getX(),c->getY());break;}}
    juce::String heading;bool horizontal;int cardHeight;juce::TextButton add{"+ Add"};juce::Component content;juce::Viewport view;std::vector<std::unique_ptr<ModuleCard>> cards;
};
}

class RackEditor final : public juce::AudioProcessorEditor, private juce::Timer {
public:
    explicit RackEditor(VitaModProcessor& processor): AudioProcessorEditor(processor),proc(processor),
        macros("MACROS",false,120),generators("GENERATORS",false,204),filters("FILTERS",true,186),modulators("MODULATION",false,204),
        keyboard(proc.keyboard,juce::MidiKeyboardComponent::horizontalKeyboard),routing(proc) {
        using namespace rack;
        setLookAndFeel(&theme);
        for(auto* c:std::initializer_list<juce::Component*>{&macros,&generators,&filters,&modulators,&sourceView,&keyboard,&routing,&voiceTab,&routeTab,&effectsTab,&init,&demo,&panic,&status,&gainLabel,&attackLabel,&releaseLabel})addAndMakeVisible(c);
        sourceView.setViewedComponent(&sourceContent,false);sourceView.setScrollBarsShown(false,true);sourceView.setScrollBarThickness(7);
        voiceTab.onClick=[this]{showRouting(false);};routeTab.onClick=[this]{showRouting(true);};effectsTab.setEnabled(false);effectsTab.setTooltip("Effects rack is planned; no effects DSP in Sprint 2");
        init.onClick=[this]{replace(Patch::initial());};demo.onClick=[this]{auto p=demoPatch();p.add(Kind::macro,Scope::global);p.add(Kind::random,Scope::global);replace(p);};panic.onClick=[this]{proc.panic=true;report("All voices stopped");};
        macros.add.onClick=[this]{addModule(Kind::macro,Scope::global);};generators.add.onClick=[this]{addModule(Kind::oscillator,Scope::voice);};filters.add.onClick=[this]{addModule(Kind::filter,Scope::voice);};
        modulators.add.onClick=[this]{juce::PopupMenu menu;menu.addItem(1,"Envelope · voice");menu.addItem(2,"LFO · voice");menu.addItem(3,"LFO · global");menu.addItem(4,"Random · voice");menu.addItem(5,"Random · global");menu.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(&modulators.add),[safe=juce::Component::SafePointer<RackEditor>(this)](int n){if(!safe||!n)return;safe->addModule(n==1?Kind::envelope:n<=3?Kind::lfo:Kind::random,n==3||n==5?Scope::global:Scope::voice);});};
        const char* sourceNames[]={"Note","Velocity","Lift","Oct Note","Pressure","Slide","Stereo","Random"};
        for(int i=0;i<8;++i){auto& b=noteSources[i];addAndMakeVisible(b);b.setButtonText(sourceNames[i]);b.setEnabled(i<2);b.setTooltip(i<2?"Add a note source to the routing graph":"Planned note source; unavailable in this engine");b.onClick=[this,i]{auto k=i==0?Kind::note:Kind::velocity;for(int j=0;j<patch.nodeCount;++j)if(patch.nodes[j].kind==k){openRouting(patch.nodes[j].id);return;}addModule(k,Scope::voice);showRouting(true);};}
        const char* ids[]={"gain","attack","release"};juce::Label* labels[]={&gainLabel,&attackLabel,&releaseLabel};const char* names[]={"Output","Master attack","Master release"};
        for(int i=0;i<3;++i){auto& s=master[i];addAndMakeVisible(s);s.setSliderStyle(juce::Slider::RotaryHorizontalVerticalDrag);s.setTextBoxStyle(juce::Slider::TextBoxBelow,false,60,17);s.setColour(juce::Slider::rotarySliderFillColourId,mint);labels[i]->setText(names[i],juce::dontSendNotification);labels[i]->setJustificationType(juce::Justification::centred);labels[i]->setFont(juce::FontOptions(11.f));attachments[i]=std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment>(proc.parameters(),ids[i],s);}
        keyboard.setColour(juce::MidiKeyboardComponent::whiteNoteColourId,juce::Colour(0xffced8e4));keyboard.setColour(juce::MidiKeyboardComponent::blackNoteColourId,bg);keyboard.setColour(juce::MidiKeyboardComponent::keyDownOverlayColourId,mint);keyboard.setKeyWidth(22.f);keyboard.setAvailableRange(24,96);
        status.setFont(juce::FontOptions(12.f));status.setColour(juce::Label::textColourId,muted);
        patch=proc.snapshot();seen=proc.revision.load();rebuild();showRouting(false);report("Ready · add modules or select Route to assign signals");setResizable(true,true);setResizeLimits(1120,730,1900,1200);setSize(1380,860);startTimerHz(20);
    }
    ~RackEditor() override {stopTimer();setLookAndFeel(nullptr);}
    void paint(juce::Graphics& g) override {
        using namespace rack;g.fillAll(bg);g.setColour(panel);g.fillRect(0,0,getWidth(),60);g.setColour(line);g.drawHorizontalLine(59,0,float(getWidth()));
        text(g,"VitaMod",{20,8,150,40},26.f,ink);text(g,"PATCH  /  SYNTHESIS",{169,16,180,24},11.f,muted);
        if(!routeMode){auto a=bottomBounds.toFloat();g.setColour(panel);g.fillRoundedRectangle(a,10);g.setColour(line);g.drawRoundedRectangle(a,10,1);text(g,"PERFORMANCE   /   16 VOICES",{bottomBounds.getX()+12,bottomBounds.getY()+5,240,20},10.f,muted);
            text(g,"SOURCES",{sourceTitle.getX(),sourceTitle.getY(),sourceTitle.getWidth(),sourceTitle.getHeight()},12.f,violet);text(g,"NOTE SOURCES",{noteTitle.getX(),noteTitle.getY(),noteTitle.getWidth(),noteTitle.getHeight()},11.f,muted);}
    }
    void resized() override {
        auto a=getLocalBounds().reduced(12);auto top=a.removeFromTop(44);top.removeFromLeft(345);for(auto* b:{&voiceTab,&routeTab,&effectsTab})b->setBounds(top.removeFromLeft(88).reduced(3,5));
        panic.setBounds(top.removeFromRight(76).reduced(3,5));demo.setBounds(top.removeFromRight(105).reduced(3,5));init.setBounds(top.removeFromRight(65).reduced(3,5));a.removeFromTop(12);
        status.setBounds(a.removeFromBottom(23));routing.setBounds(a);if(routeMode)return;
        bottomBounds=a.removeFromBottom(112);auto bottom=bottomBounds.reduced(11);bottom.removeFromTop(15);auto controls=bottom.removeFromLeft(244);juce::Label* labels[]={&gainLabel,&attackLabel,&releaseLabel};for(int i=0;i<3;++i){auto col=controls.removeFromLeft(controls.getWidth()/(3-i));labels[i]->setBounds(col.removeFromBottom(16));master[i].setBounds(col.reduced(2,0));}bottom.removeFromLeft(10);keyboard.setBounds(bottom.reduced(0,5));
        a.removeFromBottom(7);auto note=a.removeFromBottom(32);noteTitle=note.removeFromLeft(120);for(int i=0;i<8;++i)noteSources[i].setBounds(note.removeFromLeft(note.getWidth()/(8-i)).reduced(3,2));a.removeFromBottom(8);
        auto left=a.removeFromLeft(152);macros.setBounds(left);a.removeFromLeft(8);auto mid=a.removeFromLeft(a.getWidth()*57/100);a.removeFromLeft(8);auto filterHeight=juce::jmin(235,mid.getHeight()/2);filters.setBounds(mid.removeFromBottom(filterHeight));mid.removeFromBottom(8);generators.setBounds(mid);
        auto source=a.removeFromTop(62);sourceTitle=source.removeFromTop(20);sourceView.setBounds(source);layoutSource();a.removeFromTop(8);modulators.setBounds(a);
    }
private:
    using Kind=vitamod::Kind;using Scope=vitamod::Scope;using Id=vitamod::Id;using Patch=vitamod::Patch;using Node=vitamod::Node;
    void report(juce::String s){status.setText(s,juce::dontSendNotification);}
    bool submit(Patch p){auto error=proc.submit(p);if(error.isNotEmpty()){report(error);return false;}patch=p;seen=proc.revision.load();report("Patch updated");return true;}
    void replace(Patch p){if(submit(p)){proc.panic=true;rebuild();}}
    void addModule(Kind k,Scope scope){auto p=patch;auto id=p.add(k,scope);if(!id){report("Module limit reached");return;}if(k==Kind::oscillator){Id target=0;for(int i=0;i<p.nodeCount;++i)if(p.nodes[i].kind==Kind::gain){target=p.nodes[i].id;break;}if(!target)for(int i=0;i<p.nodeCount;++i)if(p.nodes[i].kind==Kind::output)target=p.nodes[i].id;if(target&&!p.connect({id,target,vitamod::Port::audio,1,false})){report("Cable limit reached");return;}}
        if(submit(p)){rebuild();if(k==Kind::oscillator)generators.jump(id);else if(k==Kind::filter){filters.jump(id);report("Filter added · use Route to connect its input and output");}else if(k==Kind::macro)macros.jump(id);else modulators.jump(id);}}
    void edit(Id id,int index,float value){auto p=patch;auto i=p.find(id);if(i<0)return;p.nodes[i].p[index]=value;submit(p);sync();}
    void context(Id id,juce::Component* anchor){juce::PopupMenu m;m.addItem(1,"Duplicate module");m.addItem(2,"Move earlier");m.addItem(3,"Move later");m.addSeparator();m.addItem(4,"Remove module");m.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(anchor),[safe=juce::Component::SafePointer<RackEditor>(this),id](int choice){if(safe&&choice)safe->moduleAction(id,choice);});}
    void moduleAction(Id id,int action){auto p=patch;auto idx=p.find(id);if(idx<0)return;auto n=p.nodes[idx];if(action==1){auto newId=p.add(n.kind,n.scope);if(!newId){report("Cannot duplicate module");return;}p.nodes[p.find(newId)].p=n.p;}else if(action==4){if(!p.remove(id))return;}else {int dir=action==2?-1:1;for(int j=idx+dir;j>=0&&j<p.nodeCount;j+=dir)if(p.nodes[j].kind==n.kind){std::swap(p.nodes[idx],p.nodes[j]);break;}}if(submit(p))rebuild();}
    void showRouting(bool yes){routeMode=yes;for(auto* c:std::initializer_list<juce::Component*>{&macros,&generators,&filters,&modulators,&sourceView,&keyboard,&gainLabel,&attackLabel,&releaseLabel})c->setVisible(!yes);for(auto& b:noteSources)b.setVisible(!yes);for(auto& s:master)s.setVisible(!yes);routing.setVisible(yes);voiceTab.setToggleState(!yes,juce::dontSendNotification);routeTab.setToggleState(yes,juce::dontSendNotification);resized();repaint();}
    void openRouting(Id id){showRouting(true);routing.focusNode(id);}
    static int rackIndex(Kind k){if(k==Kind::macro)return 0;if(k==Kind::oscillator)return 1;if(k==Kind::filter||k==Kind::gain||k==Kind::output)return 2;return 3;}
    void rebuild(){std::array<rack::Rack*,4> racks{&macros,&generators,&filters,&modulators};std::array<juce::Point<int>,4> scroll{};for(size_t i=0;i<racks.size();++i){scroll[i]=racks[i]->view.getViewPosition();racks[i]->clear();}auto sourceScroll=sourceView.getViewPosition();sourceButtons.clear();
        for(int i=0;i<patch.nodeCount;++i){auto n=patch.nodes[i];auto index=rackIndex(n.kind);if(n.kind!=Kind::output&&n.kind!=Kind::gain&&n.kind!=Kind::note&&n.kind!=Kind::velocity){auto card=std::make_unique<rack::ModuleCard>(n,[this](Id id,int j,float v){edit(id,j,v);},[this](Id id,juce::Component* c){context(id,c);},[this](Id id){openRouting(id);});racks[size_t(index)]->insert(std::move(card));}
            if(index==3||index==0){auto b=std::make_unique<juce::TextButton>(juce::String(vitamod::name(n.kind))+" "+juce::String(int(n.id)));int outgoing=0;for(int j=0;j<patch.edgeCount;++j)if(patch.edges[j].source==n.id)++outgoing;b->setTooltip(juce::String(outgoing)+" outgoing assignments");b->onClick=[this,n,index]{if(n.kind==Kind::note||n.kind==Kind::velocity)openRouting(n.id);else if(index==0)macros.jump(n.id);else modulators.jump(n.id);};sourceContent.addAndMakeVisible(*b);sourceButtons.push_back(std::move(b));}}
        for(size_t i=0;i<racks.size();++i){racks[i]->layout();racks[i]->view.setViewPosition(scroll[i]);racks[i]->repaint();}layoutSource();sourceView.setViewPosition(sourceScroll);}
    void layoutSource(){int w=juce::jmax(sourceView.getWidth(),int(sourceButtons.size())*105);sourceContent.setSize(w,juce::jmax(1,sourceView.getHeight()-8));int x=0;for(auto& b:sourceButtons){b->setBounds(x,0,100,sourceContent.getHeight());x+=105;}}
    void sync(){for(auto* r:{&macros,&generators,&filters,&modulators})for(auto& c:r->cards)if(auto i=patch.find(c->node.id);i>=0)c->sync(patch.nodes[i]);}
    void timerCallback() override {auto v=proc.revision.load();if(v!=seen){auto p=proc.snapshot();bool changed=p.nodeCount!=patch.nodeCount||p.edgeCount!=patch.edgeCount;for(int i=0;!changed&&i<p.nodeCount;++i)changed=p.nodes[i].id!=patch.nodes[i].id||p.nodes[i].kind!=patch.nodes[i].kind||p.nodes[i].scope!=patch.nodes[i].scope;for(int i=0;!changed&&i<p.edgeCount;++i)changed=p.edges[i].source!=patch.edges[i].source||p.edges[i].dest!=patch.edges[i].dest||p.edges[i].port!=patch.edges[i].port;patch=p;seen=v;if(changed)rebuild();else sync();}}
    VitaModProcessor& proc;rack::Theme theme;Patch patch{};unsigned seen=0;bool routeMode=false;
    rack::Rack macros,generators,filters,modulators;juce::Component sourceContent;juce::Viewport sourceView;std::vector<std::unique_ptr<juce::TextButton>> sourceButtons;
    juce::MidiKeyboardComponent keyboard;GraphEditor routing;juce::TextButton voiceTab{"Voice"},routeTab{"Routing"},effectsTab{"Effects"},init{"Init"},demo{"Rack demo"},panic{"Panic"};
    juce::Label status,gainLabel,attackLabel,releaseLabel;std::array<juce::TextButton,8> noteSources;std::array<juce::Slider,3> master;std::array<std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment>,3> attachments;juce::Rectangle<int> bottomBounds,sourceTitle,noteTitle;
};
