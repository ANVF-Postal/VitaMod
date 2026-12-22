#!/usr/bin/env python3
"""Generate an offline, rebranded standalone and VST3 source tree from the pinned Vital snapshot.

The existing source directory is never modified. Every required edit is checked
against its upstream anchor. Do not use for a different upstream revision.
"""
from pathlib import Path
import argparse
import json
import re
import shutil

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("destination", type=Path)
args = parser.parse_args()
source, root = args.source.resolve(), args.destination.resolve()
assert source != root and not root.exists(), "Use a fresh destination"
shutil.copytree(source, root, ignore=shutil.ignore_patterns(".git"))
def read(path):
    return (root / path).read_text(encoding="utf-8-sig")
def write(path, value):
    (root / path).write_text(value, encoding="utf-8", newline="\n")
def replace(path, old, new, count=1):
    s = read(path)
    assert s.count(old) >= count, f"{path}: missing anchor {old[:80]}"
    write(path, s.replace(old, new, count))
def body(path, signature, replacement):
    s = read(path)
    assert s.count(signature) == 1, f"{path}: function anchor {signature}"
    start = s.index("{", s.index(signature) + len(signature))
    level = 1
    i = start + 1
    while i < len(s) and level:
        level += (s[i] == "{") - (s[i] == "}")
        i += 1
    assert level == 0
    write(path, s[:start] + "{\n  " + replacement + "\n}" + s[i:])

# Standalone VS2019 and VST3 VS2017 projects; no old VST2 SDK
# or Firebase libraries are needed. Build using installed VS2022 toolset.
p = "standalone/builds/vs19/Vial_App.vcxproj"
s = read(p)
assert s.count("REQUIRE_AUTH=1") == 2 and s.count("INTEL_IPP=1") == 2
s = s.replace("REQUIRE_AUTH=1", "NO_AUTH=1;JUCE_USE_CURL=0;JUCE_WEB_BROWSER=0")
s = s.replace("INTEL_IPP=1", "INTEL_IPP=0")
s = s.replace("<PlatformToolset>v142</PlatformToolset>", "<PlatformToolset>v143</PlatformToolset>")
s = s.replace("<UseIntelIPP>Sequential</UseIntelIPP>", "")
s = s.replace("../../../third_party/firebase_cpp_sdk/include;", "")
s = s.replace("../../../third_party/firebase_cpp_sdk/libs/windows/x64/;", "")
s = s.replace(";../../../third_party/firebase_cpp_sdk/libs/windows/x64/", "")
s = s.replace("firebase_auth.lib;firebase_app.lib;", "")
s = s.replace(">Vial</TargetName>", ">VitaMod</TargetName>")
s = s.replace("\\Vial.exe", "\\VitaMod.exe").replace("\\Vial.pdb", "\\VitaMod.pdb")
write(p,s)
replace("standalone/JuceLibraryCode/JuceHeader.h", 'projectName    = "Vial"', 'projectName    = "VitaMod Fork"')
p = "standalone/builds/vs19/resources.rc"
replace(p, '"Vial\\0"', '"VitaMod\\0"', 2)
replace(p, 'VALUE "CompanyName",  "Matt Tytel\\0"', 'VALUE "CompanyName",  "VitaMod contributors\\0"')
# VST3 wrapper and shared code: keep the same offline configuration and toolset.
for project in ("Vial_SharedCode", "Vial_VST3"):
    p = "plugin/builds/vs17/" + project + ".vcxproj"
    s = read(p)
    assert s.count("REQUIRE_AUTH=1") == 2 and s.count("INTEL_IPP=1") == 2
    s = s.replace("REQUIRE_AUTH=1", "NO_AUTH=1;JUCE_USE_CURL=0;JUCE_WEB_BROWSER=0;JUCE_VST3_CAN_REPLACE_VST2=0")
    s = s.replace("INTEL_IPP=1", "INTEL_IPP=0")
    s = s.replace("<PlatformToolset>v141</PlatformToolset>", "<PlatformToolset>v143</PlatformToolset>")
    s = s.replace("<UseIntelIPP>Sequential</UseIntelIPP>", "")
    s = s.replace("../../../third_party/firebase_cpp_sdk/include;", "")
    s = s.replace("../../../third_party/firebase_cpp_sdk/libs/windows/x64/;", "")
    s = s.replace("firebase_auth.lib;firebase_app.lib;firebase_rest_lib.lib;flatbuffers.lib;libcurl.lib;Wldap32.lib;crypt32.lib;", "")
    s = s.replace(r"..\..\..\third_party\VST_SDK\VST2_SDK;", "")
    s = s.replace("JucePlugin_Build_VST=1;", "JucePlugin_Build_VST=0;")
    s = s.replace("JucePlugin_Build_Standalone=1;", "JucePlugin_Build_Standalone=0;")
    assert "firebase_" not in s and "VST2_SDK" not in s and "v141" not in s
    if project == "Vial_VST3":
        s = s.replace(">Vial</TargetName>", ">VitaMod</TargetName>")
        s = s.replace(r"\Vial.vst3", r"\VitaMod.vst3").replace(r"\Vial.pdb", r"\VitaMod.pdb")
        s,n = re.subn(r"<PostBuildEvent>.*?</PostBuildEvent>", "", s, flags=re.S)
        assert n == 2
    write(p,s)
