# VitaMod contributors. GPL-3.0-or-later.
def apply(write, replace, modular):
    write("src/synthesis/modules/modulation_routes.h", (modular/"modulation_routes.h").read_text())
    p="src/interface/editor_sections/modulation_matrix.cpp"
    replace(p,'#include "modulation_matrix.h"', '''#include "modulation_matrix.h"
#include "modulation_routes.h"''')
    replace(p,'g.drawText("SOURCE", row_height, 0, bipolar_x - row_height, title_width, Justification::centred);',
            '''int split=(bipolar_x+row_height)/2;
  g.drawText("SOURCE", row_height, 0, split-row_height, title_width, Justification::centred);
  g.drawText("ROUTES +", split, 0, bipolar_x-split, title_width, Justification::centred);''')
    replace(p,'void ModulationMatrix::mouseDown(const MouseEvent& e) {','''void ModulationMatrix::mouseDown(const MouseEvent& e) {
  const int end=getWidth()*kSourceWidthPercent+getRowHeight();
  if(e.position.y<=getTitleWidth() && (e.mods.isPopupMenu() ||
     (e.position.x>=(end+getRowHeight())/2 && e.position.x<end))) {
    using namespace vita_mod;
    auto* gui=findParentComponentOfClass<SynthGuiInterface>();
    if(!gui) return;
    auto* synth=gui->getSynth();
    auto revision=synth->modularGraphRevision();
    GraphState state;
    synth->getModularAudioGraph(state);
    auto routes=allRoutes(state,synth->getModulationBank(),vital::kMaxModulationConnections);
    PopupItems menu;
    menu.explicit_actions=true;
    for(int i=0;i<int(routes.size());++i) {
      const auto& r=routes[i];
      PopupItems actions(r.label());
      int base=64*(i+1);
      actions.addItem(-1,r.details());
      if(r.native_slot>=0) actions.addItem(base+16,"Edit native row");
      else {
        actions.addItem(base+10,"Depth -5%");
        actions.addItem(base+11,"Depth +5%");
        actions.addItem(base+12,"Invert "+std::to_string(int(std::round(r.cable.amount*100)))+"%");
        actions.addItem(base+1,"Constant depth",!r.cable.depth_source);
        for(int j=1;j<=8;++j)
          actions.addItem(base+1+j,"Depth x Macro "+std::to_string(j),j==r.cable.depth_source);
        actions.addItem(base+13,"Disconnect");
        for(int j=9;j<=kControlSources;++j)
            actions.addItem(base+20+j,std::string("Depth x ")+controlSourceSpec(j-1).name,j==r.cable.depth_source);
      }
      menu.addItem(actions);
    }
    if(routes.empty()) { PopupItems empty("No routes"); empty.addItem(1,"Add a cable or matrix row"); menu.addItem(empty); }
    showDualPopupSelector(this,e.getPosition(),getDualPopupWidth(),menu,[this,routes,revision](int id) {
      int index=id/64-1;
      if(index<0 || index>=int(routes.size())) return;
      auto* parent=findParentComponentOfClass<SynthGuiInterface>();
      if(!parent) return;
      auto* owner=parent->getSynth();
      const auto& route=routes[index];
      if(route.native_slot>=0) {
        auto* row=rows_[route.native_slot].get();
        if(!row->matchesSourceAndDestination(route.source,route.target)) return;
        viewport_.setViewPosition(Point<int>(0,row->getY()));
        rowSelected(row);
        return;
      }
      vita_mod::GraphState next;
      if(owner->modularGraphRevision()==revision && owner->getModularAudioGraph(next) &&
         vita_mod::editRoute(next,route.cable,id%64) && owner->setModularAudioGraph(next)) parent->notifyChange();
    });
    return;
  }''')
    p="src/interface/editor_sections/synthesis_interface.cpp"
    replace(p,'#include "synthesis_interface.h"','#include "synthesis_interface.h"\n#include "modulation_routes.h"')
    replace(p,'      options.addItem(int(20000+i),"Adjust depth: "+label);','''    {
      options.addItem(int(20000+i),"Adjust depth: "+label);
      options.addItem(int(40000+i),"Scale depth: "+label);
    }''')
    replace(p,'    if(selection>=20000 && size_t(selection-20000)<matches.size()) {','''    if(selection>=40000 && size_t(selection-40000)<matches.size()) {
      auto cable=matches[selection-40000];
      PopupItems options;
      options.addItem(1,"Constant depth",!cable.depth_source);
      for(int i=1;i<=8;++i) options.addItem(1+i,"Depth x Macro "+std::to_string(i),i==cable.depth_source);
      for(int i=9;i<=vita_mod::kControlSources;++i)
          options.addItem(20+i,std::string("Depth x ")+vita_mod::controlSourceSpec(i-1).name,i==cable.depth_source);
      showPopupSelector(this,point,options,[this,revision,cable](int action) {
        if(revision!=patch_revision_ || action<1 || (action>9 && action<29) || !rack_synth_ ||
           rack_synth_->modularGraphRevision()!=observed_graph_revision_) return;
        auto next=visible_patch_;
        if(vita_mod::editRoute(next,cable,action)) publishPatch(next);
      });
      return;
    }
    if(selection>=20000 && size_t(selection-20000)<matches.size()) {''')
    p="src/standalone/main.cpp"
    replace(p,'#include "modular_audio_plan_test.h"','#include "modular_audio_plan_test.h"\n#include "modulation_routes.h"')
    replace(p,'          float macro_closed=livePeak();','''          float macro_closed=livePeak();
          {
            auto scaled=unified.state();
            bool valid=editRoute(scaled,macro_cable,2) && graphRoutes(scaled).size()==3 &&
                synth.setModularAudioGraph(scaled) && synth.hasModularControlSource("macro_control_1");
            controls["macro_control_1"]->set(0.f);
            auto opened=livePeak();
            controls["macro_control_1"]->set(1.f);
            auto closed=livePeak();
            auto preset=synth.saveToJson();
            GraphState recalled;
            auto invalid=encodePatchGraph<json>(scaled);
            invalid["cables"][1]["depth_macro"]=9;
            PatchGraph reject;
            valid=valid && !decodePatchGraph(invalid,reject) && opened>.01f && closed>=0.f && closed<.001f &&
              synth.loadFromJson(preset) && synth.getModularAudioGraph(recalled) &&
              recalled.cables==scaled.cables && synth.removeModularControlSource("macro_control_1") &&
              synth.getModularAudioGraph(recalled) && recalled.cables==unified.state().cables;
            std::cout<<"Cable depth scaling and recall "<<opened<<", "<<closed<<", "<<valid<<newLine;
            auto voiced=unified.state();
            valid=valid && editRoute(voiced,macro_cable,48) && synth.setModularAudioGraph(voiced);
            controls["macro_control_8"]->set(1.f);
            controls["velocity_track"]->set(0.f);
            engine->allSoundsOff(); engine->noteOn(60,.25f,0,0);
            float quietKey=livePeak();
            engine->allSoundsOff(); engine->noteOn(60,1.f,0,0);
            float loudKey=livePeak();
            auto voicePreset=synth.saveToJson();
            auto bad=encodePatchGraph<json>(voiced);
            bad["cables"][1]["depth_source"]="missing";
            valid=valid && quietKey>.01f && loudKey>=0.f && loudKey<.001f &&
                !decodePatchGraph(bad,reject) && synth.loadFromJson(voicePreset) &&
                synth.getModularAudioGraph(recalled) && recalled.cables==voiced.cables &&
                synth.setModularAudioGraph(unified.state());
            std::cout<<"Velocity depth and recall "<<quietKey<<", "<<loudKey<<", "<<valid<<newLine;
            unified_ok=unified_ok && valid;
            engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          }''')
    # Selecting a group must never execute its previously highlighted command.
    # The native parameter picker still uses its existing preview behavior.
    p="src/interface/editor_sections/synth_section.h"
    replace(p,'struct PopupItems {','struct PopupItems {\n  bool explicit_actions=false;')
    p="src/interface/editor_sections/popup_browser.h"
    replace(p,'    std::unique_ptr<PopupList> left_list_;','    bool explicit_actions_=false;\n    std::unique_ptr<PopupList> left_list_;')
    replace(p,'      left_list_->setSelections(selections);','''      explicit_actions_=selections.explicit_actions;
      left_list_->setSelections(selections);
      if(explicit_actions_) {
        left_list_->resetScrollPosition();
        if(selections.size()) left_list_->select(0);
        return;
      }''')
    # A callback can open another menu on this same component.
    replace(p,'        callback_(id);\n        setVisible(false);','''        auto action=callback_;
        setVisible(false);
        action(id);''')
    replace(p,'      popup_list_->setSelections(selections);','      popup_list_->setSelections(selections);\n      popup_list_->resetScrollPosition();')
    p="src/interface/editor_sections/popup_browser.cpp"
    replace(p,'  int height = popup_list_->getBrowseHeight() + 2 * rounding;', '''  int height = std::min(bounds.getHeight(),std::min(popup_list_->getBrowseHeight(),
                        16*popup_list_->getRowHeight()) + 2 * rounding);''')
    replace(p,'  int height = left_list_->getBrowseHeight() + 2 * rounding;', '''  int rows=left_list_->getBrowseHeight();
  if(explicit_actions_) rows=std::max(rows,12*left_list_->getRowHeight());
  int height=std::min(bounds.getHeight(),std::min(rows,16*left_list_->getRowHeight())+2*rounding);''')
    replace(p,'    int right_selection = right_list_->getSelected();','''    if(explicit_actions_) {
      right_list_->setSelections(right_items);
      right_list_->resetScrollPosition();
      return;
    }
    int right_selection = right_list_->getSelected();''')
    replace(p,'  else\n    callback_(id);','''  else if(explicit_actions_) {
    auto action=callback_;
    setVisible(false);
    if(id>0) action(id);
  }
  else
    callback_(id);''')
    p="src/standalone/main.cpp"
    replace(p,'#include "modulation_routes.h"','#include "modulation_routes.h"\n#include "modulation_connection_processor.h"')
    replace(p,'          ok=ok&&unified_ok;', '''          ok=ok&&unified_ok;
          {
            // A synthetic graph-free native preset, independent of user assets.
            synth.loadInitPreset();
            controls["osc_1_random_phase"]->set(0.f);
            controls["osc_1_level"]->set(.7f);
            controls["macro_control_1"]->set(1.f);
            auto fixture=synth.saveToJson();
            auto& native=fixture["settings"];
            fixture["synth_version"]="1.0.6";
            while(native["wavetables"].size()>3) native["wavetables"].erase(native["wavetables"].size()-1);
            native["modulations"][0]["source"]="macro_control_1";
            native["modulations"][0]["destination"]="osc_1_level";
            native["modulation_1_amount"]=-.25f;
            auto renderNative=[&]() {
              synth.processModulationChanges();
              engine->allSoundsOff();
              engine->noteOn(60,.7f,0,0);
              float peak=livePeak();
              engine->allSoundsOff();
              return peak;
            };
            auto singleRoute=[&]() {
              GraphState graph;
              synth.getModularAudioGraph(graph);
              auto list=allRoutes(graph,synth.getModulationBank(),vital::kMaxModulationConnections);
              return list.size()==1 && list[0].native_slot==0 && list[0].source=="macro_control_1" &&
                     list[0].target=="osc_1_level" && synth.getNumModulations("osc_1_level")==1;
            };
            float dry=renderNative();
            bool once=synth.loadFromJson(fixture);
            float before=renderNative();
            once=once && singleRoute() && singleRoute();
            float viewed=renderNative();
            auto recalled=synth.saveToJson();
            once=once && synth.loadFromJson(recalled);
            float after=renderNative();
            once=once && singleRoute() && before>.001f && dry>before*1.05f &&
                 std::abs(before-viewed)<before*.02f && std::abs(before-after)<before*.02f;
            std::cout<<"Native row dry, loaded, viewed, recalled "<<dry<<", "<<before<<", "<<viewed<<", "<<after<<", "<<once<<newLine;
            ok=ok&&once;
          }''')

    # Preserve the scalar depth for feedback scheduling and conservative
    # wavetable bounds. Apply the voice multiplier only to the delayed term.
    p="src/synthesis/producers/synth_oscillator.h"
    replace(p,'      void clearSelfFeedback() { self_phase_history_=0.f; }','''      struct FeedbackGain {
        const poly_float* buffer=nullptr;
        bool held=false;
        poly_float apply(poly_float value,int sample) const;
      };
      struct FeedbackGains { FeedbackGain phase,pitch,level,wave,spectral; };
      void setFeedbackGains(const FeedbackGains& gains) { feedback_gains_=gains; }
      void clearSelfFeedback() { self_phase_history_=0.f; }''')
    replace(p,'      poly_float self_phase_history_=0.f;', '      FeedbackGains feedback_gains_{};\n      poly_float self_phase_history_=0.f;')
    p="src/synthesis/modules/dynamic_oscillator_processor.h"
    replace(p,'      void clearSelfFeedback() { if(core()) core()->clearSelfFeedback(); }','''      void setFeedbackGains(const SynthOscillator::FeedbackGains& gains) {
        if(core()) core()->setFeedbackGains(gains);
      }
      void clearSelfFeedback() { if(core()) core()->clearSelfFeedback(); }''')
    p="src/synthesis/producers/synth_oscillator.cpp"
    anchor='  void SynthOscillator::setDistortionValues(DistortionType distortion_type,int patch_sample) {'
    replace(p,anchor,'''  poly_float SynthOscillator::FeedbackGain::apply(poly_float value,int sample) const {
    if(!buffer) return value;
    return value*utils::clamp(buffer[held?0:sample],-1.f,1.f);
  }

'''+anchor)
    for name,term,index in [
        ("phase","self_phase_history_*self_phase_cycles_","n"),
        ("pitch","self_phase_history_*self_pitch_semitones_","n"),
        ("level","self_phase_history_*self_level_depth_","n"),
        ("wave","self_phase_history_*self_wave_depth_","patch_sample"),
        ("spectral","previous*self_spectral_depth_","0")]:
        replace(p,term,f"feedback_gains_.{name}.apply({term},{index})")
    p="src/standalone/main.cpp"
    replace(p,'          double pitch_positive=motion();','''          double pitch_positive=motion();
          {
            auto voiced=feedback_graph.state();
            auto pitched=fp;
            pitched.amount=.85f;
            bool valid=editRoute(voiced,pitched,48) && synth.setModularAudioGraph(voiced);
            double measured=motion();
            auto preset=synth.saveToJson();
            GraphState recalled;
            valid=valid && synth.loadFromJson(preset) && synth.getModularAudioGraph(recalled) &&
                  recalled.cables==voiced.cables;
            double reopened=motion();
            PatchGraph reference;
            valid=valid && reference.load(feedback_graph.state()) &&
                reference.setDepth(fp.from,fp.to,.85f*.7f) && synth.setModularAudioGraph(reference.state());
            double expected=motion();
            valid=valid && expected>0 && std::abs(measured-expected)<expected*.03 &&
                  std::abs(reopened-expected)<expected*.03 &&
                  std::abs(measured-pitch_positive)>expected*.01;
            std::cout<<"Velocity feedback full, scaled, recalled, reference "<<pitch_positive<<", "<<measured<<", "<<reopened<<", "<<expected<<", "<<valid<<newLine;
            more_feedback=more_feedback&&valid;
          }''')
    replace(p,'          auto more_state=synth.saveToJson();','''          {
            auto poly=feedback_graph.state();
            for(auto& c:poly.cables) if(c.from.module==c.to.module)
              c.depth_source=c.to.port=="pitch"?28:(c.to.port=="phase"?15:9);
            more_feedback=more_feedback && synth.setModularAudioGraph(poly);
            vital::poly_float gain[2]={vital::poly_float(.25f),vital::poly_float(-.5f)};
            gain[1].set(1,2.f);
            gain[1].set(2,-2.f);
            vital::SynthOscillator::FeedbackGain probe{gain,false};
            auto sample=probe.apply(vital::poly_float(.5f),1);
            probe.held=true;
            auto held=probe.apply(vital::poly_float(.5f),1);
            more_feedback=more_feedback && sample[0]==-.25f && sample[1]==.5f && sample[2]==-.5f && held[2]==.125f;
          }
          auto more_state=synth.saveToJson();''')
    # Direct writes bypass the host callback. Apply the same oversampling
    # setting before measuring as LoadSave applies during preset recall.
    replace(p,'          PatchGraph feedback_graph;', '''          synth.checkOversampling();
          PatchGraph feedback_graph;''')
    replace(p,'          controls["oversampling"]->set(1.f);\n          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);\n          float combined_peak=livePeak();','''          controls["oversampling"]->set(1.f);
          synth.checkOversampling();
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);
          float combined_peak=livePeak();''')
