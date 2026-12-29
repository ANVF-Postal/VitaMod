// VitaMod contributors. GPL-3.0-or-later.
// Same harness for the pinned upstream engine and explicit VitaMod graphs.
      else if (command.contains(" --engine-benchmark ")) {
        HeadlessSynth synth;
        auto& controls=synth.getControls();
        auto* engine=synth.getEngine();
        bool valid=true;
        for(int voices:{1,8}) for(int count:{0,1,3}) {
          synth.loadInitPreset();
          controls.at("oversampling")->set(1.f);
          engine->checkOversampling();
          controls.at("sample_on")->set(0.f);
#ifdef VITAMOD_COMPARE_PATCH
          vita_mod::PatchGraph graph;
          auto fx=graph.add(vita_mod::audioModule(vita_mod::Kind::FxLane));
          auto master=graph.add(vita_mod::audioModule(vita_mod::Kind::Master));
          valid=vita_mod::audioConnect(graph,fx,master)&&valid;
#endif
          for(int i=0;i<3;++i) {
            auto prefix="osc_"+std::to_string(i+1)+"_";
            controls.at(prefix+"on")->set(i<count?1.f:0.f);
            controls.at(prefix+"random_phase")->set(0.f);
            controls.at(prefix+"level")->set(.25f);
            controls.at(prefix+"transpose")->set(float(i));
            controls.at(prefix+"unison_voices")->set(1.f);
            controls.at(prefix+"destination")->set(float(vital::constants::kEffects));
#ifdef VITAMOD_COMPARE_PATCH
            controls.at(prefix+"rack_present")->set(i<count?1.f:0.f);
            if(i<count) {
              auto id=graph.add(vita_mod::audioModule(vita_mod::Kind::Oscillator,i));
              valid=vita_mod::audioConnect(graph,id,fx)&&valid;
            }
#endif
          }
#ifdef VITAMOD_COMPARE_PATCH
          valid=synth.setModularAudioGraph(graph.state())&&valid;
#endif
          engine->allSoundsOff();
          for(int i=0;i<voices;++i) engine->noteOn(48+i,.6f,0,0);
          for(int i=0;i<128;++i) engine->process(64);
          float peak=0.f;
          for(int block=0;block<32;++block) {
            engine->process(64);
            for(int i=0;i<64;++i) for(int ch=0;ch<2;++ch) {
              float sample=engine->output(0)->buffer[i][ch];
              valid=valid && std::isfinite(sample);
              peak=std::max(peak,std::abs(sample));
            }
          }
          double times[9]{};
          for(auto& us:times) {
            auto start=Time::getHighResolutionTicks();
            for(int i=0;i<256;++i) engine->process(64);
            us=Time::highResolutionTicksToSeconds(Time::getHighResolutionTicks()-start)*1.e6/256;
          }
          std::sort(times,times+9);
          valid=valid && engine->getNumActiveVoices()==voices && (count?peak>.00001f:peak<.00001f);
          std::cout<<"Engine comparison "
#ifdef VITAMOD_COMPARE_PATCH
                   <<"Patch"
#else
                   <<"Vital"
#endif
                   <<" rate="<<synth.getSampleRate()<<" os="<<engine->getOversamplingAmount()
                   <<" voices="<<voices<<" oscillators="<<count<<" us="<<times[4]<<" peak="<<peak<<newLine;
#ifdef VITAMOD_COMPARE_PATCH
          // Alternate order on the same voices so VM speed and oscillator
          // cost are shared. Never make build success depend on timing.
          double ratios[10]{};
          for(int trial=0;trial<10;++trial) {
            double ticks[2]{};
            for(int turn=0;turn<2;++turn) {
              int cached=turn^(trial&1);
              engine->useControlCache(cached!=0);
              for(int i=0;i<8;++i) engine->process(64);
              auto begin=Time::getHighResolutionTicks();
              for(int i=0;i<128;++i) engine->process(64);
              ticks[cached]=double(Time::getHighResolutionTicks()-begin);
            }
            ratios[trial]=ticks[1]/ticks[0];
          }
          engine->useControlCache(true);
          std::sort(ratios,ratios+10);
          std::cout<<"Control cache voices="<<voices<<" osc="<<count
                   <<" saved_pct="<<100.-50.*(ratios[4]+ratios[5])<<newLine;
#endif
          engine->allSoundsOff();
        }
        if(valid) std::cout<<"Benchmark passed"<<newLine;
        setApplicationReturnValue(valid?0:1);
        quit();
      }