p = "plugin/builds/vs17/Vial.sln"
s = read(p)
s,n = re.subn(r'(?m)^Project\([^\n]* = "Vial - (?:Standalone Plugin|VST)",[^\n]*\n(?s:.*?)^EndProject\n', "", s)
assert n == 2
s,n = re.subn(r"(?m)^.*\{(?:474750D8-FF1F-4B84-B4D9-BCC2046C1126|D6834A6D-CB9A-62A8-A1C1-2F52A9E52636)\}.*\n", "", s)
assert n == 8
write(p,s)
p = "plugin/JuceLibraryCode/JuceHeader.h"
replace(p, 'projectName    = "Vial"', 'projectName    = "VitaMod Fork"')
replace(p, 'companyName    = "Vial Audio"', 'companyName    = "VitaMod contributors"')
p = "plugin/JuceLibraryCode/JucePluginDefines.h"
for old,new in [
    ('"Vial"', '"VitaMod Fork"'), ('"Vial Audio"', '"VitaMod contributors"'),
    ('"vial.audio"', '""'), ('"matthewtytel@gmail.com"', '""'),
    ('0x4f70656e', '0x416e7666'), ('0x5669616c', '0x566d666b'),
    ('audio.vial.synth', 'io.github.anvfpostal.vitamod.fork'),
    ('"Vial Audio: Vial"', '"VitaMod contributors: VitaMod Fork"'),
    ('JucePlugin_Build_VST              1', 'JucePlugin_Build_VST              0'),
    ('JucePlugin_Build_Standalone       1', 'JucePlugin_Build_Standalone       0'),
    ('JucePlugin_Build_AU               1', 'JucePlugin_Build_AU               0'),
    ('JucePlugin_Build_AUv3             1', 'JucePlugin_Build_AUv3             0'),
]:
    replace(p,old,new,2 if old == "audio.vial.synth" else 1)
p = "plugin/builds/vs17/resources.rc"
replace(p, '"Vial\\0"', '"VitaMod\\0"', 2)
replace(p, '"Vial Audio\\0"', '"VitaMod contributors\\0"')
# Keep original copyright attribution; isolate settings and local preset paths.
p = "src/common/load_save.cpp"
replace(p, 'config_options.applicationName = "Vial";', 'config_options.applicationName = "VitaMod Fork";', 3)
replace(p, 'getChildFile("vial")', 'getChildFile("vitamod-fork")')
replace(p, 'getChildFile("Vial")', 'getChildFile("VitaMod Fork")', 2)
body(p, "bool LoadSave::shouldCheckForUpdates()", "return false;")
body(p, "bool LoadSave::shouldWorkOffline()", "return true;")
replace(p,'~/.local/share/vital/','~/.local/share/vitamod-fork/')
body(p,"bool LoadSave::hasDataDirectory()", "return getDataDirectory().isDirectory();")
p = "src/common/startup.cpp"
replace(p,"  if (!LoadSave::isInstalled())\n    return;", """  // Initialize local user folders without a downloaded content package.
  LoadSave::getUserPresetDirectory();
  LoadSave::getUserWavetableDirectory();
  LoadSave::getUserSampleDirectory();
  LoadSave::getUserLfoDirectory();
  LoadSave::getUserSkinDirectory();
  if (!LoadSave::isInstalled())
    return;""")
