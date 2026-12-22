cmake_minimum_required(VERSION 3.22)
project(VitaMod VERSION 0.2.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(VITAMOD_BUILD_PLUGIN "Build the JUCE plugin and standalone" ON)
option(VITAMOD_BUILD_CLAP "Build the CLAP wrapper when building plugins" ON)
include(CTest)

add_library(vitamod_engine STATIC src/engine/Synth.cpp src/engine/Graph.cpp src/engine/GraphSynth.cpp)
target_include_directories(vitamod_engine PUBLIC src/engine)
set_target_properties(vitamod_engine PROPERTIES POSITION_INDEPENDENT_CODE ON)
if(BUILD_TESTING)
    add_executable(vitamod_engine_tests tests/SynthTests.cpp)
    target_link_libraries(vitamod_engine_tests PRIVATE vitamod_engine)
    add_test(NAME vitamod_engine COMMAND vitamod_engine_tests)
    find_package(Threads REQUIRED)
    add_executable(vitamod_graph_tests tests/GraphTests.cpp)
    target_link_libraries(vitamod_graph_tests PRIVATE vitamod_engine Threads::Threads)
    add_dependencies(vitamod_engine_tests vitamod_graph_tests)
    add_test(NAME vitamod_graph COMMAND vitamod_graph_tests)
    add_executable(vitamod_voice_layout_tests tests/VoiceLayoutTests.cpp)
    target_include_directories(vitamod_voice_layout_tests PRIVATE src/plugin)
    add_dependencies(vitamod_engine_tests vitamod_voice_layout_tests)
    add_test(NAME vitamod_voice_layout COMMAND vitamod_voice_layout_tests)
endif()

if(VITAMOD_BUILD_PLUGIN)
    include(FetchContent)
    include(cmake/Dependencies.cmake)
    FetchContent_Declare(juce
        GIT_REPOSITORY https://github.com/juce-framework/JUCE.git
        GIT_TAG "${VITAMOD_JUCE_REV}"
        GIT_SHALLOW FALSE
        GIT_PROGRESS TRUE)
    FetchContent_MakeAvailable(juce)

    # JUCE 8.0.11 already supplies the MIT VST3 3.8 SDK. Do not fetch
    # or override it with an older SDK.
    set(vst3_sdk "${juce_SOURCE_DIR}/modules/juce_audio_processors_headless/format_types/VST3_SDK")
    if(NOT EXISTS "${vst3_sdk}/LICENSE.txt")
        message(FATAL_ERROR "Pinned JUCE VST3 SDK license is missing.")
    endif()
    file(READ "${vst3_sdk}/LICENSE.txt" vst3_license)
    if(NOT vst3_license MATCHES "MIT License")
        message(FATAL_ERROR "Expected the MIT-licensed bundled VST3 SDK.")
    endif()

    if(VITAMOD_BUILD_CLAP)
        set(CLAP_JUCE_EXTENSIONS_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
        FetchContent_Declare(clap_juce_extensions
            GIT_REPOSITORY https://github.com/free-audio/clap-juce-extensions.git
            GIT_TAG "${VITAMOD_CLAP_JUCE_REV}"
            GIT_SHALLOW FALSE
            GIT_SUBMODULES_RECURSE TRUE
            GIT_PROGRESS TRUE)
        FetchContent_MakeAvailable(clap_juce_extensions)
    endif()

    juce_add_plugin(VitaMod
        COMPANY_NAME "VitaMod contributors"
        BUNDLE_ID "io.github.anvfpostal.vitamod"
        PLUGIN_MANUFACTURER_CODE Anvf
        PLUGIN_CODE Vtmd
        PRODUCT_NAME "VitaMod"
        FORMATS VST3 Standalone
        IS_SYNTH TRUE
        NEEDS_MIDI_INPUT TRUE
        NEEDS_MIDI_OUTPUT FALSE
        IS_MIDI_EFFECT FALSE
        COPY_PLUGIN_AFTER_BUILD FALSE)

    target_sources(VitaMod PRIVATE src/plugin/PluginProcessor.cpp)
    target_include_directories(VitaMod PRIVATE src)
    target_link_libraries(VitaMod PRIVATE vitamod_engine juce::juce_audio_utils)
    target_compile_definitions(VitaMod PUBLIC
        JUCE_VST3_CAN_REPLACE_VST2=0 JUCE_USE_CURL=0 JUCE_WEB_BROWSER=0
        JUCE_USE_FLAC=0 JUCE_USE_OGGVORBIS=0)
    if(VITAMOD_BUILD_CLAP)
        clap_juce_extensions_plugin(TARGET VitaMod
            CLAP_ID "io.github.anvfpostal.vitamod"
            CLAP_FEATURES instrument synthesizer)
    endif()
endif()
