// VitaMod contributors. GPL-3.0-or-later.
// Exercise the same host controls, DSP and serializer as the instrument.
{
  using Plan=vita_mod::AudioPlan;
  synth.loadInitPreset();
  auto old=synth.saveToJson();
  old["synth_version"]="1.19.0";
  old["vitamod_voice_order"]="9A1B2C3D45678";
  auto& values=old["settings"];
  while(values["wavetables"].size()>8) values["wavetables"].erase(values["wavetables"].size()-1);
  int private_players=0;
  bool appended=false,stable=true;
  for(int i=0;i<vital::Parameters::getNumParameters();++i) {
    const auto& detail=*vital::Parameters::getDetails(i);
    if(detail.name=="smp1_present") { stable=stable && patchOnlyParameter(detail.name); values.erase(detail.name); continue; }
    if(detail.name.compare(0,5,"smp2_")==0) {
      ++private_players;
      stable=stable && patchOnlyParameter(detail.name) && detail.version_added==0x011e00;
      values.erase(detail.name);
      continue;
    }
    if(detail.version_added==0x011400) {
      appended=true;
      values.erase(detail.name);
    } else if(appended) stable=false;
  }
  controls["osc_9_rack_present"]->set(1.f);
  controls["filter_5_rack_present"]->set(1.f);
  bool migrated=private_players==11 && appended && stable && synth.loadFromJson(old) &&
    controls["osc_9_rack_present"]->value()==0.f && controls["filter_5_rack_present"]->value()==0.f;
  auto order=decodeVoiceRack(synth.getVoiceRackOrder().toStdString(),"","",Plan::kGenerators,Plan::kFilters);
  migrated=migrated && order.size()==Plan::kSources && order[0]==Plan::kOscillators && order[1]==Plan::kGenerators;
  std::cout<<"Legacy sampler, filter order and appended host parameters "<<migrated<<newLine;
  synth.loadInitPreset();
  controls["sample_on"]->set(0.f);
  for(int i=1;i<=16;++i) {
    std::string prefix="osc_"+std::to_string(i);
    controls[prefix+"_rack_present"]->set(1.f);
    controls[prefix+"_on"]->set(i==9||i==12?1.f:0.f);
    controls[prefix+"_level"]->set(.7f);
    controls[prefix+"_random_phase"]->set(0.f);
  }
  controls["osc_12_transpose"]->set(24.f);
  for(int i=1;i<=8;++i) {
    std::string prefix="filter_"+std::to_string(i);
    controls[prefix+"_rack_present"]->set(1.f);
    controls[prefix+"_on"]->set(0.f);
    controls[prefix+"_model"]->set(vital::constants::kDigital);
    controls[prefix+"_mix"]->set(1.f);
    controls[prefix+"_cutoff"]->set(8.f);
  }
  PatchGraph pool;
  std::array<ModuleId,Plan::kOscillators> oscs{};
  std::array<ModuleId,Plan::kFilters> processors{};
  for(int i=0;i<16;++i) oscs[i]=pool.add(audioModule(Kind::Oscillator,i));
  for(int i=0;i<8;++i) processors[i]=pool.add(audioModule(Kind::Filter,i));
  auto master_id=pool.add(audioModule(Kind::Master));
  auto publish_pool=[&](){return synth.setModularAudioGraph(pool.state());};
  bool linked=audioConnect(pool,oscs[8],processors[4])&&audioConnect(pool,processors[4],processors[5])&&
              audioConnect(pool,processors[5],master_id)&&publish_pool();
  float dry=rawNotePeak();
  controls["filter_5_on"]->set(1.f);
  float low=rawNotePeak();
  controls["filter_5_on"]->set(0.f);
  controls["filter_6_on"]->set(1.f);
  float last=rawNotePeak();
  controls["filter_6_on"]->set(0.f);
  double normal=motion();
  Cable mod{{oscs[11],"out"},{oscs[8],"phase"},.85f};
  linked=linked&&pool.connect(mod)&&publish_pool();
  double altered=motion();
  bool audio_ok=linked&&dry>.001f&&low>=0&&last>=0&&low<dry*.7f&&last<dry*.7f&&
      normal>0&&altered>0&&std::abs(normal-altered)>.03*normal;
  std::cout<<"OSC9 via FILTER5/6 dry, filtered, filtered, OSC12 phase before/after "
           <<dry<<", "<<low<<", "<<last<<", "<<normal<<", "<<altered<<newLine;
  bool reordered=pool.reorder(oscs[8],0,ReorderPolicy::PreserveWiring)==EditResult::Changed &&
      pool.reorder(processors[4],0,ReorderPolicy::PreserveWiring)==EditResult::Changed && publish_pool();
  insertVoiceRackAfter(order,8,Plan::kOscillators);
  insertVoiceRackAfter(order,Plan::kGenerators+4,8);
  auto typed=encodeVoiceRack(order,Plan::kGenerators);
  synth.setVoiceRackOrder(String(typed));
  auto snapshot=synth.saveToJson();
  synth.loadInitPreset();
  GraphState restored_pool;
  Plan compiled_pool;
  bool recalled=reordered&&synth.loadFromJson(snapshot)&&synth.getModularAudioGraph(restored_pool)&&
    encodePatchGraph<json>(restored_pool)==snapshot["vitamod_audio_graph"]&&
    decodeVoiceRack(synth.getVoiceRackOrder().toStdString(),"","",Plan::kGenerators,Plan::kFilters)==order&&
    compileAudioPlan(restored_pool,compiled_pool)&&compiled_pool.instances[8]==oscs[8]&&
    compiled_pool.instances[Plan::kGenerators+4]==processors[4]&&
    controls["osc_12_transpose"]->value()==24.f&&controls["filter_5_cutoff"]->value()==8.f;
  unsigned before_recall=engine->instanceBuilds();
  bool fresh_recall=synth.loadFromJson(snapshot)&&
      engine->instanceBuilds()==before_recall+24;
  std::cout<<"Fresh DSP on identical preset recall "<<fresh_recall<<newLine;
  recalled=recalled&&fresh_recall;
  engine->allSoundsOff();
  for(int note=60;note<68;++note) engine->noteOn(note,.55f,0,0);
  bool clean=livePeak()>.001f;
  const unsigned before_edits=engine->instanceBuilds();
  for(int edit=0;edit<48;++edit) {
    clean=pool.setDepth(mod.from,mod.to,edit%2?.5f:-.5f)&&publish_pool()&&clean;
    engine->process(64);
    for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
      clean=std::isfinite(engine->output(0)->buffer[n][lane])&&clean;
  }
  bool reused=before_edits==engine->instanceBuilds();
  // Remove and recreate on the same bindings without a render between edits.
  bool removed=pool.erase(oscs[8])==EditResult::Changed &&
               pool.erase(processors[4])==EditResult::Changed && publish_pool();
  auto replacement=pool.add(audioModule(Kind::Oscillator,8));
  auto new_filter=pool.add(audioModule(Kind::Filter,4));
  bool replaced=removed && replacement!=oscs[8] && new_filter!=processors[4] &&
    audioConnect(pool,replacement,new_filter) && audioConnect(pool,new_filter,master_id) &&
    publish_pool() && engine->instanceBuilds()==before_edits+2;
  controls["filter_5_on"]->set(1.f);
  controls["filter_5_cutoff"]->set(110.f);
  for(int model=0;model<vital::constants::kNumFilterModels;++model) {
    controls["filter_5_model"]->set(float(model));
    engine->process(64);
    for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
      clean=clean&&std::isfinite(engine->output(0)->buffer[n][lane]);
  }
  synth.collectPatchInstances();
  controls["filter_5_on"]->set(0.f);
  replaced=replaced && livePeak()>.001f;
  engine->allSoundsOff();
  std::cout<<"DSP reuse, delete and recreate "<<reused<<", "<<replaced<<newLine;
  ok=ok&&reused&&replaced;
  std::cout<<"Pool reorder, recall, live edits, plan bytes "<<reordered<<", "<<recalled<<", "<<clean<<", "<<sizeof(Plan)<<newLine;
  ok=ok&&migrated&&audio_ok&&recalled&&clean;
}
// Public automation ends at 12/6. Exercise all graph-only voices and the
// high destination bits through the normal save, load and render path.
{
  using Plan=vita_mod::AudioPlan;
  bool private_ok=!patchOnlyParameter("osc_12_level") && !patchOnlyParameter("filter_6_cutoff") &&
      patchOnlyParameter("osc_13_level") && patchOnlyParameter("filter_8_cutoff") &&
      !patchOnlyParameter("filter_fx_cutoff");
  synth.loadInitPreset();
  controls["sample_on"]->set(0.f);
  PatchGraph extra;
  auto out_id=extra.add(audioModule(Kind::Master));
  auto first=extra.add(audioModule(Kind::Filter,6));
  auto second=extra.add(audioModule(Kind::Filter,7));
  private_ok=private_ok&&audioConnect(extra,first,second)&&audioConnect(extra,second,out_id);
  for(int i=7;i<=8;++i) {
    std::string p="filter_"+std::to_string(i);
    controls[p+"_rack_present"]->set(1.f);
    controls[p+"_on"]->set(0.f);
    controls[p+"_model"]->set(vital::constants::kDigital);
    controls[p+"_mix"]->set(1.f);
    controls[p+"_cutoff"]->set(8.f);
  }
  std::array<ModuleId,4> ids{};
  for(int i=13;i<=16;++i) {
    auto p="osc_"+std::to_string(i);
    controls[p+"_rack_present"]->set(1.f);
    controls[p+"_on"]->set(0.f);
    controls[p+"_level"]->set(.7f);
    controls[p+"_random_phase"]->set(0.f);
    ids[i-13]=extra.add(audioModule(Kind::Oscillator,i-1));
    private_ok=private_ok&&audioConnect(extra,ids[i-13],first);
  }
  private_ok=private_ok&&synth.setModularAudioGraph(extra.state());
  float dry=0;
  for(int i=13;i<=16;++i) {
    auto p="osc_"+std::to_string(i)+"_on";
    controls[p]->set(1.f);
    dry=rawNotePeak();
    private_ok=private_ok&&dry>.001f;
    controls[p]->set(0.f);
  }
  controls["osc_16_on"]->set(1.f);
  for(int i=7;i<=8;++i) {
    auto p="filter_"+std::to_string(i)+"_on";
    controls[p]->set(1.f);
    auto peak=rawNotePeak();
    private_ok=private_ok&&peak>=0.f&&peak<dry*.7f;
    controls[p]->set(0.f);
  }
  controls["filter_8_model"]->set(vital::constants::kComb);
  controls["filter_8_cutoff"]->set(72.f);
  controls["filter_8_resonance"]->set(.6f);
  controls["filter_8_on"]->set(1.f);
  float comb_peak=rawNotePeak();
  controls["filter_8_on"]->set(0.f);
  controls["filter_8_cutoff"]->set(8.f);
  private_ok=private_ok&&comb_peak>.001f&&std::isfinite(comb_peak);
  std::cout<<"Dynamic comb filter 8 peak "<<comb_peak<<newLine;
  double before=motion();
  controls["osc_13_on"]->set(1.f);
  controls["osc_13_transpose"]->set(24.f);
  private_ok=private_ok&&extra.disconnect(edge(ids[0],first))&&
    extra.connect(Cable{{ids[0],"out"},{ids[3],"phase"},.85f})&&synth.setModularAudioGraph(extra.state());
  auto saved=synth.saveToJson();
  synth.loadInitPreset();
  private_ok=private_ok&&synth.loadFromJson(saved)&&controls["osc_13_transpose"]->value()==24.f&&
    controls["filter_8_cutoff"]->value()==8.f;
  double after=motion();
  private_ok=private_ok&&before>0&&after>0&&std::abs(after-before)>.03*before;
  std::cout<<"Patch-only oscillators 13-16 and filters 7-8, recall, phase "<<private_ok<<", "<<dry<<", "<<before<<", "<<after<<newLine;
  ok=ok&&private_ok;
}
// Exercise the final binding of each type and a dependency above bit 31.
{
  synth.loadInitPreset();
  PatchGraph sparse;
  auto source=sparse.add(audioModule(Kind::Oscillator,kVoiceBudget-1));
  auto high=sparse.add(audioModule(Kind::Filter,kVoiceBudget-1));
  auto low=sparse.add(audioModule(Kind::Filter,0));
  auto sink=sparse.add(audioModule(Kind::Master));
  for(int i=1;i<=kVoiceBudget;++i) {
    auto osc="osc_"+std::to_string(i);
    auto filter="filter_"+std::to_string(i);
    controls[osc+"_rack_present"]->set(i==kVoiceBudget?1.f:0.f);
    controls[filter+"_rack_present"]->set(i==kVoiceBudget||i==1?1.f:0.f);
    controls[filter+"_on"]->set(0.f);
  }
  controls["sample_on"]->set(0.f);
  controls["osc_24_on"]->set(1.f);
  controls["osc_24_level"]->set(.7f);
  controls["filter_24_model"]->set(vital::constants::kDigital);
  controls["filter_24_cutoff"]->set(8.f);
  controls["filter_24_mix"]->set(1.f);
  bool wide=audioConnect(sparse,source,high)&&audioConnect(sparse,high,low)&&
      audioConnect(sparse,low,sink)&&synth.setModularAudioGraph(sparse.state());
  float dry=rawNotePeak();
  controls["filter_24_on"]->set(1.f);
  auto snapshot=synth.saveToJson();
  synth.loadInitPreset();
  wide=wide&&synth.loadFromJson(snapshot);
  float wet=rawNotePeak();
  wide=wide&&dry>.001f&&wet>=0&&wet<dry*.7f;
  std::cout<<"Shared budget, OSC24 to filter 24 to filter 1, recall "<<wide<<", "<<dry<<", "<<wet<<newLine;
  ok=ok&&wide;
}
{
  struct RackWindowTest final : Component, SynthGuiInterface {
    explicit RackWindowTest(SynthBase* base) : SynthGuiInterface(base) {
      setLookAndFeel(DefaultLookAndFeel::instance());
      addAndMakeVisible(getGui());
      getGui()->setSize(1100,720);
    }
    ~RackWindowTest() override { gui_.reset(); setLookAndFeel(nullptr); }
  };
  auto high_patch=synth.saveToJson();
  synth.loadInitPreset();
  auto component=std::make_unique<RackWindowTest>(&synth);
  auto* ui=component->getGui();
  auto initial=ui->getAllSliders();
  bool lazy=initial.count("sample_level") && initial.count("smp2_level") &&
            initial.at("sample_level")!=initial.at("smp2_level") && initial.count("osc_1_level") && !initial.count("osc_24_level") &&
            !initial.count("filter_24_cutoff");
  auto* sampleCard=initial.at("sample_level")->findParentComponentOfClass<SampleSection>();
  RackGrabHandle* title=nullptr;
  if(sampleCard) for(int i=0;i<sampleCard->getNumChildComponents();++i) {
    auto* handle=dynamic_cast<RackGrabHandle*>(sampleCard->getChildComponent(i));
    if(handle && handle!=sampleCard->grabHandle()) title=handle;
  }
  bool quick=title && title->onContext && title->onMiddle && sampleCard->grabHandle()->onMiddle;
  if(quick) {
    auto time=Time::getCurrentTime();
    MouseEvent click(Desktop::getInstance().getMainMouseSource(),Point<float>(1,1),
        ModifierKeys(ModifierKeys::middleButtonModifier),0,0,0,0,0,title,title,time,Point<float>(1,1),time,1,false);
    title->mouseDown(click);
    title->mouseUp(click);
    auto removed=synth.saveToJson();
    quick=!removed.count("vitamod_audio_graph") && controls.at("smp1_present")->value()==0.f;
    synth.loadInitPreset();
    quick=quick && controls.at("smp1_present")->value()==1.f && synth.loadFromJson(removed) &&
        controls.at("smp1_present")->value()==0.f;
  }
  std::cout<<"Sampler title middle click and native recall "<<quick<<newLine;
  ok=ok&&quick;
  bool loaded=synth.loadFromJson(high_patch);
  component->updateFullGui();
  auto expanded=ui->getAllSliders();
  bool registered=expanded.count("osc_24_level") && expanded.count("filter_24_cutoff");
  if(registered) {
    ui->showWavetableEditSection(23);
    ui->showWavetableEditSection(-1);
  }
  synth.loadInitPreset();
  component->updateFullGui();
  bool again=synth.loadFromJson(high_patch);
  component->updateFullGui();
  bool stable=registered && ui->getAllSliders().at("osc_24_level")==expanded.at("osc_24_level");
  std::cout<<"Lazy rack panels, registration and reuse "<<lazy<<", "<<registered<<", "<<stable<<newLine;
  ok=ok&&lazy&&loaded&&again&&stable;
}
{
  AudioPatchOverlay overlay;
  Rectangle<int> clip(0,0,64,32);
  bool clipped=true;
  for(int facing:{1,2}) for(int y:{28,32,36,45}) {
    AudioPatchOverlay::Jack jack;
    jack.endpoint={1,"out"};
    jack.facing=facing;
    jack.owner={12,y-20,24,40};
    jack.clip=clip;
    jack.visible=AudioPatchOverlay::placeJack({24,y},clip,{13,y-11,22,22},jack.position);
    overlay.update({}, {jack}, {});
    Image image(Image::ARGB,64,64,true);
    { Graphics g(image); overlay.paintToImage(g); }
    clipped=clipped && (jack.visible==(y<43)) && (!jack.visible || jack.position.y==float(y))
        && (image.getPixelAt(24,30).getAlpha()!=0)==(y<43)
        && !overlay.hitTest(24,33) && (overlay.hitTest(24,30)==(y<43));
    for(int row=32;row<64;++row) for(int x=0;x<64;++x)
      clipped=clipped && !image.getPixelAt(x,row).getAlpha();
  }
  std::cout<<"Shelf socket clipping and hit test "<<clipped<<newLine;
  ok=ok&&clipped;
}
{
  using namespace vita_mod;
  AudioPatchOverlay overlay;
  overlay.setBounds(0,0,640,540);
  AudioPatchOverlay::Jack target;
  target.endpoint={1,"pitch"};
  target.visible=true;
  target.input=true;
  target.parameter_radius=18.f;
  target.clip={0,0,320,180};
  bool good=true;
  GraphState state;
  AudioPatchOverlay::DepthRing ring{};
  for(int count=1;count<=AudioPlan::kModInputs;++count) {
    state.cables.push_back({{ModuleId(count+1),"out"},target.endpoint,count*.2f});
    for(auto corner:{Point<float>(160,90),Point<float>(10,10),Point<float>(310,170),Point<float>(160,175)}) {
      target.position=corner;
      overlay.update(state,{target},{});
      good=good && overlay.depthRing(target.endpoint,ring)==count;
      for(int i=0;i<count;++i) {
        good=good && ring[i].cable==state.cables[i] && target.clip.contains(ring[i].bounds) &&
             !ring[i].bounds.contains(corner.roundToInt());
        for(int j=0;j<i;++j) good=good && !ring[i].bounds.intersects(ring[j].bounds);
      }
    }
  }
  target.occluded=true;
  overlay.update(state,{target},{});
  good=good && overlay.depthRing(target.endpoint,ring)==0;
  std::cout<<"Depth ring clip, identity and separation "<<good<<newLine;
  ok=ok&&good;
}
{
  synth.loadInitPreset();
  auto& params=synth.getControls();
  float level=params.at("osc_1_level")->value();
  float cutoff=params.at("filter_1_cutoff")->value();
  params.at("osc_1_level")->set(.123f);
  params.at("filter_1_cutoff")->set(84.f);
  params.at("osc_10_level")->set(.321f);
  params.at("osc_1_rack_present")->set(0.f);
  synth.resetRemovedModule(false,0);
  bool reset=params.at("osc_1_level")->value()==level && params.at("osc_10_level")->value()==.321f &&
      params.at("filter_1_cutoff")->value()==84.f && params.at("osc_1_on")->value()==0.f &&
      params.at("osc_1_rack_present")->value()==0.f;
  synth.resetRemovedModule(true,0);
  reset=reset && params.at("filter_1_cutoff")->value()==cutoff && params.at("filter_1_on")->value()==0.f;
  std::cout<<"Module reset "<<reset<<newLine;
  ok=ok&&reset;
  synth.loadInitPreset();
}
{
  AudioPatchOverlay overlay;
  AudioPatchOverlay::Jack a,b,c;
  a.endpoint={1,"out"}; a.position={20,20}; a.visible=true; a.clip={0,0,240,240};
  b=a; b.input=true; b.endpoint={2,"in"}; b.position={200,20};
  c=b; c.endpoint={3,"in"};
  vita_mod::GraphState state;
  state.cables={{a.endpoint,b.endpoint},{a.endpoint,c.endpoint}};
  overlay.update(state,{a,b,c},{});
  vita_mod::Cable hit;
  bool found=false;
  for(int y=0;y<240 && !found;++y) found=overlay.nearestCable({110,float(y)},hit);
  bool picked=found && hit==state.cables.back() && !overlay.nearestCable(a.position,hit) &&
      !overlay.nearestCable({230,230},hit);
  int disconnected=0;
  overlay.onDisconnect=[&](vita_mod::Cable cable){ if(cable==state.cables.back()) ++disconnected; };
  picked=picked && overlay.consumeCableClick(a.position) && disconnected==1 &&
      !overlay.consumeCableClick({230,230}) && disconnected==1;
  std::cout<<"Cable hit and removal priority "<<picked<<newLine;
  ok=ok&&picked;
}
{
  using namespace vita_mod;
  synth.loadInitPreset();
  PatchGraph rack;
  auto out=rack.add(audioModule(Kind::Master));
  auto player=rack.add(audioModule(Kind::Sampler));
  bool changed=false;
  bool good=out && player && audioConnect(rack,player,out) && synth.setModularAudioGraph(rack.state());
  controls.at("sample_on")->set(1.f);
  controls.at("sample_transpose")->set(17.f);
  controls.at("osc_1_distortion_type")->set(float(vital::SynthOscillator::kFmSample));
  controls.at("osc_2_distortion_type")->set(float(vital::SynthOscillator::kRmSample));
  controls.at("osc_3_distortion_type")->set(float(vital::SynthOscillator::kBend));
  auto before=synth.saveToJson();
  good=good && editAudioSlot(rack,audioModule(Kind::Sampler),false,changed) && changed &&
       rack.state().cables.empty() && synth.setModularAudioGraph(rack.state());
  synth.resetRemovedSampler();
  good=good && controls.at("sample_on")->value()==0.f && controls.at("sample_transpose")->value()==0.f &&
       controls.at("osc_1_distortion_type")->value()==0.f && controls.at("osc_2_distortion_type")->value()==0.f &&
       controls.at("osc_3_distortion_type")->value()==float(vital::SynthOscillator::kBend);
  GraphState state;
  AudioPlan plan;
  auto empty=synth.saveToJson();
  good=good && synth.loadFromJson(before) && controls.at("sample_transpose")->value()==17.f &&
       synth.getModularAudioGraph(state) && boundModule(state,audioModule(Kind::Sampler))==player &&
       synth.loadFromJson(empty) && synth.getModularAudioGraph(state) && compileAudioPlan(state,plan) &&
       !plan.instances[AudioPlan::kOscillators] && state.cables.empty();
  good=good && editAudioSlot(rack,audioModule(Kind::Sampler),true,changed) && changed &&
       boundModule(rack.state(),audioModule(Kind::Sampler))!=player && rack.state().cables.empty();
  empty["synth_version"]="1.28.0";
  good=good && synth.loadFromJson(empty) && synth.getModularAudioGraph(state) &&
       boundModule(state,audioModule(Kind::Sampler)) && state.cables.empty();
  std::cout<<"Sampler removal, reset, recall and legacy migration "<<good<<newLine;
  ok=ok&&good;
  synth.loadInitPreset();
}
{
  using namespace vita_mod;
  synth.loadInitPreset();
  auto rackOrder=decodeVoiceRack("v2:s2,f1,s,o1,","","",AudioPlan::kGenerators,AudioPlan::kFilters);
  bool rackOk=rackOrder.size()==AudioPlan::kSources && rackOrder[0]==AudioPlan::kOscillators+1 &&
      rackOrder[1]==AudioPlan::kGenerators && rackOrder[2]==AudioPlan::kOscillators &&
      decodeVoiceRack(encodeVoiceRack(rackOrder,AudioPlan::kGenerators),"","",AudioPlan::kGenerators,AudioPlan::kFilters)==rackOrder;
  PatchGraph fullRack;
  fullRack.add(audioModule(Kind::Master));
  fullRack.add(audioModule(Kind::Sampler));
  fullRack.add(audioModule(Kind::Sampler,1));
  for(int i=0;i<kVoiceBudget;++i) fullRack.add(audioModule(Kind::Oscillator,i));
  AudioPlan fullPlan;
  rackOk=rackOk && compileAudioPlan(fullRack.state(),fullPlan);
  std::cout<<"Dual sampler rack order and voice capacity "<<rackOk<<newLine;
  ok=ok&&rackOk;
  auto* a=synth.getSample();
  auto* b=synth.getSecondSample();
  std::vector<float> tone(4096);
  for(int i=0;i<4096;++i) tone[i]=.65f*std::sin(.06f*i);
  a->loadSample(tone.data(),4096,44100);
  a->setName("Primary");
  for(int i=0;i<4096;++i) tone[i]=.45f*std::sin(.14f*i);
  b->loadSample(tone.data(),4096,44100);
  b->setName("Independent");
  PatchGraph players;
  auto first=players.add(audioModule(Kind::Sampler));
  auto second=players.add(audioModule(Kind::Sampler,1));
  auto left=players.add(audioModule(Kind::Filter,0));
  auto right=players.add(audioModule(Kind::Filter,1));
  auto out=players.add(audioModule(Kind::Master));
  bool paired=a!=b && patchOnlyParameter("smp2_level") && audioConnect(players,first,left) &&
      audioConnect(players,second,right) && audioConnect(players,left,out) && audioConnect(players,right,out) &&
      synth.setModularAudioGraph(players.state());
  controls.at("filter_1_on")->set(0.f);
  controls.at("filter_2_on")->set(0.f);
  controls.at("sample_on")->set(1.f);
  controls.at("smp2_on")->set(0.f);
  float one=rawNotePeak();
  controls.at("sample_on")->set(0.f);
  controls.at("smp2_on")->set(1.f);
  controls.at("smp2_transpose")->set(7.f);
  float two=rawNotePeak();
  controls.at("sample_on")->set(1.f);
  paired=paired && players.reorder(second,0,ReorderPolicy::PreserveWiring)==EditResult::Changed &&
         synth.setModularAudioGraph(players.state());
  auto saved=synth.saveToJson();
  synth.loadInitPreset();
  GraphState loaded;
  auto broken=saved; broken["settings"]["smp2_asset"]["samples"]="";
  bool recall=!synth.loadFromJson(broken) && synth.loadFromJson(saved) && synth.getModularAudioGraph(loaded) &&
      loaded.cables==players.state().cables && a->getName()=="Primary" && b->getName()=="Independent" &&
      controls.at("smp2_transpose")->value()==7.f && controls.at("sample_transpose")->value()==0.f;
  engine->noteOn(60,.7f,0,0);
  float together=livePeak();
  bool survived=players.erase(first)==EditResult::Changed && synth.setModularAudioGraph(players.state());
  synth.resetRemovedSampler();
  float alone=livePeak();
  engine->allSoundsOff();
  survived=survived && b->getName()=="Independent" && controls.at("smp2_on")->value()==1.f &&
      players.erase(second)==EditResult::Changed && synth.setModularAudioGraph(players.state());
  synth.resetRemovedSampler(true);
  survived=survived && !synth.saveToJson()["settings"].count("smp2_asset");
  std::cout<<"Dual sampler routing, recall, deletion "<<paired<<" "<<recall<<" "<<survived
           <<" peaks "<<one<<" "<<two<<" "<<together<<" "<<alone<<newLine;
  ok=ok && paired && recall && survived && one>.001f && two>.001f && together>.001f && alone>.001f;
  synth.loadInitPreset();
}
{
  using namespace vita_mod;
  using Osc=vital::SynthOscillator;
  synth.loadInitPreset();
  PatchGraph rack;
  auto a=rack.add(audioModule(Kind::Sampler));
  auto b=rack.add(audioModule(Kind::Sampler,1));
  auto osc=rack.add(audioModule(Kind::Oscillator));
  auto other=rack.add(audioModule(Kind::Oscillator,1));
  auto master=rack.add(audioModule(Kind::Master));
  bool valid=audioConnect(rack,osc,master);
  std::vector<float> tone(4096);
  for(int i=0;i<4096;++i) tone[i]=.65f*std::sin(.015f*i);
  synth.getSample()->loadSample(tone.data(),4096,44100);
  for(int i=0;i<4096;++i) tone[i]=.65f*std::sin(.48f*i);
  synth.getSecondSample()->loadSample(tone.data(),4096,44100);
  controls.at("sample_on")->set(1.f);
  controls.at("smp2_on")->set(1.f);
  controls.at("osc_1_random_phase")->set(0.f);
  controls.at("osc_1_distortion_amount")->set(.8f);
  controls.at("osc_2_distortion_type")->set(float(Osc::kRmSample));
  auto select=[&](ModuleId id) {
    auto next=rack.state();
    for(auto& m:next.modules) {
      if(m.id==osc) m.sample_source=id;
      if(m.id==other) m.sample_source=a;
    }
    return rack.load(next) && synth.setModularAudioGraph(next);
  };
  for(auto mode:{Osc::kFmSample,Osc::kRmSample}) {
    controls.at("osc_1_distortion_type")->set(float(mode));
    valid=select(a)&&valid;
    double first=motion();
    valid=select(b)&&valid;
    double second=motion();
    std::cout<<"Sampler warp motion "<<int(mode)<<" "<<first<<" "<<second<<newLine;
    valid=valid && first>0 && second>0 && std::abs(first-second)>.01*first;
  }
  auto saved=synth.saveToJson();
  synth.loadInitPreset();
  GraphState loaded;
  AudioPlan plan;
  bool recall=synth.loadFromJson(saved) && synth.getModularAudioGraph(loaded) &&
      rack.load(loaded) && rack.reorder(b,0,ReorderPolicy::PreserveWiring)==EditResult::Changed &&
      compileAudioPlan(rack.state(),plan) && plan.second_sampler_mask==1;
  auto bad=rack.state();
  for(auto& m:bad.modules) if(m.id==osc) m.sample_source=master;
  AudioPlan rejected;
  bool erased=!compileAudioPlan(bad,rejected) && rack.erase(b)==EditResult::Changed && synth.setModularAudioGraph(rack.state());
  synth.resetRemovedSampler(true,plan.second_sampler_mask);
  auto replacement=rack.add(audioModule(Kind::Sampler,1));
  erased=erased && replacement && replacement!=b && compileAudioPlan(rack.state(),plan) &&
      !plan.second_sampler_mask && controls.at("osc_1_distortion_type")->value()==0.f &&
      controls.at("osc_2_distortion_type")->value()==float(Osc::kRmSample);
  std::cout<<"Sampler warp audio, recall and selective deletion "<<valid<<" "<<recall<<" "<<erased<<newLine;
  ok=ok&&valid&&recall&&erased;
  synth.loadInitPreset();
}
{
  using namespace vita_mod;
  synth.loadInitPreset();
  synth.setModulatorOrder("env_1,lfo_1,random_1,");
  auto original=synth.modulatorId("lfo_1");
  controls.at("env_1_attack")->set(.43f);
  controls.at("lfo_1_frequency")->set(3.f);
  controls.at("random_1_frequency")->set(2.f);
  synth.getLfoSource(0)->initSquare();
  auto square=synth.getLfoSource(0)->stateToJson();
  PatchGraph rack;
  auto carrier=rack.add(audioModule(Kind::Oscillator));
  auto mod=rack.add(controlSourceModule(controlSourceIndex("random_1")));
  auto out=rack.add(audioModule(Kind::Master));
  Cable scaled{{mod,"out"},{carrier,"pitch"},.5f,controlSourceIndex("lfo_1")+1};
  bool copied=original && audioConnect(rack,carrier,out) && rack.connect(scaled) &&
    synth.setModularAudioGraph(rack.state()) && synth.connectModulation("lfo_1","osc_1_pan") &&
    synth.copyModulatorSettings("env_1","env_2") && synth.copyModulatorSettings("lfo_1","lfo_2") &&
    synth.copyModulatorSettings("random_1","random_2") && !synth.copyModulatorSettings("lfo_1","env_3") &&
    controls.at("env_2_attack")->value()==.43f && controls.at("lfo_2_frequency")->value()==3.f &&
    controls.at("random_2_frequency")->value()==2.f && synth.getLfoSource(1)->stateToJson()==square;
  synth.setModulatorOrder("env_1,env_2,lfo_1,lfo_2,random_1,random_2,");
  auto duplicate=synth.modulatorId("lfo_2");
  controls.at("env_2_rack_present")->set(1.f);
  controls.at("out_envelope")->set(1.f);
  controls.at("fx_envelope")->set(0.f);
  synth.setModulatorOrder("lfo_2,random_2,lfo_1,env_2,env_1,random_1,");
  auto saved=synth.saveToJson();
  synth.loadInitPreset();
  GraphState graph;
  bool kept=duplicate && duplicate!=original && synth.loadFromJson(saved) &&
    synth.modulatorId("lfo_1")==original && synth.modulatorId("lfo_2")==duplicate &&
    !synth.copyModulatorSettings("lfo_1","lfo_2") && synth.getModularAudioGraph(graph) &&
    graph.cables==rack.state().cables && synth.getSourceConnections("lfo_2").empty() &&
    synth.getSourceConnections("lfo_1").size()==1 && controls.at("out_envelope")->value()==1.f &&
    controls.at("fx_envelope")->value()==0.f;
  synth.setModulatorOrder("random_2,lfo_1,env_2,env_1,random_1,");
  synth.resetLfoShape("lfo_2");
  synth.setModulatorOrder("lfo_2,random_2,lfo_1,env_2,env_1,random_1,");
  bool fresh=synth.modulatorId("lfo_2")!=duplicate && synth.modulatorId("lfo_1")==original &&
    synth.getLfoSource(1)->getName()=="Triangle" && synth.getLfoSource(0)->getName()=="Square";
  saved.erase("vitamod_modulator_ids");
  bool legacy=synth.loadFromJson(saved) && synth.modulatorId("lfo_1") && synth.modulatorId("lfo_2") &&
    synth.modulatorId("lfo_1")!=synth.modulatorId("lfo_2");
  std::cout<<"Modulator copy, recall, reuse and migration "<<copied<<" "<<kept<<" "<<fresh<<" "<<legacy<<newLine;
  ok=ok&&copied&&kept&&fresh&&legacy;
  synth.loadInitPreset();
}
{
  using namespace vita_mod;
  synth.loadInitPreset();
  auto legacy=synth.saveToJson();
  legacy["synth_version"]="1.32.0";
  auto& old=legacy["settings"];
  while(old["lfos"].size()>8) old["lfos"].erase(old["lfos"].size()-1);
  for(const auto& c:controls) if(patchOnlyParameter(c.first) &&
      (c.first.find("lfo_")==0 || c.first.find("env_")==0 || c.first.find("random_")==0))
    old.erase(c.first);
  bool boundary=!patchOnlyParameter("env_6_attack") && patchOnlyParameter("env_7_attack") &&
      !patchOnlyParameter("random_4_frequency") && patchOnlyParameter("random_5_frequency") &&
      !patchOnlyParameter("lfo_8_frequency") && patchOnlyParameter("lfo_9_frequency") &&
      controlSourceIndex("velocity")==27 && controlSourceIndex("random")==33;
  synth.setModulatorOrder("env_1,lfo_1,env_12,random_8,");
  synth.getLfoSource(0)->initSquare();
  controls.at("lfo_1_frequency")->set(3.f);
  bool copied=synth.copyModulatorSettings("lfo_1","lfo_16") &&
      synth.getLfoSource(15)->getName()=="Square" && controls.at("lfo_16_frequency")->value()==3.f;
  synth.setModulatorOrder("env_1,lfo_1,env_12,lfo_16,random_8,");
  RackSources active(&synth);
  bool menus=active.has(controlSourceIndex("env_12")) && active.allows("lfo_16_frequency") &&
      active.has(controlSourceIndex("random_8")) && !active.allows("lfo_10_frequency") &&
      !active.allows("env_11_attack") && !active.allows("random_7_frequency");
  controls.at("env_12_rack_present")->set(1.f);
  controls.at("out_envelope")->set(11.f);
  controls.at("fx_envelope")->set(11.f);
  controls.at("env_12_attack")->set(0.f);
  controls.at("env_12_sustain")->set(1.f);
  PatchGraph rack;
  auto osc=rack.add(audioModule(Kind::Oscillator));
  auto master=rack.add(audioModule(Kind::Master));
  auto lfo=rack.add(controlSourceModule(controlSourceIndex("lfo_16")));
  auto env=rack.add(controlSourceModule(controlSourceIndex("env_12")));
  Cable pitch{{lfo,"out"},{osc,"pitch"},.2f,controlSourceIndex("random_8")+1};
  bool routed=audioConnect(rack,osc,master) && rack.connect(pitch) &&
      rack.connect({{env,"out"},{osc,"phase"},.1f}) && synth.setModularAudioGraph(rack.state()) &&
      synth.connectModulation("random_8","osc_1_pan");
  auto saved=synth.saveToJson();
  float peak=rawNotePeak();
  synth.loadInitPreset();
  GraphState state;
  bool recall=synth.loadFromJson(saved) && synth.getModularAudioGraph(state) &&
      state.cables==rack.state().cables && synth.getSourceConnections("random_8").size()==1 &&
      synth.modulatorId("env_12") && synth.modulatorId("lfo_16") && synth.modulatorId("random_8") &&
      controls.at("out_envelope")->value()==11.f && controls.at("fx_envelope")->value()==11.f &&
      synth.getLfoSource(15)->getName()=="Square" && rawNotePeak()>.001f;
  bool clean=synth.loadFromJson(legacy) && synth.getLfoSource(15)->getName()=="Triangle" &&
      !synth.modulatorId("lfo_16") && !synth.hasModularControlSource("random_8") &&
      controls.at("env_12_rack_present")->value()==0.f && controls.at("out_envelope")->value()==0.f;
  std::cout<<"Expanded banks host, copy, menu, routing, recall, legacy, peak "
           <<boundary<<" "<<copied<<" "<<menus<<" "<<routed<<" "<<recall<<" "<<clean<<" "<<peak<<newLine;
  ok=ok&&boundary&&copied&&menus&&routed&&recall&&clean&&peak>.001f;
  synth.loadInitPreset();
}
// Report render time only. Runner speed varies, so correctness never depends on timing.
{
  using namespace vita_mod;
  for(int pass:{0,1}) for(int voices:{1,8}) for(int scenario:{0,1,8,-8}) {
    // Preserve the original render sequence before exercising live rewiring.
    if((scenario<0)!=(pass==1)) continue;
    const bool disconnected=scenario<0;
    const int count=std::abs(scenario);
    synth.loadInitPreset();
    controls.at("oversampling")->set(1.f);
    engine->checkOversampling();
    PatchGraph graph;
    auto fx=graph.add(audioModule(Kind::FxLane));
    auto master=graph.add(audioModule(Kind::Master));
    bool valid=audioConnect(graph,fx,master);
    for(int i=0;i<AudioPlan::kOscillators;++i) {
      auto prefix="osc_"+std::to_string(i+1)+"_";
      controls.at(prefix+"rack_present")->set(i<count?1.f:0.f);
      controls.at(prefix+"on")->set(i<count?1.f:0.f);
      if(i>=count) continue;
      controls.at(prefix+"random_phase")->set(0.f);
      controls.at(prefix+"level")->set(.25f);
      controls.at(prefix+"transpose")->set(float(i));
      auto id=graph.add(audioModule(Kind::Oscillator,i));
      if(!disconnected) valid=audioConnect(graph,id,fx)&&valid;
    }
    valid=valid && synth.setModularAudioGraph(graph.state());
    engine->allSoundsOff();
    for(int n=0;n<voices;++n) engine->noteOn(48+n,.6f,0,0);
    for(int i=0;i<96;++i) engine->process(64);
    uint64_t digest=1469598103934665603ull;
    float peak=0.f;
    for(int block=0;block<32;++block) {
      engine->process(64);
      for(int i=0;i<64;++i) for(int ch=0;ch<2;++ch) {
        float v=engine->output(0)->buffer[i][ch];
        valid=valid && std::isfinite(v);
        peak=std::max(peak,std::abs(v));
        uint32_t bits=0;
        std::memcpy(&bits,&v,sizeof(bits));
        digest=(digest^bits)*1099511628211ull;
      }
    }
    // Same process, same held voices, alternating order. The reference
    // forces the general scheduler and keeps all envelopes tracking notes.
    // Plan publication, presence changes and settling are outside the timer.
    AudioPlan normal;
    valid=compileAudioPlan(graph.state(),normal) && normal.direct_only && valid;
    auto general=normal;
    general.direct_only=false;
    general.modulated_oscillators=~uint32_t(0);
    // Compare the same eight enabled slots connected vs unplugged.
    if(disconnected) {
      general=normal;
      for(int i=0;i<count;++i) general.routes[i]=AudioPlan::kEffects;
    }
    double times[2][10]{}, ratios[10]{};
    for(int trial=0;trial<10;++trial) {
      for(int turn=0;turn<2;++turn) {
        int mode=turn^(trial&1);
        for(int i=kHostEnvelopes;i<vital::kNumEnvelopes;++i)
          controls.at("env_"+std::to_string(i+1)+"_rack_present")->set((mode||disconnected)?0.f:1.f);
        valid=engine->setModularAudioRouting(mode?normal:general)&&valid;
        for(int i=0;i<16;++i) engine->process(64);
        auto start=Time::getHighResolutionTicks();
        for(int i=0;i<128;++i) engine->process(64);
        times[mode][trial]=Time::highResolutionTicksToSeconds(Time::getHighResolutionTicks()-start)*1.e6/128;
        valid=valid && engine->getNumActiveVoices()==voices;
        if(disconnected && mode==0) {
          float resumed=0.f;
          for(int i=0;i<64;++i) resumed=std::max(resumed,std::abs(engine->output(0)->buffer[i][0]));
          valid=valid && resumed>.00001f;
        }
      }
      ratios[trial]=times[1][trial]/times[0][trial];
    }
    for(auto& row:times) std::sort(row,row+10);
    std::sort(ratios,ratios+10);
    std::cout<<"Patch benchmark rate="<<synth.getSampleRate()<<" block=64 voices="<<voices
             <<" osc="<<count<<(disconnected?" connected_us=":" general_us=")<<(times[0][4]+times[0][5])*.5
             <<(disconnected?" unplugged_us=":" optimized_us=")<<(times[1][4]+times[1][5])*.5
             <<" saved_pct="<<100.-50.*(ratios[4]+ratios[5])<<" peak="<<peak<<" hash="<<digest<<newLine;
    ok=ok&&valid&&((count&&!disconnected)?peak>.00001f:peak<.00001f);
    engine->allSoundsOff();
  }
  synth.loadInitPreset();
}
{
  using namespace vita_mod;
  synth.loadInitPreset();
  PatchGraph patch;
  auto osc=patch.add(audioModule(Kind::Oscillator));
  auto master=patch.add(audioModule(Kind::Master));
  bool valid=audioConnect(patch,osc,master)&&synth.setModularAudioGraph(patch.state());
  controls.at("env_12_rack_present")->set(1.f);
  controls.at("env_12_attack")->set(0.f);
  controls.at("env_12_sustain")->set(1.f);
  controls.at("env_1_sustain")->set(0.f);
  controls.at("env_1_attack")->set(0.f);
  controls.at("env_1_decay")->set(0.f);
  controls.at("fx_envelope")->set(1.f);
  engine->noteOn(60,.7f,0,0);
  float silent=livePeak();
  controls.at("out_envelope")->set(11.f);
  float switched=livePeak();
  engine->allSoundsOff();
  controls.at("env_12_rack_present")->set(0.f);
  float selected=rawNotePeak();
  valid=valid && silent>=0.f && silent<.001f && switched>.001f && selected>.001f;
  std::cout<<"Extended envelope held switch and bus-only selection "<<valid<<" "<<silent<<" "<<switched<<" "<<selected<<newLine;
  ok=ok&&valid;
  synth.loadInitPreset();
}
// ENV 2 keeps the note alive on FX while ENV 1 controls the audible bus.
{
  using namespace vita_mod;
  synth.loadInitPreset();
  PatchGraph graph;
  auto osc=graph.add(audioModule(Kind::Oscillator));
  auto master=graph.add(audioModule(Kind::Master));
  bool valid=audioConnect(graph,osc,master)&&synth.setModularAudioGraph(graph.state());
  controls.at("fx_envelope")->set(1.f);
  controls.at("out_envelope")->set(0.f);
  controls.at("env_1_attack")->set(0.f);
  controls.at("env_1_decay")->set(0.f);
  controls.at("env_1_sustain")->set(1.f);
  engine->allSoundsOff();
  engine->noteOn(60,.7f,0,0);
  float held=livePeak();
  controls.at("env_1_sustain")->set(0.f);
  for(int i=0;i<64;++i) engine->process(64);
  float muted=livePeak();
  controls.at("env_1_sustain")->set(1.f);
  float restored=livePeak();
  valid=valid && held>.001f && muted>=0.f && muted<.001f && restored>.001f &&
        engine->getNumActiveVoices()==1;
  std::cout<<"Held sustain automation "<<valid<<" "<<held<<" "<<muted<<" "<<restored<<newLine;
  ok=ok&&valid;
  engine->allSoundsOff();
  synth.loadInitPreset();
}
{
  using namespace vita_mod;
  synth.loadInitPreset();
  PatchGraph graph;
  auto carrier=graph.add(audioModule(Kind::Oscillator));
  auto a=graph.add(audioModule(Kind::Filter,2));
  auto b=graph.add(audioModule(Kind::Filter,1));
  auto end=graph.add(audioModule(Kind::Filter,0));
  auto out=graph.add(audioModule(Kind::Master));
  Cable ret{{end,"out"},{carrier,"phase"},-.25f};
  bool valid=audioConnect(graph,carrier,a)&&audioConnect(graph,a,end)&&
      audioConnect(graph,carrier,b)&&audioConnect(graph,b,end)&&audioConnect(graph,end,out);
  for(int i=1;i<=3;++i) {
    auto prefix="filter_"+std::to_string(i)+"_";
    controls.at(prefix+"rack_present")->set(1.f);
    controls.at(prefix+"on")->set(1.f);
    controls.at(prefix+"cutoff")->set(95.f);
  }
  controls.at("osc_1_random_phase")->set(0.f);
  controls.at("osc_1_unison_voices")->set(3.f);
  valid=valid && graph.connect(ret) && synth.setModularAudioGraph(graph.state());
  auto saved=synth.saveToJson();
  GraphState recalled;
  valid=valid && synth.loadFromJson(saved) && synth.getModularAudioGraph(recalled) &&
        recalled.cables==graph.state().cables;
  const int initialRate=engine->getSampleRate();
  for(int rate:{44100,48000,96000}) for(int os:{0,1,2}) {
    engine->allSoundsOff();
    engine->setSampleRate(rate);
    controls.at("oversampling")->set(float(os));
    engine->checkOversampling();
    for(int note=0;note<40;++note) {
      engine->noteOn(40+note,.45f,0,0);
      engine->process(64);
    }
    valid=valid && livePeak()>.00001f;
    for(int size:{16,32,64,128}) {
      engine->process(size);
      for(int n=0;n<size;++n) for(int ch=0;ch<2;++ch)
        valid=valid && std::isfinite(engine->output(0)->buffer[n][ch]);
    }
    controls.at("filter_2_on")->set(0.f);
    valid=valid && livePeak()>.00001f;
    controls.at("filter_2_on")->set(1.f);
    valid=valid && graph.disconnect(ret) && synth.setModularAudioGraph(graph.state()) && livePeak()>.00001f;
    ret.amount=-ret.amount;
    valid=valid && graph.connect(ret) && synth.setModularAudioGraph(graph.state()) && livePeak()>.00001f;
  }
  valid=valid && graph.erase(b)==EditResult::Changed &&
        synth.setModularAudioGraph(graph.state()) && livePeak()>.00001f;
  engine->allSoundsOff();
  engine->setSampleRate(initialRate);
  engine->checkOversampling();
  std::cout<<"Branched filter return recall, unison, oversampling and steals "<<valid<<newLine;
  ok=ok&&valid;
  engine->allSoundsOff();
  synth.loadInitPreset();
}