replace("src/standalone/main.cpp", "wavetable (vital.audio)", "wavetable (VitaMod)")
# Disable services at the call sites and the transport methods themselves.
p = "src/interface/editor_sections/full_interface.cpp"
for sig in ["void FullInterface::noDownloadNeeded()", "void FullInterface::needsUpdate()", "void FullInterface::loggedIn()", "void FullInterface::startDownload()", "void FullInterface::signIn()", "void FullInterface::signOut()"]:
    body(p,sig,"// Offline VitaMod: no external service.")
replace(p, 'String("Vial requires OpenGL version: ")', 'String("VitaMod requires OpenGL version: ")')
p = "src/interface/editor_sections/download_section.cpp"
for sig in ["void DownloadSection::triggerDownload()", "void DownloadSection::startDownload(Thread* thread, URL& url, const File& dest)", "void DownloadSection::finished(URL::DownloadTask* task, bool success)"]:
    body(p,sig,"// Offline VitaMod: remote content download disabled.")
p = "src/interface/editor_sections/update_check_section.cpp"
for sig in ["void UpdateCheckSection::checkUpdate()", "void UpdateCheckSection::checkContentUpdate()", "void UpdateCheckSection::finished(URL::DownloadTask* task, bool success)"]:
    body(p,sig,"// Offline VitaMod: remote update service disabled.")
body(p, "void UpdateCheckSection::buttonClicked(Button* clicked_button)", "setVisible(false);")
replace(p,"There is a new version of Vital!","VitaMod offline build")
replace("src/interface/editor_sections/update_check_section.h","version_request_.startThread();","/* Offline VitaMod: no update thread. */")
p = "src/interface/editor_sections/oscillator_section.cpp"
body(p,"std::string OscillatorSection::loadWavetableFromText(const String& text)", 'return "Text to wavetable is unavailable in this offline build.";')
body(p,"void OscillatorSection::textToWavetable()", 'AlertWindow::showNativeDialogBox("Offline build", "Text to wavetable is unavailable.", false);')
p = "src/interface/editor_components/synth_preset_selector.cpp"
replace(p,'''  std::string logged_in_as = loggedInName();
  if (logged_in_as.empty())
    options.addItem(kLogIn, "Log in");
  else
    options.addItem(kLogOut, "Log out - " + redactEmail(logged_in_as).toStdString());''', '  // No account menu in VitaMod.')
p = "src/interface/editor_sections/preset_browser.cpp"
body(p,"void PresetBrowser::buttonClicked(Button* clicked_button)", "if (clicked_button != store_button_.get())\n    filterPresets();")
p = "src/interface/editor_sections/authentication_section.h"
replace(p,'url.launchInDefaultBrowser();','/* Offline VitaMod: no password-recovery web link. */')
p = "src/interface/editor_sections/popup_browser.cpp"
replace(p,'url.launchInDefaultBrowser();','/* Offline VitaMod: no store web link. */')
body(p,"void PopupBrowser::checkNoContent()", "if (search_box_) search_box_->setVisible(true);\n  download_button_->setVisible(false);")
body(p,"void PopupBrowser::checkStoreButton()", "store_button_->setVisible(false);")
p = "src/interface/editor_sections/about_section.cpp"
replace(p,'"VIAL"','"VITAMOD"')
replace(p,'String("Check for updates")','String("Offline build")')
replace(p,'check_for_updates_->addListener(this);','check_for_updates_->setEnabled(false);')
# Replace logo graphics with original simple geometric VM mark, including the
# compiled binary resources. Retain upstream identifier names for source ABI.
svg_prefix = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
letter = svg_prefix+'<path fill="#fff" d="M12 26h10l13 39 13-39h10L40 80H30z M60 26h10l10 19 10-19h8v54H88V46L80 61 70 46v34H60z"/></svg>'
ring = svg_prefix+'<path fill="#fff" d="M5 5h90v7H12v76h83v7H5z"/></svg>'
skin_path = root / "default.vitalskin"
skin = json.loads(skin_path.read_text(encoding="utf-8-sig"))
skin.update({"Background":"ff25282b","Body":"ff484b4e","Body Heading Background":"ff393c3f","Body Text":"ffe1e3e3","Heading Text":"fff0f0f0","Widget Background":"ff1e2123","Rotary Body":"ff272a2c","Rotary Body Border":"ff4b4e50","Label Background":"ff3a3d40","Modulation Button Selected":"ff4b4d50","Modulation Button Unselected":"ff2b2e30","Body Rounding":5.0,"Widget Rounded Corner":5.0})
skin_text = json.dumps(skin,separators=(",",":"))
skin_path.write_text(skin_text,encoding="utf-8")
resources = {"vital_ring_svg": ring,"vital_v_svg":letter,"vital_word_svg":letter,"vital_word_ring_svg":ring,"default_vitalskin":skin_text}
for symbol, value in resources.items():
    if symbol.endswith("_svg"):
        (root/"icons"/(symbol.removesuffix("_svg")+".svg")).write_text(value,encoding="utf-8")
