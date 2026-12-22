// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#pragma once
#include <cmath>
#include <functional>
#include <memory>
#include <vector>
#include "VoiceLayout.h"

namespace rack {
using namespace vitamod;
inline const juce::Colour bg{0xff10141d}, panel{0xff181e2b}, tile{0xff222a39}, line{0xff354153}, ink{0xffe9eef8}, muted{0xffa2afc4}, mint{0xff80e2c1}, violet{0xffb5a4ff}, gold{0xffefbc79};
inline juce::Rectangle<int> rect(vitamod::ui::Rect r){return {r.x,r.y,r.w,r.h};}
inline juce::Colour colour(Kind kind) {
    if (kind==Kind::oscillator) return violet;
    if (kind==Kind::filter || kind==Kind::gain || kind==Kind::output) return gold;
    return mint;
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
// Fixed source tile: label stays at the top of the tile, just as in the
// reference layout. Unsupported sources remain visibly inactive, not fake controls.
class SourceTile final : public juce::TextButton {
public:
    void paintButton(juce::Graphics& g,bool hovered,bool pressed) override {
        auto b=getLocalBounds().toFloat().reduced(.5f);
        g.setColour(pressed||hovered?tile.brighter(.12f):panel);g.fillRoundedRectangle(b,4);
        g.setColour(line);g.drawRoundedRectangle(b,4,1);
        g.setColour(isEnabled()?mint:line);g.fillRoundedRectangle(4.f,25.f,3.f,juce::jmax(1.f,float(getHeight()-31)),1.5f);
        rack::text(g,getButtonText(),{3,3,getWidth()-6,19},11.f,isEnabled()?ink:muted,juce::Justification::centred);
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
    ModuleCard(Node n, std::function<void(Id,int,float)> edit, std::function<void(Id,juce::Component*)> menu, std::function<void(Id)> route, juce::String displayName): node(n), title(std::move(displayName)) {
        addAndMakeVisible(actions);actions.onClick=[=,this]{menu(node.id,&actions);};
        addAndMakeVisible(routing);routing.onClick=[=,this]{route(node.id);};
        graphical=n.kind==Kind::oscillator||n.kind==Kind::envelope||n.kind==Kind::lfo||n.kind==Kind::random||n.kind==Kind::filter;
        if(graphical){addAndMakeVisible(plot);plot.node=node;}
        for(int i=0;i<4;++i){auto desc=parameter(node.kind,i);if(desc.max<=desc.min)continue;
            auto& s=knobs[i];auto& l=labels[i];addAndMakeVisible(s);addAndMakeVisible(l);s.setSliderStyle(juce::Slider::RotaryHorizontalVerticalDrag);s.setTextBoxStyle(juce::Slider::TextBoxBelow,false,59,17);
            s.setRange(desc.min,desc.max,0);s.setNumDecimalPlacesToDisplay(desc.max>=100?0:2);if(desc.min>0&&desc.max/desc.min>100)s.setSkewFactorFromMidPoint(std::sqrt(desc.min*desc.max));
            s.setColour(juce::Slider::rotarySliderFillColourId,colour(n.kind));s.setValue(node.p[i],juce::dontSendNotification);s.setDoubleClickReturnValue(true,desc.initial);
            s.setName(desc.name);l.setText(n.kind==Kind::oscillator?juce::String(i==0?"Tune":i==1?"Position":i==2?"Level":"Phase"):juce::String(desc.name),juce::dontSendNotification);l.setFont(juce::FontOptions(11.f));l.setJustificationType(juce::Justification::centred);
            s.onValueChange=[this,i,edit]{edit(node.id,i,float(knobs[i].getValue()));};++count;
        }
    }
    void sync(Node n){node=n;plot.node=n;plot.repaint();for(int i=0;i<count;++i)knobs[i].setValue(n.p[i],juce::dontSendNotification);}
    void paint(juce::Graphics& g) override {
        auto b=getLocalBounds().toFloat().reduced(.5f);g.setColour(tile);g.fillRoundedRectangle(b,5);g.setColour(line);g.drawRoundedRectangle(b,5,1);
        g.setColour(colour(node.kind));g.fillRoundedRectangle(7.f,8.f,3.f,15.f,1.5f);
        const bool compact=node.kind==Kind::macro;
        text(g,title,{15,3,getWidth()-(compact?19:getWidth()>300?160:89),24},compact?11.f:14.f);
        if(!compact && getWidth()>300)text(g,node.scope==Scope::global?"GLOBAL":"VOICE",{getWidth()-153,5,58,20},10.f,muted);
    }
    void resized() override {
        auto a=getLocalBounds().reduced(5);
        if(node.kind==Kind::macro){a.removeFromTop(25);auto buttons=a.removeFromBottom(23);actions.setBounds(buttons.removeFromRight(22).reduced(1));routing.setBounds(buttons.reduced(1));if(count){labels[0].setBounds(a.removeFromBottom(15));knobs[0].setBounds(a);}return;}
        auto head=a.removeFromTop(24);actions.setBounds(head.removeFromRight(25).reduced(1));routing.setBounds(head.removeFromRight(47).reduced(1));a.removeFromTop(3);
        auto place=[&](int i,juce::Rectangle<int> b){labels[i].setBounds(b.removeFromBottom(14));knobs[i].setTextBoxStyle(juce::Slider::TextBoxBelow,false,juce::jmax(20,juce::jmin(59,b.getWidth()-4)),17);knobs[i].setBounds(b.reduced(1,0));};
        if(node.kind==Kind::oscillator && count==4){
            const int controls=juce::jmin(144,a.getWidth()*23/100);
            auto left=a.removeFromLeft(controls);auto right=a.removeFromRight(controls);a.reduce(4,0);plot.setBounds(a);
            auto pair=[&](juce::Rectangle<int> b,int first,int second){place(first,b.removeFromLeft(b.getWidth()/2));place(second,b);};
            pair(left,0,2);pair(right,1,3);return;
        }
        if(graphical){auto controls=a.removeFromBottom(juce::jmin(87,a.getHeight()*43/100));plot.setBounds(a.reduced(0,2));a=controls;}
        for(int i=0;i<count;++i)place(i,a.removeFromLeft(a.getWidth()/(count-i)));
    }
    Node node;
private:
    Plot plot;juce::String title;int count=0;bool graphical=false;
    juce::TextButton actions{"..."},routing{"Route"};std::array<juce::Slider,4> knobs;std::array<juce::Label,4> labels;
};
class Rack final : public juce::Component {
public:
    Rack(juce::String title,bool horizontal,int cardHeight): heading(std::move(title)), horizontal(horizontal),cardHeight(cardHeight) {
        addAndMakeVisible(add);addAndMakeVisible(view);view.setViewedComponent(&content,false);view.setScrollBarsShown(!horizontal,horizontal);view.setScrollBarThickness(8);
    }
    void paint(juce::Graphics& g) override {
        auto b=getLocalBounds().toFloat().reduced(.5f);g.setColour(panel);g.fillRoundedRectangle(b,10);g.setColour(line);g.drawRoundedRectangle(b,10,1);
        text(g,heading,{7,3,getWidth()-(heading=="MACROS"?39:53),25},heading=="MACROS"?10.f:12.f,ink);if(cards.empty())text(g,"No modules",{12,46,getWidth()-24,26},12.f,muted);
    }
    void resized() override {auto a=getLocalBounds().reduced(4);auto head=a.removeFromTop(25);add.setBounds(head.removeFromRight(heading=="MACROS"?29:45).reduced(0,1));add.setButtonText(heading=="MACROS"?"+":"+ Add");a.removeFromTop(2);view.setBounds(a);layout();}
    void clear(){cards.clear();}
    void layout(){int w=juce::jmax(1,view.getWidth()-(horizontal?0:8)),h=juce::jmax(1,view.getHeight()-(horizontal?8:0));if(horizontal){const int cw=juce::jmax(218,w/2-4);content.setSize(juce::jmax(w,int(cards.size())*(cw+7)),h);int x=0;for(auto& c:cards){c->setBounds(x,0,cw,h);x+=cw+7;}}
        else {int y=0;for(auto& c:cards){int ch=cardHeight;
            if(heading=="MODULATION"){ch=c->node.kind==Kind::envelope?juce::jmax(170,h*37/100):c->node.kind==Kind::lfo?juce::jmax(200,h*50/100):juce::jmax(135,h*27/100);}
            else if(heading=="GENERATORS")ch=juce::jmax(108,h*24/100);
            else if(heading=="MACROS")ch=juce::jmax(104,h*19/100);
            c->setBounds(0,y,w,ch);y+=ch+5;}content.setSize(w,juce::jmax(h,y));}}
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
        sourceView.setViewedComponent(&sourceContent,false);sourceView.setScrollBarsShown(true,false);sourceView.setScrollBarThickness(7);
        voiceTab.onClick=[this]{showRouting(false);};routeTab.onClick=[this]{showRouting(true);};effectsTab.setEnabled(false);effectsTab.setTooltip("Effects rack is planned; no effects DSP in Sprint 2");
        init.onClick=[this]{replace(Patch::initial());};demo.onClick=[this]{auto p=demoPatch();auto extra=p.add(Kind::oscillator);if(extra){p.nodes[p.find(extra)].p[1]=.7f;p.nodes[p.find(extra)].p[2]=.2f;for(int j=0;j<p.nodeCount;++j)if(p.nodes[j].kind==Kind::gain){p.connect({extra,p.nodes[j].id,vitamod::Port::audio,1,false});break;}}for(int i=0;i<4;++i)p.add(Kind::macro,Scope::global);p.add(Kind::filter);p.add(Kind::random,Scope::global);replace(p);};panic.onClick=[this]{proc.panic=true;report("All voices stopped");};
        macros.add.onClick=[this]{addModule(Kind::macro,Scope::global);};generators.add.onClick=[this]{addModule(Kind::oscillator,Scope::voice);};filters.add.onClick=[this]{addModule(Kind::filter,Scope::voice);};
        modulators.add.onClick=[this]{juce::PopupMenu menu;menu.addItem(1,"Envelope · voice");menu.addItem(2,"LFO · voice");menu.addItem(3,"LFO · global");menu.addItem(4,"Random · voice");menu.addItem(5,"Random · global");menu.showMenuAsync(juce::PopupMenu::Options().withTargetComponent(&modulators.add),[safe=juce::Component::SafePointer<RackEditor>(this)](int n){if(!safe||!n)return;safe->addModule(n==1?Kind::envelope:n<=3?Kind::lfo:Kind::random,n==3||n==5?Scope::global:Scope::voice);});};
        const char* sourceNames[]={"Note","Velocity","Lift","Oct Note","Pressure","Slide","Stereo","Rand"};
        for(int i=0;i<8;++i){auto& b=noteSources[i];addAndMakeVisible(b);b.setButtonText(sourceNames[i]);b.setColour(juce::TextButton::buttonColourId,rack::panel);b.setEnabled(i<2);b.setTooltip(i<2?"Add a note source to the routing graph":"Planned note source; unavailable in this engine");b.onClick=[this,i]{auto k=i==0?Kind::note:Kind::velocity;for(int j=0;j<patch.nodeCount;++j)if(patch.nodes[j].kind==k){openRouting(patch.nodes[j].id);return;}addModule(k,Scope::voice);showRouting(true);};}
        const char* ids[]={"gain","attack","release"};juce::Label* labels[]={&gainLabel,&attackLabel,&releaseLabel};const char* names[]={"Output","Master attack","Master release"};
        for(int i=0;i<3;++i){auto& s=master[i];addAndMakeVisible(s);s.setSliderStyle(juce::Slider::RotaryHorizontalVerticalDrag);s.setTextBoxStyle(juce::Slider::TextBoxBelow,false,60,17);s.setColour(juce::Slider::rotarySliderFillColourId,mint);labels[i]->setText(names[i],juce::dontSendNotification);labels[i]->setJustificationType(juce::Justification::centred);labels[i]->setFont(juce::FontOptions(11.f));attachments[i]=std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment>(proc.parameters(),ids[i],s);}
        keyboard.setColour(juce::MidiKeyboardComponent::whiteNoteColourId,juce::Colour(0xffced8e4));keyboard.setColour(juce::MidiKeyboardComponent::blackNoteColourId,bg);keyboard.setColour(juce::MidiKeyboardComponent::keyDownOverlayColourId,mint);keyboard.setKeyWidth(22.f);keyboard.setAvailableRange(24,96);
        status.setFont(juce::FontOptions(12.f));status.setColour(juce::Label::textColourId,muted);
        patch=proc.snapshot();seen=proc.revision.load();rebuild();showRouting(false);report("Ready · add modules or select Route to assign signals");setResizable(true,true);setResizeLimits(1120,730,1900,1200);setSize(1536,900);startTimerHz(20);
    }
    ~RackEditor() override {stopTimer();setLookAndFeel(nullptr);}
    void paint(juce::Graphics& g) override {
        using namespace rack;g.fillAll(bg);g.setColour(panel);g.fillRect(0,0,getWidth(),60);g.setColour(line);g.drawHorizontalLine(59,0,float(getWidth()));
        text(g,"VitaMod",{20,8,150,40},26.f,ink);text(g,"PATCH  /  SYNTHESIS",{169,16,180,24},11.f,muted);
        if(!routeMode){auto a=bottomBounds.toFloat();g.setColour(panel);g.fillRoundedRectangle(a,10);g.setColour(line);g.drawRoundedRectangle(a,10,1);text(g,"16 VOICES",{bottomBounds.getX()+9,bottomBounds.getY()+4,82,16},11.f,ink);
            text(g,"GLIDE / planned",{bottomBounds.getRight()-114,bottomBounds.getY()+4,107,16},10.f,muted);
            g.setColour(panel);g.fillRoundedRectangle(sourceTitle.toFloat(),5);}
    }
    void resized() override {
        auto a=getLocalBounds().reduced(12);auto top=a.removeFromTop(44);top.removeFromLeft(345);for(auto* b:{&voiceTab,&routeTab,&effectsTab})b->setBounds(top.removeFromLeft(88).reduced(3,5));
        panic.setBounds(top.removeFromRight(76).reduced(3,5));demo.setBounds(top.removeFromRight(105).reduced(3,5));init.setBounds(top.removeFromRight(65).reduced(3,5));a.removeFromTop(12);
        status.setBounds(a.removeFromBottom(23));routing.setBounds(a);if(routeMode||a.getWidth()<1000||a.getHeight()<500)return;
        const auto layout=vitamod::ui::voiceLayout({a.getX(),a.getY(),a.getWidth(),a.getHeight()});
        macros.setBounds(rack::rect(layout.macros));generators.setBounds(rack::rect(layout.generators));filters.setBounds(rack::rect(layout.filters));
        sourceTitle=rack::rect(layout.navigator);sourceView.setBounds(sourceTitle.reduced(3));layoutSource();modulators.setBounds(rack::rect(layout.modulators));
        for(int i=0;i<8;++i)noteSources[i].setBounds(rack::rect(layout.noteSources[i]));
        bottomBounds=rack::rect(layout.performance);auto controls=bottomBounds.reduced(8);controls.removeFromTop(17);
        juce::Label* labels[]={&gainLabel,&attackLabel,&releaseLabel};for(int i=0;i<3;++i){auto col=controls.removeFromLeft(controls.getWidth()/(3-i));labels[i]->setBounds(col.removeFromBottom(15));master[i].setBounds(col.reduced(1,0));}
        keyboard.setBounds(rack::rect(layout.keyboard));keyboard.setKeyWidth(float(keyboard.getWidth())/43.f);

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
        std::array<int,static_cast<size_t>(Kind::count)> ordinal{};
        auto append=[&](Node n){auto index=rackIndex(n.kind);int number=++ordinal[static_cast<size_t>(n.kind)];
            juce::String prefix=n.kind==Kind::oscillator?"OSC":n.kind==Kind::filter?"FILTER":n.kind==Kind::envelope?"ENV":n.kind==Kind::lfo?"LFO":n.kind==Kind::random?"RAND":"MACRO";
            auto title=prefix+" "+juce::String(number);
            auto card=std::make_unique<rack::ModuleCard>(n,[this](Id id,int j,float v){edit(id,j,v);},[this](Id id,juce::Component* c){context(id,c);},[this](Id id){openRouting(id);},title);racks[size_t(index)]->insert(std::move(card));
            if(index==3){auto b=std::make_unique<juce::TextButton>(title);int outgoing=0;for(int j=0;j<patch.edgeCount;++j)if(patch.edges[j].source==n.id)++outgoing;b->setTooltip(juce::String(outgoing)+" outgoing assignments · click to locate editor");b->onClick=[this,n]{modulators.jump(n.id);};sourceContent.addAndMakeVisible(*b);sourceButtons.push_back(std::move(b));}};
        for(auto k:{Kind::macro,Kind::oscillator,Kind::filter,Kind::envelope,Kind::lfo,Kind::random})for(int i=0;i<patch.nodeCount;++i)if(patch.nodes[i].kind==k)append(patch.nodes[i]);
        for(size_t i=0;i<racks.size();++i){racks[i]->layout();racks[i]->view.setViewPosition(scroll[i]);racks[i]->repaint();}layoutSource();sourceView.setViewPosition(sourceScroll);}
    void layoutSource(){int w=juce::jmax(1,sourceView.getWidth()-7),h=juce::jmax(1,sourceView.getHeight());int row=juce::jmax(42,h/8);sourceContent.setSize(w,juce::jmax(h,int(sourceButtons.size())*(row+4)));int y=0;for(auto& b:sourceButtons){b->setBounds(0,y,w,row);y+=row+4;}}
    void sync(){for(auto* r:{&macros,&generators,&filters,&modulators})for(auto& c:r->cards)if(auto i=patch.find(c->node.id);i>=0)c->sync(patch.nodes[i]);}
    void timerCallback() override {auto v=proc.revision.load();if(v!=seen){auto p=proc.snapshot();bool changed=p.nodeCount!=patch.nodeCount||p.edgeCount!=patch.edgeCount;for(int i=0;!changed&&i<p.nodeCount;++i)changed=p.nodes[i].id!=patch.nodes[i].id||p.nodes[i].kind!=patch.nodes[i].kind||p.nodes[i].scope!=patch.nodes[i].scope;for(int i=0;!changed&&i<p.edgeCount;++i)changed=p.edges[i].source!=patch.edges[i].source||p.edges[i].dest!=patch.edges[i].dest||p.edges[i].port!=patch.edges[i].port;patch=p;seen=v;if(changed)rebuild();else sync();}}
    VitaModProcessor& proc;rack::Theme theme;Patch patch{};unsigned seen=0;bool routeMode=false;
    rack::Rack macros,generators,filters,modulators;juce::Component sourceContent;juce::Viewport sourceView;std::vector<std::unique_ptr<juce::TextButton>> sourceButtons;
    juce::MidiKeyboardComponent keyboard;GraphEditor routing;juce::TextButton voiceTab{"Voice"},routeTab{"Routing"},effectsTab{"Effects"},init{"Init"},demo{"Rack demo"},panic{"Panic"};
    juce::Label status,gainLabel,attackLabel,releaseLabel;std::array<rack::SourceTile,8> noteSources;std::array<juce::Slider,3> master;std::array<std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment>,3> attachments;juce::Rectangle<int> bottomBounds,sourceTitle;
};
