// VitaMod contributors. GPL-3.0-or-later.
// Runs in the standalone rack test with two deterministic oscillators.
{
  const auto dry_state=synth.saveToJson();
  using Osc=vital::SynthOscillator;
  Cable own_wave{{warp_carrier,"out"},{warp_carrier,"wave_warp"},0.f};
  Cable own_spectral{{warp_carrier,"out"},{warp_carrier,"spectral_warp"},0.f};
  auto publish=[&]() { return synth.setModularAudioGraph(warp_graph.state()); };
  auto change=[&](Cable& cable,float depth) {
    if(!warp_graph.setDepth(cable.from,cable.to,depth)) return false;
    cable.amount=depth; // disconnect compares the complete cable, including depth
    return publish();
  };
  auto measure=[&](const char* name) {
    auto start=juce::Time::getMillisecondCounterHiRes();
    double result=motion();
    std::cout<<"Warp check "<<name<<" motion "<<result<<" elapsed ms "
             <<(juce::Time::getMillisecondCounterHiRes()-start)<<newLine;
    return result;
  };
  bool passed=warp_graph.connect(wave_patch)&&warp_graph.connect(spectral_patch)&&
      warp_graph.connect(own_wave)&&warp_graph.connect(own_spectral)&&publish();
  double zero=measure("zero");
  passed=change(own_wave,.85f)&&passed;
  double wp=measure("wave +");
  passed=change(own_wave,-.85f)&&passed;
  double wn=measure("wave -");
  passed=change(own_wave,0.f)&&change(own_spectral,.9f)&&passed;
  double sp=measure("spectral +");
  passed=change(own_spectral,-.9f)&&passed;
  double sn=measure("spectral -");
  passed=passed && zero>0 && wp>0 && wn>0 && sp>0 && sn>0 &&
      std::abs(zero-warp_dry)<warp_dry*.05 &&
      std::abs(wp-zero)>zero*.01 && std::abs(wn-zero)>zero*.01 &&
      std::abs(sp-zero)>zero*.01 && std::abs(sn-zero)>zero*.01;

  // A dormant warp cannot close a loop with a native FM/RM source.
  // Live loops silence the carrier, and turning the mode off restores it.
  for(auto type:{Osc::kFmOscillatorA,Osc::kRmOscillatorA}) {
    controls["osc_2_distortion_type"]->set(float(type));
    controls["osc_1_distortion_type"]->set(float(Osc::kNone));
    bool routed=change(wave_patch,.5f);
    engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
    float dormant=livePeak();
    controls["osc_1_distortion_type"]->set(float(Osc::kBend));
    float blocked=livePeak();
    controls["osc_1_distortion_type"]->set(float(Osc::kNone));
    float recovered=livePeak();
    engine->allSoundsOff();
    std::cout<<"FM/RM inactive, loop, recovery "<<dormant<<", "<<blocked<<", "<<recovered<<newLine;
    passed=routed && dormant>.001f && blocked>=0 && blocked<.001f && recovered>.001f && passed;
    passed=change(wave_patch,0.f)&&passed;
  }
  controls["osc_2_distortion_type"]->set(float(Osc::kNone));
  controls["osc_1_distortion_type"]->set(float(Osc::kBend));
  passed=change(own_wave,.55f)&&change(wave_patch,-.4f)&&change(spectral_patch,.35f)&&passed;
  std::cout<<"Self warp mixed sources "<<passed<<newLine;
  auto saved=synth.saveToJson();
  passed=synth.loadFromJson(saved)&&synth.getModularAudioGraph(saved_graph)&&
      encodePatchGraph<json>(saved_graph)==saved["vitamod_audio_graph"]&&passed;
  std::cout<<"Self warp persistence "<<passed<<newLine;
  controls["osc_1_unison_voices"]->set(3.f);
  controls["oversampling"]->set(1.f);
  engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);
  for(int step=0;step<4;++step) {
    bool bipolar=(step%2)==0;
    controls["osc_1_distortion_type"]->set(float(bipolar?Osc::kSqueeze:Osc::kQuantize));
    controls["osc_1_spectral_morph_type"]->set(float(bipolar?Osc::kVocode:Osc::kLowPass));
    float peak=livePeak();
    std::cout<<"Self warp held step "<<step<<" peak "<<peak<<newLine;
    passed=peak>.001f && passed;
    for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
      passed=std::isfinite(engine->output(0)->buffer[n][lane])&&passed;
    if(step==1) {
      engine->allSoundsOff();
      engine->noteOn(62,.7f,0,0);
    }
  }
  passed=warp_graph.disconnect(own_wave)&&warp_graph.disconnect(own_spectral)&&
      warp_graph.disconnect(wave_patch)&&warp_graph.disconnect(spectral_patch)&&publish()&&passed;
  passed=livePeak()>.001f && passed;
  engine->allSoundsOff();
  wave_patch.amount=0.f;
  spectral_patch.amount=0.f;
  passed=synth.loadFromJson(dry_state)&&passed;
  std::cout<<"Self warp and FM/RM recovery "<<(passed?"passed":"failed")<<newLine;
  warp_ok=warp_ok&&passed;
}