for target in ("standalone", "plugin"):
    p = f"{target}/JuceLibraryCode/BinaryData.cpp"
    s = read(p)
    hdr = f"{target}/JuceLibraryCode/BinaryData.h"
    h = read(hdr)
    for symbol, value in resources.items():
        pointer = re.search(r"const char\*\s+"+symbol+r"\s*=\s*\(const char\*\)\s*(temp_binary_data_\d+)\s*;",s)
        assert pointer, f"BinaryData symbol not found: {symbol}"
        name=pointer.group(1)
        pattern=r"(static const unsigned char "+name+r"\[\]\s*=\s*).*?;(?=\s*const char\*\s+"+symbol+r"\s*=)"
        # Store bytes as array (works even with arbitrary JSON quoting).
        arr="{"+",".join(str(b) for b in value.encode("utf-8"))+",0};"
        s,n=re.subn(pattern,lambda m:m.group(1)+arr,s,count=1,flags=re.S)
        assert n==1, f"BinaryData array not found: {name}"
        length=len(value.encode("utf-8"))
        h,n=re.subn(r"(\b"+symbol+r"Size\s*=\s*)\d+",lambda m:m.group(1)+str(length),h,count=1)
        assert n==1
        s=re.sub(r"(numBytes\s*=\s*)\d+(;\s*return\s+"+symbol+r"\s*;)",lambda m:m.group(1)+str(length)+m.group(2),s)
    write(p,s);write(hdr,h)

replace("src/interface/look_and_feel/paths.h","BinaryData::vital_v_svg, BinaryData::vital_ring_svgSize","BinaryData::vital_v_svg, BinaryData::vital_v_svgSize")
replace("src/interface/look_and_feel/paths.h","kLogoWidth = 1701","kLogoWidth = 100")
# Fixed note sources retain their parameter identities.
p = "src/interface/editor_sections/modulation_interface.cpp"
replace(p,'keyboard_modulations_bottom_->getButton(0)->overrideText("PRESSURE");','keyboard_modulations_bottom_->getButton(0)->overrideText("PRESSURE");\n  keyboard_modulations_bottom_->getButton(3)->overrideText("RAND");')
# Wide source meters: the same bounds drive the track, label inset and live meter.
p = "src/interface/editor_components/modulation_button.h"
replace(p, "kMeterAreaRatio = 0.05f", "kMeterAreaRatio = 0.10f")
p = "src/interface/editor_components/modulation_button.cpp"
replace(p, "kMinMeterWidth = 4", "kMinMeterWidth = 7")
# The upstream track overpaint squared its right corners. Keep the rounded
# rectangle only; the live modulation indicator uses the same meter bounds.
replace(p, """  float meter_width = meter_bounds.getWidth();
  g.fillRect(meter_bounds.getX() + meter_width / 2.0f, meter_bounds.getY(), meter_width / 2, meter_bounds.getHeight());
""", "")


# RAND: waveform above a single control row, preserving all existing parameters.
p = "src/interface/editor_sections/random_section.cpp"
replace(p, "int frequency_right = getWidth() - widget_margin;",
        "int frequency_right = sync_type_->getX() - widget_margin;")