// Exercise the oscillator's actual feedback read and commit at block edges.
{
  using namespace vital;
  SynthOscillator::FeedbackGains gains{};
  poly_float history=0.f;
  gains.phase.delayed=gains.history=&history;
  gains.phase.depth=-.5f;
  gains.tick=[](void*,int,poly_float sample)->poly_float { return sample; };
  auto active=poly_float::equal(history,0.f);
  bool valid=true;
  for(int length:{1,3,16,63,128}) {
    history=0.f;
    for(int i=0;i<length;++i) {
      valid=valid && gains.phase.apply(0.f,i)[0]==0.f;
      gains.commit(i,i+1==length?1.f:0.f,active);
    }
    auto first=gains.phase.apply(0.f,0);
    valid=valid && first[0]==-.5f;
    gains.commit(0,first,active);
    valid=valid && gains.phase.apply(0.f,1)[0]==.25f;
    poly_float lanes=1.f;
    lanes.set(0,std::numeric_limits<float>::infinity());
    gains.commit(1,lanes,active);
    valid=valid && history[0]==0.f && history[1]==1.f;
    gains.commit(2,1.f,~active);
    valid=valid && history[0]==0.f && history[1]==0.f;
  }
  std::cout<<"Return impulse, inactive lanes and nonfinite isolation "<<valid<<newLine;
  ok=ok&&valid;
}
// Change enablement during dispatch, including a newly enabled successor.
// Exercise list edits and switches through shared processor state.
{
  struct Probe final : vital::Processor {
    Probe():Processor(0,1) {}
    Probe* clone() const override { return new Probe(*this); }
    int calls=0;
    Probe* wake=nullptr;
    void process(int) override {
      ++calls;
      output()->buffer[0]=0.f;
      if(wake) {
        wake->enable(true);
        enable(false);
      }
    }
  };
  vital::ProcessorRouter router(0,1);
  auto* first=new Probe();
  auto* second=new Probe();
  router.addProcessor(first);
  router.addProcessor(second);
  second->enable(false);
  router.prepareActiveOrder();
  router.process(1);
  first->wake=second;
  router.process(1);
  router.process(1);
  bool valid=first->calls==2 && second->calls==2;
  std::unique_ptr<Probe> copy(second->clone());
  copy->enable(false);
  router.process(1);
  valid=valid && second->calls==2;
  router.removeProcessor(second);
  delete second;
  auto* third=new Probe();
  router.addProcessor(third);
  router.process(1);
  valid=valid && third->calls==1;
  std::cout<<"Control cache wake, clone and removal "<<valid<<newLine;
  ok=ok&&valid;
}
{
  using namespace vita_mod;
  using Mode=SynthBase::InitMode;
  GraphState graph;
  synth.loadInitPreset(Mode::Patch);
  bool valid=synth.getModularAudioGraph(graph) && graph.modules.size()==3 &&
      graph.cables.size()==2 && rawNotePeak()>.001f;
  auto basic=synth.saveToJson();
  synth.loadInitPreset(Mode::Empty);
  float silent=rawNotePeak();
  valid=valid && synth.getModularAudioGraph(graph) && graph.modules.size()==2 &&
      graph.cables.size()==1 && silent>=0 && silent<.00001f;
  auto empty=synth.saveToJson();
  synth.loadInitPreset(Mode::Classic);
  valid=valid && !synth.getModularAudioGraph(graph) && synth.getPresetName()=="Init Classic Preset" &&
      controls.at("osc_3_rack_present")->value()>.5f && controls.at("osc_4_rack_present")->value()<.5f &&
      controls.at("filter_2_rack_present")->value()>.5f && controls.at("smp1_present")->value()>.5f &&
      rawNotePeak()>.001f;
  auto classic=synth.saveToJson();
  valid=valid && synth.loadFromJson(empty) && synth.getModularAudioGraph(graph) && graph.modules.size()==2 &&
      synth.loadFromJson(classic) && !synth.getModularAudioGraph(graph) &&
      synth.loadFromJson(basic) && synth.getModularAudioGraph(graph) && graph.modules.size()==3;
  std::cout<<"Patch, empty and classic init audio and recall "<<valid<<newLine;
  ok=ok&&valid;
  if(valid) {
    PatchCableHistory history;
    auto publish=[&](const GraphState& next) {
      if(!synth.setModularAudioGraph(next)) return false;
      graph=next; return true;
    };
    auto disconnected=graph;
    auto osc=boundModule(graph,audioModule(Kind::Oscillator));
    disconnected.cables.erase(std::remove_if(disconnected.cables.begin(),disconnected.cables.end(),
        [osc](const Cable& c){return c.from.module==osc;}),disconnected.cables.end());
    history.record(graph,disconnected);
    bool edited=publish(disconnected) && rawNotePeak()<.00001f &&
      !history.step(false,graph,[](const GraphState&){return false;}) &&
      history.step(false,graph,publish) && rawNotePeak()>.001f &&
      history.step(true,graph,publish) && rawNotePeak()<.00001f;
    std::cout<<"Cable undo and redo audio "<<edited<<newLine;
    ok=ok&&edited;
  }
  synth.loadInitPreset();
}