replace(p, 'drawLabel(g, TRANS("STYLE"),', 'drawLabel(g, TRANS("MODE"),')
replace(p, 'drawLabel(g, TRANS("FREQUENCY"),', 'drawLabel(g, TRANS("TEMPO"),')
s = read(p)
a = s.index("  int knob_section_height = getKnobSectionHeight();", s.index("void RandomSection::resized()"))
b = s.index("  tempo_->setBounds", a)
s = s[:a] + '''  int margin = std::max(1, (int)findValue(Skin::kWidgetMargin));
  int available_height = std::max(1, getHeight() - 3 * margin);
  int row_height = std::min((int)getKnobSectionHeight(), std::max(1, available_height * 36 / 100));
  int viewer_height = std::max(1, available_height - row_height);
  viewer_->setBounds(margin, margin, std::max(1, getWidth() - 2 * margin), viewer_height);

  int control_y = viewer_->getBottom() + margin;
  int control_width = std::max(4, getWidth() - 5 * margin);
  int style_width = control_width * 27 / 100;
  int tempo_width = control_width * 29 / 100;
  int sync_width = (control_width - style_width - tempo_width) / 2;
  style_->setBounds(margin, control_y, style_width, row_height);
  int frequency_x = style_->getRight() + margin;
  placeTempoControls(frequency_x, control_y, tempo_width, row_height, frequency_.get(), sync_.get());
  int sync_x = frequency_x + tempo_width + margin;
  int button_height = std::min(row_height, (int)findValue(Skin::kTextButtonHeight));
  int button_y = control_y + (row_height - button_height) / 2;
  sync_type_->setBounds(sync_x, button_y, sync_width, button_height);
  stereo_->setBounds(sync_type_->getRight() + margin, button_y,
                     std::max(1, getWidth() - 2 * margin - sync_type_->getRight()), button_height);
''' + s[b:]
write(p, s)

# Real JUCE viewport for the existing modulation groups; retain the logical
# SynthSection registrations, so all DSP parameters and drag sources stay intact.
p = "src/interface/editor_sections/modulation_interface.h"
replace(p, "class ModulationInterface  : public SynthSection, public ModulationTabSelector::Listener {",
        """class ModulationInterface : public SynthSection, public ModulationTabSelector::Listener,
                            public ScrollBar::Listener {
  class RackViewport : public Viewport {
    public:
      std::function<void(int)> onScroll;
      void visibleAreaChanged(const Rectangle<int>& area) override {
        Viewport::visibleAreaChanged(area);
        if (onScroll) onScroll(area.getY());
      }
  };""")
replace(p, "    void paintBackgroundShadow(Graphics& g) override;",
        """    void paintBackgroundShadow(Graphics& g) override;
    void paintChildrenShadows(Graphics& g) override { }
    void scrollBarMoved(ScrollBar*, double position) override;
    void rackScrolled(int position);""")
replace(p, "  private:\n    std::unique_ptr<EnvelopeSection>",
        """  private:
    Component rack_;
    RackViewport rack_viewport_;
    bool laying_out_ = false;
    std::unique_ptr<OpenGlScrollBar> rack_scroll_bar_;
    std::unique_ptr<EnvelopeSection>""")
p = "src/interface/editor_sections/modulation_interface.cpp"
replace(p, '#include "synth_gui_interface.h"', '#include "synth_gui_interface.h"\n#include "full_interface.h"')
replace(p, 'SynthSection("modulation") {',
        '''SynthSection("modulation") {
  addAndMakeVisible(rack_viewport_);
  rack_viewport_.setViewedComponent(&rack_, false);
  rack_viewport_.setScrollBarsShown(false, false, true, false);
  rack_viewport_.onScroll = [this](int position) { rackScrolled(position); };''')
for obj in ("envelopes_[i]", "lfos_[i]", "random_lfos_[i]",
            "envelope_tab_selector_", "lfo_tab_selector_", "random_tab_selector_"):
    replace(p, f"addSubSection({obj}.get());",
            f"addSubSection({obj}.get(), false);\n" + ("    " if "[i]" in obj else "  ") + f"rack_.addAndMakeVisible({obj}.get());")
replace(p, "  setOpaque(false);",
        """  rack_scroll_bar_ = std::make_unique<OpenGlScrollBar>();
  rack_scroll_bar_->setShrinkLeft(true);
  addAndMakeVisible(rack_scroll_bar_.get());
  addOpenGlComponent(rack_scroll_bar_->getGlComponent());
  rack_scroll_bar_->addListener(this);
  setOpaque(false);""")
replace(p, "ModulationInterface::~ModulationInterface() { }",
        """ModulationInterface::~ModulationInterface() {
  rack_viewport_.onScroll = {};
  rack_scroll_bar_->removeListener(this);
  rack_viewport_.setViewedComponent(nullptr, false);
}

void ModulationInterface::scrollBarMoved(ScrollBar*, double position) {
  rack_viewport_.setViewPosition(0, (int)position);
}

void ModulationInterface::rackScrolled(int position) {
  if (laying_out_ || !rack_scroll_bar_) return;
  rack_scroll_bar_->setCurrentRange(position, rack_viewport_.getHeight(), dontSendNotification);
  repaintBackground();
  if (auto* parent = findParentComponentOfClass<FullInterface>())
    parent->modulationRackScrolled();
}""")
body(p, "void ModulationInterface::paintBackground(Graphics& g)", '''
  g.fillAll(findColour(Skin::kBackground, true));
  paintBackgroundShadow(g);
  g.saveState();
  g.reduceClipRegion(rack_viewport_.getBounds());
  auto paintGroup = [&](ModulationTabSelector* tabs, SynthSection* editor) {
    auto tab_bounds = getLocalArea(tabs, tabs->getLocalBounds());
    auto editor_bounds = getLocalArea(editor, editor->getLocalBounds());
    auto body = tab_bounds.getUnion(editor_bounds);
    paintBody(g, body);
    paintChildBackground(g, tabs);
    paintChildBackground(g, editor);
    g.saveState();
    g.reduceClipRegion(editor_bounds);
    paintBorder(g, body);
    g.restoreState();
  };
  for (auto& editor : envelopes_)
    if (editor->isVisible()) paintGroup(envelope_tab_selector_.get(), editor.get());
  for (auto& editor : lfos_)
    if (editor->isVisible()) paintGroup(lfo_tab_selector_.get(), editor.get());
  for (auto& editor : random_lfos_)
    if (editor->isVisible()) paintGroup(random_tab_selector_.get(), editor.get());
  g.restoreState();
  paintChildBackground(g, keyboard_modulations_top_.get());
  paintChildBackground(g, keyboard_modulations_bottom_.get());
''')
body(p, "void ModulationInterface::paintBackgroundShadow(Graphics& g)", '''
  g.saveState();
  g.reduceClipRegion(rack_viewport_.getBounds());
  auto shadow = [&](Component* child) {
    paintTabShadow(g, getLocalArea(child, child->getLocalBounds()));
  };
  shadow(envelope_tab_selector_.get());
  shadow(envelopes_[0].get());
  shadow(lfo_tab_selector_.get());
  shadow(lfos_[0].get());
  shadow(random_tab_selector_.get());
  shadow(random_lfos_[0].get());
  g.restoreState();
  paintTabShadow(g, keyboard_modulations_top_->getBounds());
  paintTabShadow(g, keyboard_modulations_bottom_->getBounds());
''')
body(p, "void ModulationInterface::resized()", '''
  if (getWidth() <= 0 || getHeight() <= 0) return;
  laying_out_ = true;
  int padding = std::max(1, (int)getPadding());
  int notes_height = std::max(32, getHeight() / 10);
  int notes_y = getHeight() - notes_height;
  int rack_height = std::max(1, notes_y - padding);
  int scroll_width = std::max(8, (int)findValue(Skin::kLargePadding));
  int rack_width = std::max(1, getWidth() - scroll_width);
  int mod_width = (int)findValue(Skin::kModulationButtonWidth);
  int knob_height = (int)getKnobSectionHeight();
  int envelope_height = std::max(2 * knob_height, rack_height * 34 / 100);
  int lfo_height = std::max(3 * knob_height, rack_height * 43 / 100);
  int random_height = std::max(2 * knob_height, rack_height * 35 / 100);
  int lfo_y = envelope_height + padding;
  int random_y = lfo_y + lfo_height + padding;
  int content_height = random_y + random_height;
  int position = rack_viewport_.getViewPositionY();

  rack_viewport_.setBounds(0, 0, rack_width, rack_height);
  rack_.setSize(rack_width, content_height);
  envelope_tab_selector_->setBounds(0, 0, mod_width, envelope_height);
  for (auto& editor : envelopes_)
    editor->setBounds(mod_width, 0, rack_width - mod_width, envelope_height);
  lfo_tab_selector_->setBounds(0, lfo_y, mod_width, lfo_height);
  for (auto& editor : lfos_)
    editor->setBounds(mod_width, lfo_y, rack_width - mod_width, lfo_height);
  random_tab_selector_->setBounds(0, random_y, mod_width, random_height);
  for (auto& editor : random_lfos_)
    editor->setBounds(mod_width, random_y, rack_width - mod_width, random_height);

  const int half = (getWidth() - padding) / 2;
  keyboard_modulations_top_->setBounds(0, notes_y, half, notes_height);
  keyboard_modulations_bottom_->setBounds(half + padding, notes_y,
      getWidth() - half - padding, notes_height);
  envelope_tab_selector_->setFontSize(getModFontSize());
  lfo_tab_selector_->setFontSize(getModFontSize());
  random_tab_selector_->setFontSize(getModFontSize());
  keyboard_modulations_top_->setFontSize(getModFontSize());
  keyboard_modulations_bottom_->setFontSize(getModFontSize());

  for (auto& editor : envelopes_) editor->setScrollWheelEnabled(false);
  for (auto& editor : lfos_) editor->setScrollWheelEnabled(false);
  for (auto& editor : random_lfos_) editor->setScrollWheelEnabled(false);

  rack_scroll_bar_->setBounds(rack_width + 1, 0, scroll_width - 2, rack_height);
  rack_scroll_bar_->setColor(findColour(Skin::kLightenScreen, true));
  rack_scroll_bar_->setRangeLimits(0.0, content_height, dontSendNotification);
  rack_viewport_.setViewPosition(0, position);
  rack_scroll_bar_->setCurrentRange(rack_viewport_.getViewPositionY(), rack_height, dontSendNotification);
  laying_out_ = false;
  SynthSection::resized();
''')
# Repaint the complete clipped rack when any child asks for a background update.
p = "src/interface/editor_sections/full_interface.h"
replace(p, "    void modulationsScrolled() override;",
        "    void modulationsScrolled() override;\n    void modulationRackScrolled();")
p = "src/interface/editor_sections/full_interface.cpp"
replace(p, "  if (effects_interface_ != nullptr && effects_interface_->isParentOf(child))",
        """  if (modulation_interface_ && modulation_interface_->isParentOf(child))
    child = modulation_interface_.get();

  if (effects_interface_ != nullptr && effects_interface_->isParentOf(child))""")
replace(p, """void FullInterface::repaintOpenGlBackground(OpenGlComponent* component) {
  if (!background_image_.isValid())""",
        """void FullInterface::repaintOpenGlBackground(OpenGlComponent* component) {
  if (modulation_interface_ && modulation_interface_->isParentOf(component)) {
    repaintChildBackground(modulation_interface_.get());
    return;
  }
  if (!background_image_.isValid())""")
replace(p, "void FullInterface::modulationsScrolled() {",
        """void FullInterface::modulationRackScrolled() {
  ScopedLock lock(open_gl_critical_section_);
  if (modulation_manager_)
    modulation_manager_->rackScrolled();
  open_gl_context_.triggerRepaint();
}

void FullInterface::modulationsScrolled() {""")

# Source-level overlays live in the global modulation manager rather than in
# the JUCE viewport. Clip meter dots and hide partially clipped amount knobs.
p = "src/interface/editor_sections/modulation_manager.h"
replace(p, "    void setVisibleMeterBounds();",
        "    void setVisibleMeterBounds();\n    void rackScrolled();")
p = "src/interface/editor_sections/modulation_manager.cpp"
replace(p, "  bool showingInParents(Component* component) {",
        """  bool fullyVisibleInViewport(Component* component) {
    if (auto* viewport = component->findParentComponentOfClass<Viewport>())
      return viewport->getLocalBounds().contains(viewport->getLocalArea(component, component->getLocalBounds()));
    return true;
  }

  bool showingInParents(Component* component) {""")
replace(p, "    slider->setVisible(showingInParents(modulation_button));",
        "    slider->setVisible(showingInParents(modulation_button) && fullyVisibleInViewport(modulation_button));")
replace(p, "  expand_button->setVisible(showingInParents(modulation_button));",
        "  expand_button->setVisible(showingInParents(modulation_button) && fullyVisibleInViewport(modulation_button));")
replace(p, "    bool active = button->isActiveModulation() || button->hasAnyModulation();",
        """    if (auto* viewport = button->findParentComponentOfClass<Viewport>()) {
      auto clip = getLocalArea(viewport, viewport->getLocalBounds());
      float clip_top = 1.0f - 2.0f * clip.getY() / height;
      float clip_bottom = 1.0f - 2.0f * clip.getBottom() / height;
      top = std::max(top, clip_bottom);
      bottom = std::min(bottom, clip_top);
    }
    bool active = button->isActiveModulation() || button->hasAnyModulation();""")
replace(p, "if (w <= 0.0f || mod_readout.second->isClearValue(readout_value)",
        "if (w <= 0.0f || bottom <= top || mod_readout.second->isClearValue(readout_value)")
replace(p, "  if (component) {\n    current_modulator_quad_.setTargetComponent(component);",
        "  if (component && fullyVisibleInViewport(component)) {\n    current_modulator_quad_.setTargetComponent(component);")
replace(p, "void ModulationManager::setVisibleMeterBounds() {",
        """void ModulationManager::rackScrolled() {
  hideModulationAmountCallout();
  hideModulationAmountOverlay();
  setVisibleMeterBounds();
  positionModulationAmountSliders();
}

void ModulationManager::setVisibleMeterBounds() {""")
# Ensure fully clipped GL components cannot inherit an earlier scissor rectangle.
p = "src/interface/editor_components/open_gl_component.cpp"
replace(p, """  if (visible_bounds.getWidth() <= 0 || visible_bounds.getHeight() <= 0)
    return false;""",
        """  if (visible_bounds.getWidth() <= 0 || visible_bounds.getHeight() <= 0) {
    glScissor(0, 0, 0, 0);
    return false;
  }""")
replace(p, """              gl_scale * visible_bounds.getWidth(), gl_scale * visible_bounds.getHeight());
  }
}""",
        """              gl_scale * visible_bounds.getWidth(), gl_scale * visible_bounds.getHeight());
  }
  else
    glScissor(0, 0, 0, 0);
}""")

# The source distribution does not need these unused proprietary or
# service-related SDK trees, other generated project targets, or original logos.
for directory in ["third_party/firebase_cpp_sdk","third_party/VST_SDK","headless","tests","debian"]:
    path=root/directory
    if path.exists(): shutil.rmtree(path)
# standalone project enumerates Firebase files as excluded headers only? require
# the active compiler and linker references to be absent.
assert "firebase_" not in read("standalone/builds/vs19/Vial_App.vcxproj").split("<ItemGroup>")[0]
assert "NO_AUTH=1" in read("standalone/builds/vs19/Vial_App.vcxproj")
# Report potential unintended network call sites in project-owned source.
calls=re.compile(r"\b(?:launchInDefaultBrowser|downloadToFile|readEntireTextStream|createInputStream|WebInputStream)\s*\(")
findings=[]
for file in sorted((root/"src").rglob("*")):
    if file.suffix not in {".cpp",".h"}:continue
    for number,line in enumerate(file.read_text(encoding="utf-8-sig",errors="replace").splitlines(),1):
        if calls.search(line):findings.append(f"{file.relative_to(root)}:{number}: {line.strip()}")
print("Remaining potential network calls (must be reviewed before delivery):")
print("\n".join(findings) if findings else "None")
# Do not allow a test artifact when any service transport call survives.
if findings:
    raise SystemExit("Offline source gate failed; review remaining calls.")
(root/"VITAMOD-BUILD.txt").write_text("VitaMod experimental offline standalone and VST3.\nUpstream 636ca0ef517a4db087a6a08a6a8a5e704e21f836; see original LICENSE and source headers.\n",encoding="utf-8")
print("Offline standalone and VST3 source prepared:",root)
