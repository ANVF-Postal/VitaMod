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
  int row_height = std::min(std::max(1, (int)(0.70f * getKnobSectionHeight())),
                            std::max(1, available_height * 36 / 100));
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
  int button_height = std::min(row_height, std::max(1, (int)(0.70f * findValue(Skin::kTextButtonHeight))));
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

# Expandable racks, milestone 1: use a bounded pool of real modules, with
# persistent occupancy parameters distinct from the pre-existing power switches.
# New host params are appended after the original list by version ordering.
p = "src/common/synth_constants.h"
replace(p, "constexpr int kNumOscillators = 3;", "constexpr int kNumOscillators = 4;")
p = "src/common/synth_parameters.cpp"
replace(p, "    for (int osc = kNumOscillatorsOld; osc < kNumOscillators; ++osc) {\n"
           "      addParameterGroup(osc_parameter_list, num_osc_parameters, osc, kOscIdPrefix,\n"
           "                        kOscNamePrefix, kNewOscillatorVersion);\n    }",
        """    for (int osc = kNumOscillatorsOld; osc < 3; ++osc) {
      addParameterGroup(osc_parameter_list, num_osc_parameters, osc, kOscIdPrefix,
                        kOscNamePrefix, kNewOscillatorVersion);
    }
    constexpr int kRackParameterVersion = 0x010100;
    for (int osc = 3; osc < kNumOscillators; ++osc)
      addParameterGroup(osc_parameter_list, num_osc_parameters, osc, kOscIdPrefix,
                        kOscNamePrefix, kRackParameterVersion);

    static const ValueDetails rack_presence[] = {
      { "rack_present", kRackParameterVersion, 0.0, 1.0, 1.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "In Rack", strings::kOffOnNames }
    };
    for (int osc = 0; osc < kNumOscillators; ++osc)
      addParameterGroup(rack_presence, 1, osc, kOscIdPrefix, kOscNamePrefix);
    for (int filter = 0; filter < kNumFilters; ++filter)
      addParameterGroup(rack_presence, 1, filter, kFilterIdPrefix, kFilterNamePrefix);""")
replace(p, '    details_lookup_["osc_3_destination"].default_value = 3.0f;',
        '''    details_lookup_["osc_3_destination"].default_value = 3.0f;
    details_lookup_["osc_4_rack_present"].default_value = 0.0f;
    details_lookup_["osc_4_on"].default_value = 1.0f;
    details_lookup_["osc_4_destination"].default_value = 3.0f;''')
p = "src/synthesis/modules/oscillator_module.h"
replace(p, "      Value* on_;", "      Value* on_;\n      Value* rack_present_ = nullptr;")
replace(p, "        int val = distortion_type_->value();",
        """        // An absent slot cannot participate in FM/RM dependency cycles.
        if (rack_present_ && !rack_present_->value())
          return SynthOscillator::kNone;
        int val = distortion_type_->value();""")
p = "src/synthesis/modules/oscillator_module.cpp"
replace(p, '    on_ = createBaseControl(prefix_ + "_on");',
        '    on_ = createBaseControl(prefix_ + "_on");\n    rack_present_ = createBaseControl(prefix_ + "_rack_present");')
replace(p, "    bool on = on_->value();", "    bool on = on_->value() && rack_present_->value();")
replace(p, "    else if (*was_on_) {", "    else {")
# Voice filter removal has the same bypass/routing behavior as its power
# switch, but the previously saved bypass state is retained on re-add.
p = "src/synthesis/modules/filter_module.h"
replace(p, "      const Value* getOnValue() { return on_; }",
        """      const Value* getOnValue() { return on_; }
      const Value* getRackPresentValue() const { return rack_present_; }
      bool isOn() const {
        return (on_ == nullptr || on_->value() > 0.5f) &&
               (rack_present_ == nullptr || rack_present_->value() > 0.5f);
      }""")
replace(p, "      Value* on_;", "      Value* on_;\n      Value* rack_present_ = nullptr;")
p = "src/synthesis/modules/filter_module.cpp"
replace(p, '      on_ = createBaseControl(prefix_ + "_on");',
        '''      on_ = createBaseControl(prefix_ + "_on");
    if (prefix_ == "filter_1" || prefix_ == "filter_2")
      rack_present_ = createBaseControl(prefix_ + "_rack_present");''')
replace(p, "    bool on = on_ == nullptr || on_->value() > 0.5f;", "    bool on = isOn();")
p = "src/synthesis/modules/filters_module.h"
replace(p, "      const Value* getFilter2OnValue() const { return filter_2_->getOnValue(); }",
        """      const Value* getFilter2OnValue() const { return filter_2_->getOnValue(); }
      const Value* getFilter1RackPresent() const { return filter_1_->getRackPresentValue(); }
      const Value* getFilter2RackPresent() const { return filter_2_->getRackPresentValue(); }""")
p = "src/synthesis/modules/filters_module.cpp"
replace(p, "filter_1_->getOnValue()->value()", "filter_1_->isOn()")
replace(p, "filter_2_->getOnValue()->value()", "filter_2_->isOn()")
p = "src/synthesis/modules/producers_module.h"
replace(p, "      void setFilter2On(const Value* on) { filter2_on_ = on; }",
        """      void setFilter2On(const Value* on) { filter2_on_ = on; }
      void setFilter1RackPresent(const Value* present) { filter1_present_ = present; }
      void setFilter2RackPresent(const Value* present) { filter2_present_ = present; }""")
replace(p, "bool isFilter1On() { return filter1_on_ == nullptr || filter1_on_->value() != 0.0f; }",
        "bool isFilter1On() { return (filter1_on_ == nullptr || filter1_on_->value() != 0.0f) && (filter1_present_ == nullptr || filter1_present_->value() > 0.5f); }")
replace(p, "bool isFilter2On() { return filter2_on_ == nullptr || filter2_on_->value() != 0.0f; }",
        "bool isFilter2On() { return (filter2_on_ == nullptr || filter2_on_->value() != 0.0f) && (filter2_present_ == nullptr || filter2_present_->value() > 0.5f); }")
replace(p, "      const Value* filter2_on_;", "      const Value* filter2_on_;\n      const Value* filter1_present_ = nullptr;\n      const Value* filter2_present_ = nullptr;")
p = "src/synthesis/modules/synth_voice_handler.cpp"
replace(p, "    producers_->setFilter2On(filters_module_->getFilter2OnValue());",
        """    producers_->setFilter2On(filters_module_->getFilter2OnValue());
    producers_->setFilter1RackPresent(filters_module_->getFilter1RackPresent());
    producers_->setFilter2RackPresent(filters_module_->getFilter2RackPresent());""")
# Bounds-check and initialize missing wavetable slots when loading earlier states.
p = "src/common/load_save.cpp"
replace(p, "  for (const json& wavetable : wavetables) {\n    WavetableCreator* wavetable_creator",
        "  for (const json& wavetable : wavetables) {\n    if (i >= vital::kNumOscillators) break;\n    WavetableCreator* wavetable_creator")
replace(p, """    wavetable_creator->render();
    i++;
  }
}

void LoadSave::loadLfos""",
        """    wavetable_creator->render();
    i++;
  }
  for (; i < vital::kNumOscillators; ++i)
    synth->getWavetableCreator(i)->init();
}

void LoadSave::loadLfos""")
# Add actual OSC4 input toggles to both existing voice filters.
p = "src/interface/editor_sections/filter_section.h"
replace(p, "    std::unique_ptr<OpenGlToggleButton> osc3_input_;", "    std::unique_ptr<OpenGlToggleButton> osc3_input_;\n    std::unique_ptr<OpenGlToggleButton> osc4_input_;")
p = "src/interface/editor_sections/filter_section.cpp"
replace(p, "  osc3_input_->setLookAndFeel(TextLookAndFeel::instance());",
        """  osc3_input_->setLookAndFeel(TextLookAndFeel::instance());
  osc4_input_ = std::make_unique<OpenGlToggleButton>("OSC4");
  addAndMakeVisible(osc4_input_.get());
  addOpenGlComponent(osc4_input_->getGlComponent());
  osc4_input_->addListener(this);
  osc4_input_->setText("OSC4");
  osc4_input_->setLookAndFeel(TextLookAndFeel::instance());""")
replace(p, "  sample_input_->setBounds(inputs_width - widget_margin - input_width, other_y, input_width, input_height);",
        "  osc4_input_->setBounds(inputs_width - widget_margin - input_width, other_y, input_width, input_height);")
replace(p, "  int filter_x = (inputs_width - input_width) / 2;\n  int filter_y = getHeight() - input_height - widget_margin;\n  filter_input_->setBounds(filter_x, filter_y, input_width, input_height);",
        """  int filter_y = getHeight() - input_height - widget_margin;
  sample_input_->setBounds(widget_margin, filter_y, input_width, input_height);
  filter_input_->setBounds(inputs_width - widget_margin - input_width, filter_y, input_width, input_height);""")
replace(p, "  else if (clicked_button == sample_input_.get()) {",
        """  else if (clicked_button == osc4_input_.get()) {
    for (Listener* listener : listeners_)
      listener->oscInputToggled(this, 3, clicked_button->getToggleState());
  }
  else if (clicked_button == sample_input_.get()) {""")
replace(p, "  else\n    osc3_input_->setToggleState(input, dontSendNotification);",
        """  else if (oscillator_index == 2)
    osc3_input_->setToggleState(input, dontSendNotification);
  else if (oscillator_index == 3)
    osc4_input_->setToggleState(input, dontSendNotification);""")
# Enable horizontal thumb rendering with the existing native GL scrollbar.
p = "src/interface/editor_components/open_gl_multi_quad.h"
replace(p, "OpenGlScrollBar() : ScrollBar(true)", "explicit OpenGlScrollBar(bool vertical = true) : ScrollBar(vertical)")
replace(p, "bar_.setRounding(getWidth() * 0.25f);", "bar_.setRounding(std::min(getWidth(), getHeight()) * 0.25f);")
replace(p, """      if (last_hover != hover_amount_) {
        if (shrink_left_)
          setQuadHorizontal(0, -1.0f, 1.0f + hover_amount_);
        else
          setQuadHorizontal(0, 0.0f - hover_amount_, 1.0f + hover_amount_);
      }

      Range<double> range = scroll_bar_->getCurrentRange();
      Range<double> total_range = scroll_bar_->getRangeLimit();
      float start_ratio = (range.getStart() - total_range.getStart()) / total_range.getLength();
      float end_ratio = (range.getEnd() - total_range.getStart()) / total_range.getLength();
      setQuadVertical(0, 1.0f - 2.0f * end_ratio, 2.0f * (end_ratio - start_ratio));""",
        """      Range<double> range = scroll_bar_->getCurrentRange();
      Range<double> total_range = scroll_bar_->getRangeLimit();
      if (total_range.getLength() <= 0.0) return;
      float start_ratio = (range.getStart() - total_range.getStart()) / total_range.getLength();
      float end_ratio = (range.getEnd() - total_range.getStart()) / total_range.getLength();
      if (scroll_bar_->isVertical()) {
        if (last_hover != hover_amount_) {
          if (shrink_left_)
            setQuadHorizontal(0, -1.0f, 1.0f + hover_amount_);
          else
            setQuadHorizontal(0, 0.0f - hover_amount_, 1.0f + hover_amount_);
        }
        setQuadVertical(0, 1.0f - 2.0f * end_ratio, 2.0f * (end_ratio - start_ratio));
      }
      else {
        setQuadHorizontal(0, -1.0f + 2.0f * start_ratio, 2.0f * (end_ratio - start_ratio));
        setQuadVertical(0, -1.0f, 1.0f + hover_amount_);
      }""")
replace(p, """    void mouseUp(const MouseEvent& e) override {
      ScrollBar::mouseDown(e);""",
        """    void mouseUp(const MouseEvent& e) override {
      ScrollBar::mouseUp(e);""")
# Two independent viewports; keep logical SynthSection registration so all
# controls, modulation destinations and resources retain stable ownership.
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, "public SampleSection::Listener, public FilterSection::Listener {",
        """public SampleSection::Listener, public FilterSection::Listener,
                           public ScrollBar::Listener {
  class RackViewport : public Viewport {
    public:
      std::function<void()> onScroll;
      void visibleAreaChanged(const Rectangle<int>& area) override {
        Viewport::visibleAreaChanged(area);
        if (onScroll) onScroll();
      }
  };""")
replace(p, "    void paintBackground(Graphics& g) override;",
        """    void paintBackground(Graphics& g) override;
    void paintChildrenShadows(Graphics& g) override { }
    void paintBackgroundShadow(Graphics&) override { }
    void buttonClicked(Button* button) override;
    void setAllValues(vital::control_map& controls) override;
    void updateRackVisibility();
    void restoreModule(SynthSection* section);
    void scrollBarMoved(ScrollBar* bar, double position) override;
    void rackScrolled();""")
replace(p, "  private:\n    std::unique_ptr<FilterSection>",
        """  private:
    Component generator_content_, filter_content_;
    RackViewport generator_viewport_, filter_viewport_;
    std::unique_ptr<OpenGlScrollBar> generator_scroll_, filter_scroll_;
    std::unique_ptr<OpenGlToggleButton> oscillator_presence_[vital::kNumOscillators];
    std::unique_ptr<OpenGlToggleButton> filter_presence_[2];
    bool laying_out_ = false;
    std::unique_ptr<FilterSection>""")
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '#include "sample_section.h"',
        '#include "sample_section.h"\n#include "full_interface.h"\n#include "text_look_and_feel.h"')
replace(p, 'SynthSection("synthesis") {',
        '''SynthSection("synthesis") {
  addAndMakeVisible(generator_viewport_);
  addAndMakeVisible(filter_viewport_);
  generator_viewport_.setViewedComponent(&generator_content_, false);
  filter_viewport_.setViewedComponent(&filter_content_, false);
  generator_viewport_.setScrollBarsShown(false, false, true, false);
  filter_viewport_.setScrollBarsShown(false, false, false, true);
  generator_viewport_.onScroll = filter_viewport_.onScroll = [this] { rackScrolled(); };
  generator_scroll_ = std::make_unique<OpenGlScrollBar>();
  filter_scroll_ = std::make_unique<OpenGlScrollBar>(false);
  for (auto* bar : {generator_scroll_.get(), filter_scroll_.get()}) {
    addAndMakeVisible(bar);
    addOpenGlComponent(bar->getGlComponent());
    bar->addListener(this);
  }
  generator_scroll_->setShrinkLeft(true);''')
for obj,content in [("filter_section_2_","filter_content_"),("filter_section_1_","filter_content_"),
                    ("oscillators_[i]","generator_content_"),("sample_section_","generator_content_")]:
    indent = "    " if "[i]" in obj else "  "
    replace(p, f"addSubSection({obj}.get());", f"addSubSection({obj}.get(), false);\n{indent}{content}.addAndMakeVisible({obj}.get());")
replace(p, "  setOpaque(false);",
        """  for (int i = 0; i < vital::kNumOscillators; ++i) {
    oscillator_presence_[i] = std::make_unique<OpenGlToggleButton>("osc_" + String(i + 1) + "_rack_present");
    addButton(oscillator_presence_[i].get());
    generator_content_.addAndMakeVisible(oscillator_presence_[i].get());
    oscillator_presence_[i]->setLookAndFeel(TextLookAndFeel::instance());
    oscillator_presence_[i]->setToggleState(i < 3, dontSendNotification);
  }
  for (int i = 0; i < 2; ++i) {
    filter_presence_[i] = std::make_unique<OpenGlToggleButton>("filter_" + String(i + 1) + "_rack_present");
    addButton(filter_presence_[i].get());
    filter_content_.addAndMakeVisible(filter_presence_[i].get());
    filter_presence_[i]->setLookAndFeel(TextLookAndFeel::instance());
    filter_presence_[i]->setToggleState(true, dontSendNotification);
  }
  setOpaque(false);""")
replace(p, "SynthesisInterface::~SynthesisInterface() { }",
        """SynthesisInterface::~SynthesisInterface() {
  generator_viewport_.onScroll = {};
  filter_viewport_.onScroll = {};
  generator_scroll_->removeListener(this);
  filter_scroll_->removeListener(this);
  generator_viewport_.setViewedComponent(nullptr, false);
  filter_viewport_.setViewedComponent(nullptr, false);
}

void SynthesisInterface::scrollBarMoved(ScrollBar* bar, double position) {
  if (bar == generator_scroll_.get()) generator_viewport_.setViewPosition(0, (int)position);
  else if (bar == filter_scroll_.get()) filter_viewport_.setViewPosition((int)position, 0);
}

void SynthesisInterface::rackScrolled() {
  if (laying_out_ || !generator_scroll_ || !filter_scroll_) return;
  generator_scroll_->setCurrentRange(generator_viewport_.getViewPositionY(), generator_viewport_.getHeight(), dontSendNotification);
  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(), filter_viewport_.getWidth(), dontSendNotification);
  repaintBackground();
  if (auto* parent = findParentComponentOfClass<FullInterface>())
    parent->modulationRackScrolled();
}

void SynthesisInterface::buttonClicked(Button* button) {
  SynthSection::buttonClicked(button);
  if (button->getName().endsWith("_rack_present")) updateRackVisibility();
}

void SynthesisInterface::setAllValues(vital::control_map& controls) {
  SynthSection::setAllValues(controls);
  updateRackVisibility();
}

void SynthesisInterface::updateRackVisibility() {
  if (getWidth() <= 0 || getHeight() <= 0 || laying_out_) return;
  resized();
  rackScrolled();
}

void SynthesisInterface::restoreModule(SynthSection* section) {
  if (section == filter_section_1_.get() || section == filter_section_2_.get())
    filter_content_.addAndMakeVisible(section);
  else
    generator_content_.addAndMakeVisible(section);
  section->setParent(this);
  resized();
}""")
body(p, "void SynthesisInterface::paintBackground(Graphics& g)", '''
  g.fillAll(findColour(Skin::kBackground, true));
  g.saveState();
  g.reduceClipRegion(generator_viewport_.getBounds());
  for (auto& editor : oscillators_)
    if (editor->isVisible() && generator_content_.isParentOf(editor.get())) {
      paintChildShadow(g, editor.get());
      paintChildBackground(g, editor.get());
    }
  paintChildShadow(g, sample_section_.get());
  paintChildBackground(g, sample_section_.get());
  g.restoreState();
  g.saveState();
  g.reduceClipRegion(filter_viewport_.getBounds());
  for (auto* editor : {filter_section_1_.get(), filter_section_2_.get()})
    if (editor->isVisible() && filter_content_.isParentOf(editor)) {
      paintChildShadow(g, editor);
      paintChildBackground(g, editor);
    }
  g.restoreState();
  paintOpenGlChildrenBackgrounds(g);
''')
body(p, "void SynthesisInterface::resized()", '''
  if (getWidth() <= 0 || getHeight() <= 0) return;
  laying_out_ = true;
  int padding = std::max(1, (int)getPadding());
  int knob = std::max(1, (int)getKnobSectionHeight());
  int heading = std::max(16, (int)findValue(Skin::kTextButtonHeight));
  int scroll = std::max(8, (int)findValue(Skin::kLargePadding));
  int generator_width = std::max(1, getWidth() - scroll);
  int card_height = 2 * knob - (int)oscillators_[0]->findValue(Skin::kWidgetMargin);
  int lower_height = std::max(2 * knob + heading + scroll + padding, getHeight() * 32 / 100);
  int filter_y = std::max(knob + padding, getHeight() - lower_height);
  int generator_height = std::max(1, filter_y - padding);
  int filter_height = std::max(1, getHeight() - filter_y - scroll);

  auto old_generator = generator_viewport_.getViewPositionY();
  auto old_filter = filter_viewport_.getViewPositionX();
  generator_viewport_.setBounds(0, 0, generator_width, generator_height);
  filter_viewport_.setBounds(0, filter_y, getWidth(), filter_height);

  int y = 0;
  int button_width = generator_width / vital::kNumOscillators;
  for (int i = 0; i < vital::kNumOscillators; ++i) {
    auto* presence = oscillator_presence_[i].get();
    bool present = presence->getToggleState();
    presence->setText(String(present ? "- OSC " : "+ OSC ") + String(i + 1));
    auto* editor = oscillators_[i].get();
    if (editor->getParentComponent() != &generator_content_) continue;
    editor->setVisible(present);
    editor->setBounds(0, y, generator_width, card_height);
    editor->setScrollWheelEnabled(false);
    if (present) y += card_height + padding;
  }
  sample_section_->setBounds(0, y, generator_width, knob);
  sample_section_->setScrollWheelEnabled(false);
  y += knob + padding;
  int action_x = 0;
  for (bool occupied : {true, false}) {
    for (int i = 0; i < vital::kNumOscillators; ++i) {
      auto* presence = oscillator_presence_[i].get();
      if (presence->getToggleState() == occupied) {
        presence->setBounds(action_x, y, std::max(1, button_width - padding), heading);
        action_x += button_width;
      }
    }
  }
  y += heading + padding;
  int total_generator = std::max(generator_height, y);
  generator_content_.setSize(generator_width, total_generator);

  int x = 0;
  int filter_width = std::max((getWidth() - padding) / 2, knob * 5);
  int filter_card_height = std::max(1, filter_height - heading - padding);
  for (int i = 0; i < 2; ++i) {
    auto* presence = filter_presence_[i].get();
    bool present = presence->getToggleState();
    presence->setText(String(present ? "- FILTER " : "+ FILTER ") + String(i + 1));
    auto* editor = i == 0 ? filter_section_1_.get() : filter_section_2_.get();
    if (editor->getParentComponent() != &filter_content_) continue;
    editor->setVisible(present);
    editor->setBounds(x, 0, filter_width, filter_card_height);
    editor->setScrollWheelEnabled(false);
    if (present) {
      presence->setBounds(x, filter_card_height + padding, filter_width, heading);
      x += filter_width + padding;
    }
  }
  for (int i = 0; i < 2; ++i) {
    auto* presence = filter_presence_[i].get();
    if (!presence->getToggleState()) {
      int add_width = std::max(heading * 3, filter_width / 3);
      presence->setBounds(x, std::max(0, (filter_card_height - heading) / 2), add_width, heading);
      x += add_width + padding;
    }
  }
  int total_filter = std::max(getWidth(), x - padding);
  filter_content_.setSize(total_filter, filter_height);

  generator_scroll_->setBounds(generator_width + 1, 0, scroll - 2, generator_height);
  filter_scroll_->setBounds(0, filter_y + filter_height + 1, getWidth(), scroll - 2);
  generator_scroll_->setColor(findColour(Skin::kLightenScreen, true));
  filter_scroll_->setColor(findColour(Skin::kLightenScreen, true));
  generator_scroll_->setRangeLimits(0, total_generator, dontSendNotification);
  filter_scroll_->setRangeLimits(0, total_filter, dontSendNotification);
  generator_viewport_.setViewPosition(0, old_generator);
  filter_viewport_.setViewPosition(old_filter, 0);
  generator_scroll_->setCurrentRange(generator_viewport_.getViewPositionY(), generator_height, dontSendNotification);
  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(), getWidth(), dontSendNotification);
  laying_out_ = false;
  SynthSection::resized();
''')
# Route child repaint requests through the clipped rack. When leaving native
# zoom, restore the real module into its viewport rather than orphaning it.
p = "src/interface/editor_sections/full_interface.h"
replace(p, "    void setAllValues(vital::control_map& controls) override;",
        """    void setAllValues(vital::control_map& controls) override;
    void setValue(const std::string& name, vital::mono_float value, NotificationType notification) override;""")
p = "src/interface/editor_sections/full_interface.cpp"
replace(p, "if (child->getParentComponent() == synthesis_interface_.get()) {",
        "if (synthesis_interface_ && (child == synthesis_interface_.get() || synthesis_interface_->isParentOf(child))) {")
replace(p, "void FullInterface::repaintOpenGlBackground(OpenGlComponent* component) {",
        """void FullInterface::repaintOpenGlBackground(OpenGlComponent* component) {
  if (synthesis_interface_ && synthesis_interface_->isParentOf(component)) {
    repaintSynthesisSection();
    return;
  }""")
replace(p, "void FullInterface::setAllValues(vital::control_map& controls) {",
        """void FullInterface::setValue(const std::string& name, vital::mono_float value, NotificationType notification) {
  SynthSection::setValue(name, value, notification);
  if (synthesis_interface_ && String(name).endsWith("_rack_present"))
    synthesis_interface_->updateRackVisibility();
}

void FullInterface::setAllValues(vital::control_map& controls) {""")
replace(p, """  full_screen_section_ = full_screen;

  if (full_screen_section_)""",
        """  if (full_screen_section_ && full_screen_section_ != full_screen && synthesis_interface_) {
    removeSubSection(full_screen_section_);
    synthesis_interface_->restoreModule(full_screen_section_);
  }
  full_screen_section_ = full_screen;

  if (full_screen_section_)""")
# Advanced page stays usable with the extra oscillator by scrolling its own
# fixed-height panels while the voice/output settings remain at the bottom.
p = "src/interface/editor_sections/master_controls_interface.h"
replace(p, "class MasterControlsInterface  : public SynthSection {",
        """class MasterControlsInterface : public SynthSection, public ScrollBar::Listener {
  class AdvancedViewport : public Viewport {
    public:
      std::function<void()> onScroll;
      void visibleAreaChanged(const Rectangle<int>& area) override {
        Viewport::visibleAreaChanged(area);
        if (onScroll) onScroll();
      }
  };""")
replace(p, "    void setOscillatorBounds(int index, Rectangle<int> bounds) { oscillator_advanceds_[index]->setBounds(bounds); }",
        """    void setOscillatorBounds(int, Rectangle<int>) { }
    void scrollBarMoved(ScrollBar*, double position) override;
    void advancedScrolled();
    void paintChildrenShadows(Graphics&) override { }""")
replace(p, "  private:\n    std::unique_ptr<OscillatorAdvancedSection>",
        """  private:
    Component advanced_content_;
    AdvancedViewport advanced_viewport_;
    std::unique_ptr<OpenGlScrollBar> advanced_scroll_;
    bool laying_out_ = false;
    std::unique_ptr<OscillatorAdvancedSection>""")
p = "src/interface/editor_sections/master_controls_interface.cpp"
replace(p, 'SynthSection("master_controls") {',
        '''SynthSection("master_controls") {
  addAndMakeVisible(advanced_viewport_);
  advanced_viewport_.setViewedComponent(&advanced_content_, false);
  advanced_viewport_.setScrollBarsShown(false, false, true, false);
  advanced_viewport_.onScroll = [this] { advancedScrolled(); };
  advanced_scroll_ = std::make_unique<OpenGlScrollBar>();
  advanced_scroll_->setShrinkLeft(true);
  addAndMakeVisible(advanced_scroll_.get());
  addOpenGlComponent(advanced_scroll_->getGlComponent());
  advanced_scroll_->addListener(this);''')
replace(p, "      addSubSection(oscillator_advanceds_[i].get());",
        "      addSubSection(oscillator_advanceds_[i].get(), false);\n      advanced_content_.addAndMakeVisible(oscillator_advanceds_[i].get());")
replace(p, "MasterControlsInterface::~MasterControlsInterface() { }",
        """MasterControlsInterface::~MasterControlsInterface() {
  advanced_viewport_.onScroll = {};
  advanced_scroll_->removeListener(this);
  advanced_viewport_.setViewedComponent(nullptr, false);
}
void MasterControlsInterface::scrollBarMoved(ScrollBar*, double position) {
  advanced_viewport_.setViewPosition(0, (int)position);
}
void MasterControlsInterface::advancedScrolled() {
  if (laying_out_ || !advanced_scroll_) return;
  advanced_scroll_->setCurrentRange(advanced_viewport_.getViewPositionY(), advanced_viewport_.getHeight(), dontSendNotification);
  repaintBackground();
  if (auto* parent = findParentComponentOfClass<FullInterface>())
    parent->modulationRackScrolled();
}""")
body(p, "void MasterControlsInterface::paintBackground(Graphics& g)", '''
  g.fillAll(findColour(Skin::kBackground, true));
  g.saveState();
  g.reduceClipRegion(advanced_viewport_.getBounds());
  for (auto& editor : oscillator_advanceds_)
    if (editor) { paintChildShadow(g, editor.get()); paintChildBackground(g, editor.get()); }
  g.restoreState();
  for (auto* editor : {static_cast<SynthSection*>(voice_settings_.get()),
      static_cast<SynthSection*>(oversample_settings_.get()),
      static_cast<SynthSection*>(display_settings_.get()),
      static_cast<SynthSection*>(output_displays_.get())}) {
    paintChildShadow(g, editor);
    paintChildBackground(g, editor);
  }
  paintOpenGlChildrenBackgrounds(g);
''')
replace(p, """  int settings_top = padding;
  if (oscillator_advanceds_[vital::kNumOscillators - 1])
    settings_top = oscillator_advanceds_[vital::kNumOscillators - 1]->getBottom() + large_padding;""",
        """  if (getWidth() <= 0 || getHeight() <= 0) return;
  laying_out_ = true;
  int settings_top = padding;
  if (oscillator_advanceds_[0]) {
    int knob = std::max(1, (int)getKnobSectionHeight());
    int scroll = std::max(8, large_padding);
    int width = std::max(1, getWidth() - scroll);
    int height = std::max(1, getHeight() - 3 * knob - large_padding);
    int offset = advanced_viewport_.getViewPositionY();
    advanced_viewport_.setBounds(0, 0, width, height);
    int y = 0;
    for (auto& editor : oscillator_advanceds_) {
      editor->setBounds(0, y, width, 2 * knob);
      editor->setScrollWheelEnabled(false);
      y += 2 * knob + padding;
    }
    int content_height = std::max(height, y - padding);
    advanced_content_.setSize(width, content_height);
    advanced_scroll_->setBounds(width + 1, 0, scroll - 2, height);
    advanced_scroll_->setColor(findColour(Skin::kLightenScreen, true));
    advanced_scroll_->setRangeLimits(0, content_height, dontSendNotification);
    advanced_viewport_.setViewPosition(0, offset);
    advanced_scroll_->setCurrentRange(advanced_viewport_.getViewPositionY(), height, dontSendNotification);
    settings_top = height + large_padding;
  }
  else {
    advanced_viewport_.setVisible(false);
    advanced_scroll_->setVisible(false);
  }
  laying_out_ = false;""")
# Redirect repaint for advanced viewport descendants.
p = "src/interface/editor_sections/full_interface.cpp"
replace(p, "  if (modulation_interface_ && modulation_interface_->isParentOf(child))",
        """  if (master_controls_interface_ && master_controls_interface_->isParentOf(child))
    child = master_controls_interface_.get();
  if (modulation_interface_ && modulation_interface_->isParentOf(child))""")
replace(p, "  if (modulation_interface_ && modulation_interface_->isParentOf(component)) {",
        """  if (master_controls_interface_ && master_controls_interface_->isParentOf(component)) {
    repaintChildBackground(master_controls_interface_.get());
    return;
  }
  if (modulation_interface_ && modulation_interface_->isParentOf(component)) {""")
# Expose the additional real oscillator in the modulation matrix destination menu.
p = "src/interface/editor_sections/modulation_matrix.cpp"
replace(p, '    { "osc_3_", "Oscillator 3", true },',
        '    { "osc_3_", "Oscillator 3", true },\n    { "osc_4_", "Oscillator 4", true },')

# Rack footer: explicitly reveal existing modulation slots, without changing DSP.
p = "src/interface/editor_components/modulation_tab_selector.h"
replace(p, "    int getNumModulationsToShow();\n", "")
replace(p, "    void setMinModulationsShown(int num)", "    int getNumModulationsToShow();\n    void setMinModulationsShown(int num)")
p = "src/interface/editor_components/modulation_tab_selector.cpp"
replace(p, "float cell_height = float(getHeight() + 1) / num_to_show;", "float cell_height = float(getHeight()) / num_to_show;")
p = "src/interface/editor_sections/modulation_interface.h"
replace(p, "    Component rack_;", '''    void addModulator(int group);
    int shown_counts_[3] = {0, 0, 0};
    std::unique_ptr<OpenGlToggleButton> add_modulator_[3];
    Component rack_;''')
p = "src/interface/editor_sections/modulation_interface.cpp"
replace(p, '#include "full_interface.h"', '#include "full_interface.h"\n#include "text_look_and_feel.h"')
replace(p, '  random_tab_selector_->drawBorders(true);', '''  random_tab_selector_->drawBorders(true);
  const char* add_names[] = {"+ ENV", "+ LFO", "+ RAND"};
  for (int i = 0; i < 3; ++i) {
    add_modulator_[i] = std::make_unique<OpenGlToggleButton>(add_names[i]);
    auto* button = add_modulator_[i].get();
    button->setLookAndFeel(TextLookAndFeel::instance());
    button->setText(add_names[i]);
    button->setClickingTogglesState(false);
    rack_.addAndMakeVisible(button);
    addOpenGlComponent(button->getGlComponent());
    button->onClick = [this, i] { addModulator(i); };
  }''')
replace(p, "  int envelope_height = std::max(2 * knob_height, rack_height * 34 / 100);\n  int lfo_height = std::max(3 * knob_height, rack_height * 43 / 100);\n  int random_height = std::max(2 * knob_height, rack_height * 35 / 100);", '''  int tab_height = std::max(1, (std::max(3 * knob_height, rack_height * 43 / 100) + 2) / 4);
  shown_counts_[0] = envelope_tab_selector_->getNumModulationsToShow();
  shown_counts_[1] = lfo_tab_selector_->getNumModulationsToShow();
  shown_counts_[2] = random_tab_selector_->getNumModulationsToShow();
  int envelope_height = shown_counts_[0] * tab_height;
  int lfo_height = shown_counts_[1] * tab_height;
  int random_height = shown_counts_[2] * tab_height;''')
replace(p, "  int content_height = random_y + random_height;", '''  int footer_y = random_y + random_height + padding;
  int footer_height = std::max(16, (int)findValue(Skin::kTextButtonHeight));
  int content_height = footer_y + footer_height + padding;''')
replace(p, "  rack_.setSize(rack_width, content_height);", '''  rack_.setSize(rack_width, content_height);
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  const char* add_names[] = {"+ ENV", "+ LFO", "+ RAND"};
  const char* full_names[] = {"ENV FULL", "LFO FULL", "RAND FULL"};
  int footer_width = rack_width / 3;
  for (int i = 0; i < 3; ++i) {
    bool available = shown_counts_[i] < capacities[i];
    add_modulator_[i]->setEnabled(available);
    add_modulator_[i]->setText(available ? add_names[i] : full_names[i]);
    add_modulator_[i]->setBounds(i * footer_width, footer_y,
                                std::max(1, footer_width - padding), footer_height);
  }''')
replace(p, "void ModulationInterface::checkNumShown() {", '''void ModulationInterface::addModulator(int group) {
  ModulationTabSelector* selectors[] = {envelope_tab_selector_.get(), lfo_tab_selector_.get(),
                                        random_tab_selector_.get()};
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  auto* selector = selectors[group];
  int shown = selector->getNumModulationsToShow();
  if (shown >= capacities[group]) return;
  selector->setMinModulationsShown(shown + 1);
  resized();
  selector->checkNumShown(false);
  selector->modulationClicked(selector->getButton(shown));
  rack_viewport_.setViewPosition(0, selector->getY());
  rackScrolled(rack_viewport_.getViewPositionY());
}

void ModulationInterface::checkNumShown() {
  if (!laying_out_ && getWidth() > 0 && getHeight() > 0 &&
      (shown_counts_[0] != envelope_tab_selector_->getNumModulationsToShow() ||
       shown_counts_[1] != lfo_tab_selector_->getNumModulationsToShow() ||
       shown_counts_[2] != random_tab_selector_->getNumModulationsToShow())) {
    resized();
    rackScrolled(rack_viewport_.getViewPositionY());
  }''')

# Independent, mixed-type modulation source sidebar.
p = "src/interface/editor_components/modulation_tab_selector.h"
replace(p, "    int getNumModulationsToShow();", '''    int getNumModulationsToShow();
    void setExternalLayout(bool external) { external_layout_ = external; }''')
replace(p, "    bool vertical_;", "    bool external_layout_ = false;\n    bool vertical_;")
p = "src/interface/editor_components/modulation_tab_selector.cpp"
replace(p, "void ModulationTabSelector::checkNumShown(bool should_repaint) {\n  int num_to_show", '''void ModulationTabSelector::checkNumShown(bool should_repaint) {
  if (external_layout_) return;
  int num_to_show''')
p = "src/interface/editor_components/modulation_button.h"
replace(p, "    void disconnectIndex(int index);", '''    void disconnectIndex(int index);
    std::function<void(int)> onReorder;''')
p = "src/interface/editor_components/modulation_button.cpp"
replace(p, "    if (connections.empty())\n      return;", "    if (connections.empty() && !onReorder)\n      return;")
replace(p, "    PopupItems options;\n    std::string disconnect", '''    PopupItems options;
    if (onReorder) {
      options.addItem(100000, "Move up");
      options.addItem(100001, "Move down");
    }
    std::string disconnect''')
replace(p, "parent->showPopupSelector(this, e.getPosition(), options, [=](int selection) { disconnectIndex(selection); });", '''parent->showPopupSelector(this, e.getPosition(), options, [=](int selection) {
      if (onReorder && (selection == 100000 || selection == 100001))
        onReorder(selection == 100000 ? -1 : 1);
      else
        disconnectIndex(selection);
    });''')
replace(p, "void ModulationButton::mouseWheelMove(const MouseEvent& e, const MouseWheelDetails& wheel) {", '''void ModulationButton::mouseWheelMove(const MouseEvent& e, const MouseWheelDetails& wheel) {
  if (onReorder && !e.mods.isAnyMouseButtonDown()) {
    if (auto* viewport = findParentComponentOfClass<Viewport>()) {
      int delta = (int)std::round(wheel.deltaY * getHeight() * 3);
      if (delta == 0 && wheel.deltaY != 0.0f) delta = wheel.deltaY > 0.0f ? 1 : -1;
      viewport->setViewPosition(0, viewport->getViewPositionY() - delta);
      return;
    }
  }''')
p = "src/interface/editor_sections/modulation_interface.h"
replace(p, "    void addModulator(int group);", '''    void addModulator(int group);
    void layoutSourceTabs();
    void moveSourceTab(ModulationButton* button, int direction);
    void sourceListScrolled(int position);
    Component source_content_;
    RackViewport source_viewport_;
    std::unique_ptr<OpenGlScrollBar> source_scroll_;
    std::vector<ModulationButton*> source_order_;
    int source_tab_height_ = 1;
    int source_footer_height_ = 1;''')
p = "src/interface/editor_sections/modulation_interface.cpp"
replace(p, "  addAndMakeVisible(rack_viewport_);", '''  addAndMakeVisible(source_viewport_);
  source_viewport_.setViewedComponent(&source_content_, false);
  source_viewport_.setScrollBarsShown(false, false, true, false);
  source_viewport_.onScroll = [this](int position) { sourceListScrolled(position); };
  source_scroll_ = std::make_unique<OpenGlScrollBar>();
  source_scroll_->setShrinkLeft(true);
  addAndMakeVisible(source_scroll_.get());
  addOpenGlComponent(source_scroll_->getGlComponent());
  source_scroll_->addListener(this);
  addAndMakeVisible(rack_viewport_);''')
for name,capacity in [("envelope","kNumEnvelopes"),("lfo","kNumLfos"),("random","kNumRandomLfos")]:
    obj = name + "_tab_selector_"
    replace(p, f"  rack_.addAndMakeVisible({obj}.get());", f'''  addAndMakeVisible({obj}.get());
  {obj}->setExternalLayout(true);
  for (int i = 0; i < vital::{capacity}; ++i) {{
    auto* button = {obj}->getButton(i);
    source_content_.addAndMakeVisible(button);
    button->onReorder = [this, button](int direction) {{ moveSourceTab(button, direction); }};
    button->setVisible(false);
  }}''')
    replace(p, f"  {obj}->connectRight(true);", f"  {obj}->connectRight(false);")
replace(p, "    rack_.addAndMakeVisible(button);", "    source_content_.addAndMakeVisible(button);")
replace(p, "  rack_viewport_.onScroll = {};", '''  source_viewport_.onScroll = {};
  source_scroll_->removeListener(this);
  source_viewport_.setViewedComponent(nullptr, false);
  rack_viewport_.onScroll = {};''')
replace(p, "void ModulationInterface::scrollBarMoved(ScrollBar*, double position) {\n  rack_viewport_.setViewPosition(0, (int)position);", '''void ModulationInterface::scrollBarMoved(ScrollBar* bar, double position) {
  if (bar == source_scroll_.get()) source_viewport_.setViewPosition(0, (int)position);
  else rack_viewport_.setViewPosition(0, (int)position);''')
replace(p, "void ModulationInterface::rackScrolled(int position) {", '''void ModulationInterface::sourceListScrolled(int position) {
  if (laying_out_ || !source_scroll_) return;
  source_scroll_->setCurrentRange(position, source_viewport_.getHeight(), dontSendNotification);
  repaintBackground();
  if (auto* parent = findParentComponentOfClass<FullInterface>())
    parent->modulationRackScrolled();
}

void ModulationInterface::rackScrolled(int position) {''')
body(p, "void ModulationInterface::paintBackground(Graphics& g)", '''
  g.fillAll(findColour(Skin::kBackground, true));
  paintBackgroundShadow(g);
  g.saveState();
  g.reduceClipRegion(rack_viewport_.getBounds());
  auto paintEditor = [&](SynthSection* editor) {
    if (!editor->isVisible()) return;
    auto bounds = getLocalArea(editor, editor->getLocalBounds());
    paintBody(g, bounds);
    paintChildBackground(g, editor);
    paintBorder(g, bounds);
  };
  for (auto& editor : envelopes_) paintEditor(editor.get());
  for (auto& editor : lfos_) paintEditor(editor.get());
  for (auto& editor : random_lfos_) paintEditor(editor.get());
  g.restoreState();
  g.saveState();
  g.reduceClipRegion(source_viewport_.getBounds());
  for (auto* button : source_order_)
    if (button->isVisible()) paintOpenGlBackground(g, button);
  g.restoreState();
  paintChildBackground(g, keyboard_modulations_top_.get());
  paintChildBackground(g, keyboard_modulations_bottom_.get());
''')
body(p, "void ModulationInterface::paintBackgroundShadow(Graphics& g)", '''
  g.saveState();
  g.reduceClipRegion(rack_viewport_.getBounds());
  paintTabShadow(g, getLocalArea(envelopes_[0].get(), envelopes_[0]->getLocalBounds()));
  paintTabShadow(g, getLocalArea(lfos_[0].get(), lfos_[0]->getLocalBounds()));
  paintTabShadow(g, getLocalArea(random_lfos_[0].get(), random_lfos_[0]->getLocalBounds()));
  g.restoreState();
  paintTabShadow(g, source_viewport_.getBounds());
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
  int mod_width = (int)findValue(Skin::kModulationButtonWidth);
  int rack_x = mod_width + scroll_width + padding;
  int rack_width = std::max(1, getWidth() - rack_x - scroll_width);
  int knob_height = (int)getKnobSectionHeight();
  source_tab_height_ = std::max(1, (std::max(3 * knob_height, rack_height * 43 / 100) + 2) / 4);
  source_footer_height_ = std::max(16, (int)findValue(Skin::kTextButtonHeight));
  int envelope_height = 3 * source_tab_height_;
  int lfo_height = 4 * source_tab_height_;
  int random_height = 2 * source_tab_height_;
  int lfo_y = envelope_height + padding;
  int random_y = lfo_y + lfo_height + padding;
  int content_height = random_y + random_height;
  int position = rack_viewport_.getViewPositionY();

  source_viewport_.setBounds(0, 0, mod_width, rack_height);
  source_scroll_->setBounds(mod_width + 1, 0, scroll_width - 2, rack_height);
  source_scroll_->setColor(findColour(Skin::kLightenScreen, true));
  layoutSourceTabs();

  rack_viewport_.setBounds(rack_x, 0, rack_width, rack_height);
  rack_.setSize(rack_width, content_height);
  for (auto& editor : envelopes_) editor->setBounds(0, 0, rack_width, envelope_height);
  for (auto& editor : lfos_) editor->setBounds(0, lfo_y, rack_width, lfo_height);
  for (auto& editor : random_lfos_) editor->setBounds(0, random_y, rack_width, random_height);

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
  rack_scroll_bar_->setBounds(rack_x + rack_width + 1, 0, scroll_width - 2, rack_height);
  rack_scroll_bar_->setColor(findColour(Skin::kLightenScreen, true));
  rack_scroll_bar_->setRangeLimits(0.0, content_height, dontSendNotification);
  rack_viewport_.setViewPosition(0, position);
  rack_scroll_bar_->setCurrentRange(rack_viewport_.getViewPositionY(), rack_height, dontSendNotification);
  laying_out_ = false;
  SynthSection::resized();
''')
replace(p, "void ModulationInterface::reset() {", '''void ModulationInterface::reset() {
  envelope_tab_selector_->setMinModulationsShown(kMinEnvelopeModulationsToShow);
  lfo_tab_selector_->setMinModulationsShown(kMinLfoModulationsToShow);
  random_tab_selector_->setMinModulationsShown(kMinRandomModulationsToShow);
  source_order_.clear();
  resized();
  source_viewport_.setViewPosition(0, 0);
  rack_viewport_.setViewPosition(0, 0);''')
# Preserve old reset of source selection, then restore scroll.
replace(p, "  keyboard_modulations_bottom_->reset();", '''  keyboard_modulations_bottom_->reset();
  rack_viewport_.setViewPosition(0, 0);
  source_viewport_.setViewPosition(0, 0);
  sourceListScrolled(0);''')
body(p, "void ModulationInterface::addModulator(int group)", '''
  ModulationTabSelector* selectors[] = {envelope_tab_selector_.get(), lfo_tab_selector_.get(),
                                        random_tab_selector_.get()};
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  auto* selector = selectors[group];
  int shown = selector->getNumModulationsToShow();
  if (shown >= capacities[group]) return;
  selector->setMinModulationsShown(shown + 1);
  resized();
  selector->modulationClicked(selector->getButton(shown));
  sourceListScrolled(source_viewport_.getViewPositionY());
''')
replace(p, "void ModulationInterface::checkNumShown() {", '''void ModulationInterface::layoutSourceTabs() {
  ModulationTabSelector* selectors[] = {envelope_tab_selector_.get(), lfo_tab_selector_.get(),
                                        random_tab_selector_.get()};
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  const char* add_names[] = {"+ ENV", "+ LFO", "+ RAND"};
  const char* full_names[] = {"ENV FULL", "LFO FULL", "RAND FULL"};
  std::vector<ModulationButton*> active;
  for (int g = 0; g < 3; ++g) {
    shown_counts_[g] = selectors[g]->getNumModulationsToShow();
    for (int i = 0; i < capacities[g]; ++i) {
      auto* button = selectors[g]->getButton(i);
      bool visible = i < shown_counts_[g];
      button->setVisible(visible);
      if (visible) active.push_back(button);
    }
  }
  source_order_.erase(std::remove_if(source_order_.begin(), source_order_.end(),
       [&](ModulationButton* button) { return std::find(active.begin(), active.end(), button) == active.end(); }),
       source_order_.end());
  for (auto* button : active)
    if (std::find(source_order_.begin(), source_order_.end(), button) == source_order_.end())
      source_order_.push_back(button);
  int y = 0;
  int width = source_viewport_.getWidth();
  int position = source_viewport_.getViewPositionY();
  for (auto* button : source_order_) {
    button->setBounds(0, y, width, std::max(1, source_tab_height_ - 1));
    y += source_tab_height_;
  }
  for (int g = 0; g < 3; ++g) {
    bool available = shown_counts_[g] < capacities[g];
    add_modulator_[g]->setEnabled(available);
    add_modulator_[g]->setText(available ? add_names[g] : full_names[g]);
    add_modulator_[g]->setBounds(0, y, width, source_footer_height_);
    y += source_footer_height_ + 1;
  }
  source_content_.setSize(width, std::max(y, source_viewport_.getHeight()));
  source_scroll_->setRangeLimits(0, source_content_.getHeight(), dontSendNotification);
  source_viewport_.setViewPosition(0, position);
  source_scroll_->setCurrentRange(source_viewport_.getViewPositionY(), source_viewport_.getHeight(), dontSendNotification);
}

void ModulationInterface::moveSourceTab(ModulationButton* button, int direction) {
  auto it = std::find(source_order_.begin(), source_order_.end(), button);
  if (it == source_order_.end()) return;
  int index = static_cast<int>(it - source_order_.begin());
  int target = index + direction;
  if (target < 0 || target >= static_cast<int>(source_order_.size())) return;
  std::swap(source_order_[index], source_order_[target]);
  laying_out_ = true;
  layoutSourceTabs();
  laying_out_ = false;
  sourceListScrolled(source_viewport_.getViewPositionY());
}

void ModulationInterface::checkNumShown() {''')
# Scroll right editor column to selected family; do not grow editor with tab count.
replace(p, "    envelopes_[index]->reset();\n  }", '''    envelopes_[index]->reset();
    rack_viewport_.setViewPosition(0, envelopes_[index]->getY());
  }''')
replace(p, "    lfos_[index]->reset();\n  }", '''    lfos_[index]->reset();
    rack_viewport_.setViewPosition(0, lfos_[index]->getY());
  }''')
replace(p, "    random_lfos_[index]->reset();\n  }", '''    random_lfos_[index]->reset();
    rack_viewport_.setViewPosition(0, random_lfos_[index]->getY());
  }
  rackScrolled(rack_viewport_.getViewPositionY());''')

# Full modulator rack: one editor per explicitly revealed or used source.
# The left scroll area is a navigation/index list, not a family selector.
# Keep ENV1 in the DSP for normal amplitude shaping, but hide its untouched
# editor until requested, just like other modulators.
p = "src/interface/editor_components/modulation_tab_selector.cpp"
replace(p, """  modulation_buttons_[0]->select(selections_enabled_);

  if (getNumModulationsToShow()""", """  if (external_layout_) return;
  modulation_buttons_[0]->select(selections_enabled_);

  if (getNumModulationsToShow()""")
replace(p, "int ModulationTabSelector::getNumModulationsToShow() {", """int ModulationTabSelector::getNumModulationsToShow() {
  if (external_layout_) {
    int visible = 0;
    for (auto& button : modulation_buttons_)
      if (button->isVisible()) ++visible;
    return visible;
  }""")
p = "src/interface/editor_sections/modulation_interface.h"
replace(p, "class EnvelopeSection;", "class SynthBase;\nclass EnvelopeSection;")
replace(p, "    static constexpr int kMinEnvelopeModulationsToShow = 3;", "    static constexpr int kMinEnvelopeModulationsToShow = 0;")
replace(p, "    static constexpr int kMinLfoModulationsToShow = 4;", "    static constexpr int kMinLfoModulationsToShow = 0;")
replace(p, "    static constexpr int kMinRandomModulationsToShow = 2;", "    static constexpr int kMinRandomModulationsToShow = 0;")
replace(p, "    int shown_counts_[3] = {0, 0, 0};", """    SynthBase* synth_ = nullptr;
    int editor_heading_height_ = 1;
    SynthSection* editorForSource(ModulationButton* button);
    bool revealUsedSources(bool restore_controls);""")
p = "src/interface/editor_sections/modulation_interface.cpp"
replace(p, '#include "text_look_and_feel.h"', '#include "text_look_and_feel.h"\n#include "synth_parameters.h"\n#include "modulation_connection_processor.h"\n#include <cmath>')
replace(p, 'SynthSection("modulation") {', 'SynthSection("modulation") {\n  synth_ = synth_data->synth;')
for obj in ["envelopes_","lfos_","random_lfos_"]:
    replace(p, f"    {obj}[i]->setVisible(i == 0);", f"    {obj}[i]->setVisible(false);")
replace(p, '''    source_content_.addAndMakeVisible(button);
    addOpenGlComponent(button->getGlComponent());
    button->onClick = [this, i] { addModulator(i); };''', '''    rack_.addAndMakeVisible(button);
    addOpenGlComponent(button->getGlComponent());
    button->onClick = [this, i] { addModulator(i); };''')
body(p, "void ModulationInterface::paintBackground(Graphics& g)", '''
  g.fillAll(findColour(Skin::kBackground, true));
  paintBackgroundShadow(g);
  g.saveState();
  g.reduceClipRegion(rack_viewport_.getBounds());
  for (auto* button : source_order_) {
    auto* editor = editorForSource(button);
    if (!editor || !editor->isVisible()) continue;
    auto bounds = getLocalArea(editor, editor->getLocalBounds());
    Rectangle<int> header(bounds.getX(), bounds.getY() - editor_heading_height_,
                          bounds.getWidth(), editor_heading_height_);
    auto card = header.getUnion(bounds);
    paintBody(g, card);
    paintChildBackground(g, editor);
    setLabelFont(g);
    String label = button->getName().toUpperCase().replaceCharacter('_', ' ');
    if (label.startsWith("RANDOM ")) label = label.replace("RANDOM ", "RAND ");
    g.drawText(label, header.reduced(6, 0), Justification::centredLeft, true);
    paintBorder(g, card);
  }
  g.restoreState();
  g.saveState();
  g.reduceClipRegion(source_viewport_.getBounds());
  for (auto* button : source_order_)
    if (button->isVisible()) paintOpenGlBackground(g, button);
  g.restoreState();
  paintChildBackground(g, keyboard_modulations_top_.get());
  paintChildBackground(g, keyboard_modulations_bottom_.get());
''')
body(p, "void ModulationInterface::paintBackgroundShadow(Graphics& g)", '''
  g.saveState();
  g.reduceClipRegion(rack_viewport_.getBounds());
  for (auto* button : source_order_) {
    auto* editor = editorForSource(button);
    if (!editor || !editor->isVisible()) continue;
    auto bounds = getLocalArea(editor, editor->getLocalBounds());
    bounds.setTop(bounds.getY() - editor_heading_height_);
    paintTabShadow(g, bounds);
  }
  g.restoreState();
  paintTabShadow(g, source_viewport_.getBounds());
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
  int mod_width = (int)findValue(Skin::kModulationButtonWidth);
  int rack_x = mod_width + scroll_width + padding;
  int rack_width = std::max(1, getWidth() - rack_x - scroll_width);
  int knob_height = (int)getKnobSectionHeight();
  source_tab_height_ = std::max(1, (std::max(3 * knob_height, rack_height * 43 / 100) + 2) / 4);
  source_footer_height_ = std::max(16, (int)findValue(Skin::kTextButtonHeight));
  editor_heading_height_ = std::max(16, source_footer_height_);
  int envelope_height = 3 * source_tab_height_;
  int lfo_height = 4 * source_tab_height_;
  int random_height = 2 * source_tab_height_;
  int position = rack_viewport_.getViewPositionY();

  source_viewport_.setBounds(0, 0, mod_width, rack_height);
  source_scroll_->setBounds(mod_width + 1, 0, scroll_width - 2, rack_height);
  source_scroll_->setColor(findColour(Skin::kLightenScreen, true));
  layoutSourceTabs();

  rack_viewport_.setBounds(rack_x, 0, rack_width, rack_height);
  int y = 0;
  for (auto* button : source_order_) {
    auto* editor = editorForSource(button);
    if (!editor) continue;
    int height = button->getName().startsWith("env_") ? envelope_height :
                 button->getName().startsWith("lfo_") ? lfo_height : random_height;
    y += editor_heading_height_;
    editor->setBounds(0, y, rack_width, height);
    editor->setScrollWheelEnabled(false);
    y += height + padding;
  }
  // Add controls follow the last full editor, not the glance list.
  for (int g = 0; g < 3; ++g) {
    int left = g * rack_width / 3;
    int right = (g + 1) * rack_width / 3;
    add_modulator_[g]->setBounds(left, y, std::max(1, right - left - padding), source_footer_height_);
  }
  int content_height = std::max(rack_height, y + source_footer_height_ + padding);
  rack_.setSize(rack_width, content_height);

  const int half = (getWidth() - padding) / 2;
  keyboard_modulations_top_->setBounds(0, notes_y, half, notes_height);
  keyboard_modulations_bottom_->setBounds(half + padding, notes_y,
      getWidth() - half - padding, notes_height);
  envelope_tab_selector_->setFontSize(getModFontSize());
  lfo_tab_selector_->setFontSize(getModFontSize());
  random_tab_selector_->setFontSize(getModFontSize());
  keyboard_modulations_top_->setFontSize(getModFontSize());
  keyboard_modulations_bottom_->setFontSize(getModFontSize());
  rack_scroll_bar_->setBounds(rack_x + rack_width + 1, 0, scroll_width - 2, rack_height);
  rack_scroll_bar_->setColor(findColour(Skin::kLightenScreen, true));
  rack_scroll_bar_->setRangeLimits(0.0, content_height, dontSendNotification);
  rack_viewport_.setViewPosition(0, position);
  rack_scroll_bar_->setCurrentRange(rack_viewport_.getViewPositionY(), rack_height, dontSendNotification);
  laying_out_ = false;
  SynthSection::resized();
''')
body(p, "void ModulationInterface::reset()", '''
  envelope_tab_selector_->reset();
  lfo_tab_selector_->reset();
  random_tab_selector_->reset();
  keyboard_modulations_top_->reset();
  keyboard_modulations_bottom_->reset();
  source_order_.clear();
  revealUsedSources(true);
  resized();
  source_viewport_.setViewPosition(0, 0);
  rack_viewport_.setViewPosition(0, 0);
  for (auto* button : source_order_) {
    auto* editor = editorForSource(button);
    if (editor) editor->reset();
  }
  sourceListScrolled(0);
  rackScrolled(0);
''')
body(p, "void ModulationInterface::addModulator(int group)", '''
  ModulationTabSelector* selectors[] = {envelope_tab_selector_.get(), lfo_tab_selector_.get(),
                                        random_tab_selector_.get()};
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  auto* selector = selectors[group];
  for (int i = 0; i < capacities[group]; ++i) {
    auto* button = selector->getButton(i);
    if (std::find(source_order_.begin(), source_order_.end(), button) != source_order_.end()) continue;
    source_order_.push_back(button);
    resized();
    selector->modulationClicked(button);
    if (button->getBottom() > source_viewport_.getViewPositionY() + source_viewport_.getHeight())
      source_viewport_.setViewPosition(0, button->getBottom() - source_viewport_.getHeight());
    sourceListScrolled(source_viewport_.getViewPositionY());
    return;
  }
''')
replace(p, "void ModulationInterface::layoutSourceTabs() {", '''SynthSection* ModulationInterface::editorForSource(ModulationButton* button) {
  for (int i = 0; i < vital::kNumEnvelopes; ++i)
    if (button == envelope_tab_selector_->getButton(i)) return envelopes_[i].get();
  for (int i = 0; i < vital::kNumLfos; ++i)
    if (button == lfo_tab_selector_->getButton(i)) return lfos_[i].get();
  for (int i = 0; i < vital::kNumRandomLfos; ++i)
    if (button == random_tab_selector_->getButton(i)) return random_lfos_[i].get();
  return nullptr;
}

bool ModulationInterface::revealUsedSources(bool restore_controls) {
  if (!synth_) return false;
  ModulationTabSelector* selectors[] = {envelope_tab_selector_.get(), lfo_tab_selector_.get(),
                                        random_tab_selector_.get()};
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  bool changed = false;
  auto connections = synth_->getModulationConnections();
  auto& controls = synth_->getControls();
  for (int g = 0; g < 3; ++g) {
    for (int i = 0; i < capacities[g]; ++i) {
      auto* button = selectors[g]->getButton(i);
      if (std::find(source_order_.begin(), source_order_.end(), button) != source_order_.end()) continue;
      std::string name = button->getName().toStdString();
      std::string prefix = name + "_";
      bool used = false;
      for (auto* connection : connections) {
        if (connection->source_name == name || connection->destination_name.compare(0, prefix.size(), prefix) == 0) {
          used = true;
          break;
        }
      }
      if (restore_controls && !used) {
        for (const auto& control : controls) {
          if (control.first.compare(0, prefix.size(), prefix) != 0) continue;
          float value = control.second->value();
          float initial = vital::Parameters::getDetails(control.first).default_value;
          if (std::abs(value - initial) > 0.00001f) { used = true; break; }
        }
      }
      if (used) {
        source_order_.push_back(button);
        changed = true;
      }
    }
  }
  return changed;
}

void ModulationInterface::layoutSourceTabs() {''')
body(p, "void ModulationInterface::layoutSourceTabs()", '''
  ModulationTabSelector* selectors[] = {envelope_tab_selector_.get(), lfo_tab_selector_.get(),
                                        random_tab_selector_.get()};
  const int capacities[] = {vital::kNumEnvelopes, vital::kNumLfos, vital::kNumRandomLfos};
  const char* add_names[] = {"+ ENV", "+ LFO", "+ RAND"};
  const char* full_names[] = {"ENV FULL", "LFO FULL", "RAND FULL"};
  for (int g = 0; g < 3; ++g) {
    int count = 0;
    for (int i = 0; i < capacities[g]; ++i) {
      auto* button = selectors[g]->getButton(i);
      bool visible = std::find(source_order_.begin(), source_order_.end(), button) != source_order_.end();
      button->setVisible(visible);
      if (auto* editor = editorForSource(button)) editor->setVisible(visible);
      if (visible) ++count;
    }
    bool available = count < capacities[g];
    add_modulator_[g]->setEnabled(available);
    add_modulator_[g]->setText(available ? add_names[g] : full_names[g]);
  }
  int y = 0;
  int width = source_viewport_.getWidth();
  int position = source_viewport_.getViewPositionY();
  for (auto* button : source_order_) {
    button->setBounds(0, y, width, std::max(1, source_tab_height_ - 1));
    y += source_tab_height_;
  }
  source_content_.setSize(width, std::max(y, source_viewport_.getHeight()));
  source_scroll_->setRangeLimits(0, source_content_.getHeight(), dontSendNotification);
  source_viewport_.setViewPosition(0, position);
  source_scroll_->setCurrentRange(source_viewport_.getViewPositionY(), source_viewport_.getHeight(), dontSendNotification);
''')
body(p, "void ModulationInterface::moveSourceTab(ModulationButton* button, int direction)", '''
  auto it = std::find(source_order_.begin(), source_order_.end(), button);
  if (it == source_order_.end()) return;
  int index = static_cast<int>(it - source_order_.begin());
  int target = index + direction;
  if (target < 0 || target >= static_cast<int>(source_order_.size())) return;
  std::swap(source_order_[index], source_order_[target]);
  resized();
  sourceListScrolled(source_viewport_.getViewPositionY());
  rackScrolled(rack_viewport_.getViewPositionY());
''')
body(p, "void ModulationInterface::checkNumShown()", '''
  if (!laying_out_ && revealUsedSources(false)) {
    resized();
    sourceListScrolled(source_viewport_.getViewPositionY());
    rackScrolled(rack_viewport_.getViewPositionY());
  }
  keyboard_modulations_top_->checkNumShown(true);
  keyboard_modulations_bottom_->checkNumShown(true);
''')
body(p, "void ModulationInterface::modulationSelected(ModulationTabSelector* selector, int index)", '''
  if (selector != envelope_tab_selector_.get() && selector != lfo_tab_selector_.get() &&
      selector != random_tab_selector_.get()) return;
  auto* button = selector->getButton(index);
  if (std::find(source_order_.begin(), source_order_.end(), button) == source_order_.end()) return;
  for (auto* other : source_order_) other->select(other == button);
  if (auto* editor = editorForSource(button)) {
    rack_viewport_.setViewPosition(0, std::max(0, editor->getY() - editor_heading_height_));
    rackScrolled(rack_viewport_.getViewPositionY());
  }
''')


# Dynamic engine milestone 1: separate stable host parameter identities from
# the audio-thread execution graph. Capacity remains bounded; the plan is
# recomputed from live controls at each polyphonic processing block.
p = "src/synthesis/modules/oscillator_execution_plan.h"
write(p, """// VitaMod contributors. GPL-3.0-or-later.
// Allocation-free runtime dependency graph; indices are stable slot IDs.
#pragma once
#include <array>
#include <cstddef>

namespace vital {
  template<std::size_t Capacity>
  struct OscillatorExecutionPlan {
    struct Node {
      bool active = false;
      int first_dependency = -1;
      int second_dependency = -1;
    };

    std::array<int, Capacity> order{};
    std::array<bool, Capacity> runs{};
    std::size_t count = 0;
    std::size_t blocked = 0;

    static OscillatorExecutionPlan build(const std::array<Node, Capacity>& nodes) {
      OscillatorExecutionPlan plan;
      std::array<bool, Capacity> resolved{};
      for (std::size_t i = 0; i < Capacity; ++i)
        resolved[i] = !nodes[i].active;
      auto ready = [&](int dependency) {
        return dependency == -1 ||
               (dependency >= 0 && static_cast<std::size_t>(dependency) < Capacity &&
                resolved[static_cast<std::size_t>(dependency)]);
      };
      // Stable ascending ID order within a pass. Inactive sources are
      // explicit zero inputs; cyclic/invalid dependency branches stay silent.
      for (std::size_t pass = 0; pass < Capacity; ++pass) {
        bool progressed = false;
        for (std::size_t i = 0; i < Capacity; ++i) {
          if (resolved[i]) continue;
          if (!ready(nodes[i].first_dependency) || !ready(nodes[i].second_dependency)) continue;
          plan.order[plan.count++] = static_cast<int>(i);
          plan.runs[i] = true;
          resolved[i] = true;
          progressed = true;
        }
        if (!progressed) break;
      }
      for (std::size_t i = 0; i < Capacity; ++i)
        if (nodes[i].active && !plan.runs[i]) ++plan.blocked;
      return plan;
    }
  };
}
""")
p = "src/synthesis/modules/oscillator_module.h"
replace(p, "      SynthOscillator::DistortionType getDistortionType() {", """      // Occupancy is distinct from power, but only powered, present
      // instances enter the current execution plan.
      bool isProcessingEnabled() const {
        return on_ && rack_present_ && on_->value() > 0.5f && rack_present_->value() > 0.5f;
      }
      void silence();
      SynthOscillator::DistortionType getDistortionType() {""")
p = "src/synthesis/modules/oscillator_module.cpp"
body(p, "void OscillatorModule::process(int num_samples)", """
    if (isProcessingEnabled()) {
      SynthModule::process(num_samples);
      *was_on_ = true;
    }
    else
      silence();
""")
replace(p, "} // namespace vital", """  void OscillatorModule::silence() {
    output(kRaw)->clearBuffer();
    output(kLevelled)->clearBuffer();
    *was_on_ = false;
  }
} // namespace vital""")
p = "src/synthesis/modules/producers_module.cpp"
replace(p, '#include "producers_module.h"', '#include "producers_module.h"\n#include "oscillator_execution_plan.h"')
s = read(p)
a = s.index("    SynthOscillator::DistortionType distortion_types[kNumOscillators];")
b = s.index("    poly_float* filter1_output", a)
s = s[:a] + """    using Plan = OscillatorExecutionPlan<kNumOscillators>;
    std::array<Plan::Node, kNumOscillators> nodes{};
    for (int i = 0; i < kNumOscillators; ++i) {
      auto* module = oscillators_[i];
      nodes[i].active = module->isProcessingEnabled();
      if (!nodes[i].active) continue;
      auto distortion = module->getDistortionType();
      if (SynthOscillator::isFirstModulation(distortion))
        nodes[i].first_dependency = getFirstModulationIndex(i);
      if (SynthOscillator::isSecondModulation(distortion))
        nodes[i].second_dependency = getSecondModulationIndex(i);
    }
    const auto plan = Plan::build(nodes);

    // Zero every inactive or blocked source before running any dependency.
    // This also prevents previous-block samples leaking from FM/RM cycles.
    for (int i = 0; i < kNumOscillators; ++i) {
      if (!plan.runs[i])
        static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[i]))->silence();
    }
    for (std::size_t i = 0; i < plan.count; ++i)
      getLocalProcessor(oscillators_[plan.order[i]])->process(num_samples);

""" + s[b:]
write(p, s)
replace(p, "      const poly_float* buffer = oscillators_[i]->output(OscillatorModule::kLevelled)->buffer;",
        """      // Keep ascending slot-ID mix order for existing presets.
      if (!plan.runs[i]) continue;
      const poly_float* buffer = oscillators_[i]->output(OscillatorModule::kLevelled)->buffer;""")

# Planner tests run in the actual standalone smoke-test executable as well
# as independently on the development machine.
p = "src/synthesis/modules/oscillator_execution_plan_test.h"
write(p, """// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "oscillator_execution_plan.h"

namespace vital {
  inline bool oscillatorExecutionPlanSelfTest() {
    using Plan = OscillatorExecutionPlan<4>;
    std::array<Plan::Node, 4> nodes{};
    auto plan = Plan::build(nodes);
    if (plan.count != 0 || plan.blocked != 0) return false;
    // Add sparse, nonconsecutive identities. A depends on C.
    nodes[0] = {true, 2, -1};
    nodes[2] = {true, -1, -1};
    plan = Plan::build(nodes);
    if (plan.count != 2 || plan.order[0] != 2 || plan.order[1] != 0) return false;
    // Remove C without renumbering A: C becomes an explicit zero input.
    nodes[2].active = false;
    plan = Plan::build(nodes);
    if (plan.count != 1 || plan.order[0] != 0 || plan.blocked != 0) return false;
    // A and C cycle: both are silent, along with D which depends on A.
    // An unrelated B continues rendering.
    nodes[2] = {true, 0, -1};
    nodes[1] = {true, -1, -1};
    nodes[3] = {true, 0, -1};
    plan = Plan::build(nodes);
    if (plan.count != 1 || plan.order[0] != 1 || plan.blocked != 3) return false;
    // Break the cycle while keeping module identities and recover all nodes.
    nodes[2].first_dependency = -1;
    plan = Plan::build(nodes);
    if (plan.count != 4 || plan.blocked != 0 || plan.order[0] != 1 ||
        plan.order[1] != 2 || plan.order[2] != 0 || plan.order[3] != 3) return false;
    // Invalid IDs stay silent rather than indexing outside the graph.
    nodes[2].first_dependency = 4;
    plan = Plan::build(nodes);
    if (plan.count != 1 || plan.blocked != 3) return false;
    // Exhaustively verify all 625 combinations of inactive/active and
    // zero/first/second/both dependencies on a four-node ring.
    for (int configuration = 0; configuration < 625; ++configuration) {
      int code = configuration;
      for (int i = 0; i < 4; ++i) {
        int mode = code % 5;
        code /= 5;
        nodes[i] = {mode != 0, mode == 2 || mode == 4 ? (i + 1) % 4 : -1,
                             mode == 3 || mode == 4 ? (i + 2) % 4 : -1};
      }
      plan = Plan::build(nodes);
      std::array<bool, 4> seen{};
      for (std::size_t k = 0; k < plan.count; ++k) {
        int id = plan.order[k];
        if (id < 0 || id >= 4 || seen[id] || !nodes[id].active) return false;
        for (int dependency : {nodes[id].first_dependency, nodes[id].second_dependency})
          if (dependency >= 0 && nodes[dependency].active && !seen[dependency]) return false;
        seen[id] = true;
      }
      std::size_t active = 0;
      for (int i = 0; i < 4; ++i) {
        if (nodes[i].active) ++active;
        if (seen[i] != plan.runs[i]) return false;
        if (nodes[i].active && !seen[i]) {
          bool blocked = false;
          for (int dependency : {nodes[i].first_dependency, nodes[i].second_dependency})
            if (dependency >= 0 && nodes[dependency].active && !seen[dependency]) blocked = true;
          if (!blocked) return false;
        }
      }
      if (plan.count + plan.blocked != active) return false;
    }
    return true;
  }
}
""")

# Dynamic engine stage 2: a persistent processor port adapter holds a prepared
# reusable core. Audio-thread attachment/detachment only moves ownership.
# Eight immutable host identities; older parameter indexes remain unchanged.
p = "src/common/synth_constants.h"
replace(p, "constexpr int kNumOscillators = 4;", "constexpr int kNumOscillators = 8;")
p = "src/common/synth_parameters.cpp"
replace(p, """    for (int osc = 3; osc < kNumOscillators; ++osc)
      addParameterGroup(osc_parameter_list, num_osc_parameters, osc, kOscIdPrefix,
                        kOscNamePrefix, kRackParameterVersion);""", """    addParameterGroup(osc_parameter_list, num_osc_parameters, 3, kOscIdPrefix,
                      kOscNamePrefix, kRackParameterVersion);
    constexpr int kDynamicRackVersion = 0x010200;
    for (int osc = 4; osc < kNumOscillators; ++osc)
      addParameterGroup(osc_parameter_list, num_osc_parameters, osc, kOscIdPrefix,
                        kOscNamePrefix, kDynamicRackVersion);""")
replace(p, """    for (int osc = 0; osc < kNumOscillators; ++osc)
      addParameterGroup(rack_presence, 1, osc, kOscIdPrefix, kOscNamePrefix);""", """    for (int osc = 0; osc < 4; ++osc)
      addParameterGroup(rack_presence, 1, osc, kOscIdPrefix, kOscNamePrefix);
    for (int osc = 4; osc < kNumOscillators; ++osc)
      addParameterGroup(rack_presence, 1, osc, kOscIdPrefix, kOscNamePrefix, kDynamicRackVersion);""")
replace(p, '    details_lookup_["osc_4_destination"].default_value = 3.0f;', '''    details_lookup_["osc_4_destination"].default_value = 3.0f;
    for (int osc = 5; osc <= kNumOscillators; ++osc) {
      std::string prefix = "osc_" + std::to_string(osc);
      details_lookup_[prefix + "_rack_present"].default_value = 0.0f;
      details_lookup_[prefix + "_on"].default_value = 1.0f;
      details_lookup_[prefix + "_destination"].default_value = 3.0f;
    }''')
p = "src/synthesis/modules/dynamic_oscillator_processor.h"
write(p, """// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "synth_oscillator.h"
#include <atomic>
#include <memory>

namespace vital {
  // The immutable router port object survives rack edits and voice cloning.
  // The prepared SynthOscillator has independent per-voice DSP state, and is
  // attached only when the runtime rack needs it. Parking is recycling, not
  // deletion; neither attachment nor detachment allocates or frees memory.
  class DynamicOscillatorProcessor : public Processor {
    struct Lifetime {
      std::atomic<unsigned> attaches{0};
      std::atomic<unsigned> detaches{0};
    };
    std::shared_ptr<Lifetime> lifetime_;
    std::unique_ptr<SynthOscillator> prepared_;
    std::unique_ptr<SynthOscillator> active_;
    bool recycled_ = false;

    SynthOscillator* core() const { return active_ ? active_.get() : prepared_.get(); }

    public:
      explicit DynamicOscillatorProcessor(Wavetable* table) :
          Processor(SynthOscillator::kNumInputs, SynthOscillator::kNumOutputs),
          lifetime_(std::make_shared<Lifetime>()), prepared_(std::make_unique<SynthOscillator>(table)) { }

      DynamicOscillatorProcessor(const DynamicOscillatorProcessor& other) :
          Processor(other), lifetime_(other.lifetime_),
          prepared_(static_cast<SynthOscillator*>(other.core()->clone())) { }

      Processor* clone() const override { return new DynamicOscillatorProcessor(*this); }

      void bindPorts() {
        for (int i = 0; i < numInputs(); ++i) core()->useInput(input(i), i);
        for (int i = 0; i < numOutputs(); ++i) core()->useOutput(output(i), i);
      }

      void init() override {
        Processor::init();
        core()->init();
      }

      void setSampleRate(int rate) override {
        Processor::setSampleRate(rate);
        core()->setSampleRate(rate);
      }
      void setOversampleAmount(int amount) override {
        Processor::setOversampleAmount(amount);
        core()->setOversampleAmount(amount);
      }
      void reset(poly_mask mask) override { core()->reset(mask); }
      void setFirstOscillatorOutput(Output* output) { core()->setFirstOscillatorOutput(output); }
      void setSecondOscillatorOutput(Output* output) { core()->setSecondOscillatorOutput(output); }
      void setSampleOutput(Output* output) { core()->setSampleOutput(output); }

      void process(int samples) override {
        if (!active_) {
          active_ = std::move(prepared_);
          lifetime_->attaches.fetch_add(1, std::memory_order_relaxed);
          if (recycled_) active_->reset(constants::kFullMask, 0);
          recycled_ = false;
        }
        active_->process(samples);
      }

      void detach() {
        if (!active_) return;
        prepared_ = std::move(active_);
        recycled_ = true;
        lifetime_->detaches.fetch_add(1, std::memory_order_relaxed);
      }

      unsigned attachCount() const { return lifetime_->attaches.load(std::memory_order_relaxed); }
      unsigned detachCount() const { return lifetime_->detaches.load(std::memory_order_relaxed); }
  };
}
""")
p = "src/synthesis/modules/oscillator_module.h"
replace(p, '#include "synth_oscillator.h"', '#include "synth_oscillator.h"\n#include "dynamic_oscillator_processor.h"')
replace(p, "force_inline SynthOscillator* oscillator()", "force_inline DynamicOscillatorProcessor* oscillator()")
replace(p, "      SynthOscillator* oscillator_;", "      DynamicOscillatorProcessor* oscillator_;")
p = "src/synthesis/modules/oscillator_module.cpp"
replace(p, "    oscillator_ = new SynthOscillator(wavetable_.get());", "    oscillator_ = new DynamicOscillatorProcessor(wavetable_.get());")
replace(p, "    addProcessor(oscillator_);", "    oscillator_->bindPorts();\n    addProcessor(oscillator_);")
replace(p, "  void OscillatorModule::silence() {", """  void OscillatorModule::silence() {
    // Only removal detaches a core; bypass and graph-cycle suppression retain
    // the phase and resources of a still-present instance.
    if (rack_present_ && rack_present_->value() <= 0.5f)
      static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->detach();""")
# Read-only lifecycle counters shared by the per-voice adapters.
p = "src/synthesis/modules/producers_module.h"
replace(p, "      Sample* getSample()", """      unsigned oscillatorAttachCount(int index) { return oscillators_[index]->oscillator()->attachCount(); }
      unsigned oscillatorDetachCount(int index) { return oscillators_[index]->oscillator()->detachCount(); }
      Sample* getSample()""")
p = "src/synthesis/modules/synth_voice_handler.h"
replace(p, "      Sample* getSample()", """      unsigned oscillatorAttachCount(int index) { return producers_->oscillatorAttachCount(index); }
      unsigned oscillatorDetachCount(int index) { return producers_->oscillatorDetachCount(index); }
      Sample* getSample()""")
p = "src/synthesis/synth_engine/sound_engine.h"
replace(p, "      Wavetable* getWavetable(int index);", """      Wavetable* getWavetable(int index);
      unsigned oscillatorAttachCount(int index);
      unsigned oscillatorDetachCount(int index);""")
p = "src/synthesis/synth_engine/sound_engine.cpp"
replace(p, "  Wavetable* SoundEngine::getWavetable(int index) {", """  unsigned SoundEngine::oscillatorAttachCount(int index) {
    return voice_handler_->oscillatorAttachCount(index);
  }
  unsigned SoundEngine::oscillatorDetachCount(int index) {
    return voice_handler_->oscillatorDetachCount(index);
  }

  Wavetable* SoundEngine::getWavetable(int index) {""")

# All eight real filter inputs, with a compact 4-column, two-row button grid.
p = "src/interface/editor_sections/filter_section.h"
replace(p, "    std::unique_ptr<OpenGlToggleButton> osc4_input_;", """    std::unique_ptr<OpenGlToggleButton> osc4_input_;
    std::unique_ptr<OpenGlToggleButton> extra_osc_inputs_[vital::kNumOscillators - 4];""")
p = "src/interface/editor_sections/filter_section.cpp"
replace(p, "  osc4_input_->setLookAndFeel(TextLookAndFeel::instance());", """  osc4_input_->setLookAndFeel(TextLookAndFeel::instance());
  for (int i = 4; i < vital::kNumOscillators; ++i) {
    auto& button = extra_osc_inputs_[i - 4];
    String name = "OSC" + String(i + 1);
    button = std::make_unique<OpenGlToggleButton>(name);
    addAndMakeVisible(button.get());
    addOpenGlComponent(button->getGlComponent());
    button->addListener(this);
    button->setText(name);
    button->setLookAndFeel(TextLookAndFeel::instance());
  }""")
replace(p, """  osc1_input_->setBounds(widget_margin, osc_y, input_width, input_height);
  osc2_input_->setBounds(inputs_width - widget_margin - input_width, osc_y, input_width, input_height);

  int other_y = knob_y + (knob_section_height - input_height) / 2.0f;
  osc3_input_->setBounds(widget_margin, other_y, input_width, input_height);
  osc4_input_->setBounds(inputs_width - widget_margin - input_width, other_y, input_width, input_height);""", """  OpenGlToggleButton* first_inputs[] = {osc1_input_.get(), osc2_input_.get(), osc3_input_.get(), osc4_input_.get()};
  int grid_width = std::max(1, (inputs_width - 2 * widget_margin) / 4);
  int other_y = knob_y + (knob_section_height - input_height) / 2.0f;
  for (int i = 0; i < vital::kNumOscillators; ++i) {
    auto* button = i < 4 ? first_inputs[i] : extra_osc_inputs_[i - 4].get();
    button->setBounds(widget_margin + (i % 4) * grid_width, i < 4 ? osc_y : other_y,
                      std::max(1, grid_width - internal_margin), input_height);
  }""")
replace(p, "void FilterSection::buttonClicked(Button* clicked_button) {", """void FilterSection::buttonClicked(Button* clicked_button) {
  for (int i = 4; i < vital::kNumOscillators; ++i) {
    if (clicked_button == extra_osc_inputs_[i - 4].get()) {
      for (Listener* listener : listeners_)
        listener->oscInputToggled(this, i, clicked_button->getToggleState());
      return;
    }
  }""")
replace(p, "    osc4_input_->setToggleState(input, dontSendNotification);", """    osc4_input_->setToggleState(input, dontSendNotification);
  else if (oscillator_index >= 4 && oscillator_index < vital::kNumOscillators)
    extra_osc_inputs_[oscillator_index - 4]->setToggleState(input, dontSendNotification);""")
p = "src/interface/editor_sections/modulation_matrix.cpp"
replace(p, '    { "osc_4_", "Oscillator 4", true },', '    { "osc_4_", "Oscillator 4", true },\n' +
        '\n'.join(f'    {{ "osc_{i}_", "Oscillator {i}", true }},' for i in range(5, 9)))
# One general add action picks the next unused identity, occupancy toggles
# remain registered for host automation. Removal actions stay in footer.
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, "    std::unique_ptr<OpenGlToggleButton> oscillator_presence_[vital::kNumOscillators];",
        "    std::unique_ptr<OpenGlToggleButton> oscillator_presence_[vital::kNumOscillators];\n    std::unique_ptr<OpenGlToggleButton> add_oscillator_;")
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, """  for (int i = 0; i < 2; ++i) {
    filter_presence_[i] =""", """  add_oscillator_ = std::make_unique<OpenGlToggleButton>("Add Oscillator");
  add_oscillator_->setLookAndFeel(TextLookAndFeel::instance());
  add_oscillator_->setText("+ OSC");
  add_oscillator_->setClickingTogglesState(false);
  generator_content_.addAndMakeVisible(add_oscillator_.get());
  addOpenGlComponent(add_oscillator_->getGlComponent());
  add_oscillator_->onClick = [this] {
    for (int i = 0; i < vital::kNumOscillators; ++i) {
      if (!oscillator_presence_[i]->getToggleState()) {
        oscillator_presence_[i]->setToggleState(true, sendNotificationSync);
        generator_viewport_.setViewPosition(0, oscillators_[i]->getY());
        rackScrolled();
        return;
      }
    }
  };
  for (int i = 0; i < 2; ++i) {
    filter_presence_[i] =""")
replace(p, "  int button_width = generator_width / vital::kNumOscillators;", "  int button_width = std::max(1, generator_width / 4);")
replace(p, '''    presence->setText(String(present ? "- OSC " : "+ OSC ") + String(i + 1));''', '''    presence->setText("- OSC " + String(i + 1));
    presence->setVisible(present);
    presence->getGlComponent()->setVisible(present);''')
replace(p, """  int action_x = 0;
  for (bool occupied : {true, false}) {
    for (int i = 0; i < vital::kNumOscillators; ++i) {
      auto* presence = oscillator_presence_[i].get();
      if (presence->getToggleState() == occupied) {
        presence->setBounds(action_x, y, std::max(1, button_width - padding), heading);
        action_x += button_width;
      }
    }
  }
  y += heading + padding;""", """  int actions = 0;
  for (int i = 0; i < vital::kNumOscillators; ++i) {
    auto* presence = oscillator_presence_[i].get();
    if (!presence->getToggleState()) continue;
    presence->setBounds((actions % 4) * button_width, y + (actions / 4) * (heading + padding),
                        std::max(1, button_width - padding), heading);
    ++actions;
  }
  bool available = actions < vital::kNumOscillators;
  add_oscillator_->setEnabled(available);
  add_oscillator_->setText(available ? "+ OSC" : "OSC FULL");
  add_oscillator_->setBounds((actions % 4) * button_width, y + (actions / 4) * (heading + padding),
                            std::max(1, button_width - padding), heading);
  ++actions;
  y += ((actions + 3) / 4) * (heading + padding);""")


# Modular authoring model: shared, independent of the real-time audio thread.
# The graph is not yet the DSP routing authority; native tests cover its contract.
for filename in ("modular_patch_graph.h", "modular_patch_graph_test.h", "modular_patch_codec.h",
                 "modular_audio_plan.h", "modular_audio_plan_test.h", "modular_audio_editor.h", "modular_audio_editor_test.h", "amplitude_test.h", "cable_geometry.h", "pitch_phase_test.h",
                 "voice_utilities.h", "voice_utilities_test.h"):
    write("src/synthesis/modules/" + filename,
          (Path(__file__).resolve().parent / "modular" / filename).read_text(encoding="utf-8"))

# Milestone 2: compiled, bounded audio routing for the existing DSP slots.
# A single atomic routing word is latched by SoundEngine at the block boundary,
# then all voice clones read the same immutable plan for that block.
p = "src/synthesis/synth_engine/sound_engine.h"
replace(p, '#include "note_handler.h"', '#include "note_handler.h"\n#include <atomic>\n#include <cstdint>')
replace(p, '      void checkOversampling();', '''      void checkOversampling();
      void setModularAudioRouting(uint64_t plan) {
        pending_audio_routing_.store(plan, std::memory_order_release);
      }''')
replace(p, '      SynthVoiceHandler* voice_handler_;', '''      std::atomic<uint64_t> pending_audio_routing_{0};
      uint64_t active_audio_routing_ = 0;
      SynthVoiceHandler* voice_handler_;''')
p = "src/synthesis/synth_engine/sound_engine.cpp"
replace(p, 'new SynthVoiceHandler(beats_per_second_clamped->output())',
           'new SynthVoiceHandler(beats_per_second_clamped->output(), &active_audio_routing_)')
replace(p, '    FloatVectorOperations::disableDenormalisedNumberSupport();',
           '''    active_audio_routing_ = pending_audio_routing_.load(std::memory_order_acquire);
    FloatVectorOperations::disableDenormalisedNumberSupport();''')

p = "src/synthesis/modules/synth_voice_handler.h"
replace(p, 'SynthVoiceHandler(Output* beats_per_second);',
           'SynthVoiceHandler(Output* beats_per_second, const uint64_t* audio_routing = nullptr);')
replace(p, '      ProducersModule* producers_;', '''      const uint64_t* audio_routing_;
      ProducersModule* producers_;''')
p = "src/synthesis/modules/synth_voice_handler.cpp"
replace(p, 'SynthVoiceHandler::SynthVoiceHandler(Output* beats_per_second) :',
           'SynthVoiceHandler::SynthVoiceHandler(Output* beats_per_second, const uint64_t* audio_routing) :')
replace(p, 'VoiceHandler(0, kMaxPolyphony), producers_(nullptr)',
           'VoiceHandler(0, kMaxPolyphony), audio_routing_(audio_routing), producers_(nullptr)')
replace(p, '    producers_ = new ProducersModule();',
           '    producers_ = new ProducersModule();\n    producers_->setAudioRouting(audio_routing_);')
replace(p, '    filters_module_ = new FiltersModule();',
           '    filters_module_ = new FiltersModule();\n    filters_module_->setAudioRouting(audio_routing_);')
replace(p, '    direct_output_->plug(producers_->output(ProducersModule::kDirectOut), 0);',
           '''    Add* direct_sum = new Add();
    direct_sum->plug(producers_->output(ProducersModule::kDirectOut), 0);
    direct_sum->plug(filters_module_->output(FiltersModule::kDirectOut), 1);
    direct_output_->plug(direct_sum, 0);''')
replace(p, '    addProcessor(direct_output_);', '    addProcessor(direct_sum);\n    addProcessor(direct_output_);')

p = "src/synthesis/modules/producers_module.h"
replace(p, '#include "sample_module.h"', '#include "sample_module.h"\n#include <cstdint>')
replace(p, '      void init() override;', '''      void init() override;
      void setAudioRouting(const uint64_t* plan) { audio_routing_ = plan; }''')
replace(p, '      OscillatorModule* oscillators_[kNumOscillators];', '''      const uint64_t* audio_routing_ = nullptr;
      OscillatorModule* oscillators_[kNumOscillators];''')
p = "src/synthesis/modules/producers_module.cpp"
replace(p, '#include "oscillator_execution_plan.h"', '#include "oscillator_execution_plan.h"\n#include "modular_audio_plan.h"')
replace(p, '    bool filter1_on = isFilter1On();', '''    vita_mod::AudioPlan routing;
    if (audio_routing_) routing.word = *audio_routing_;
    static_assert(kNumOscillators == vita_mod::AudioPlan::kOscillators, "Update modular audio slot map");
    if (routing.explicitRouting()) {
      auto route = [&](uint8_t destinations, const poly_float* buffer) {
        using R = vita_mod::AudioPlan;
        if (destinations & R::kFilter1) utils::addBuffers(filter1_output, filter1_output, buffer, num_samples);
        if (destinations & R::kFilter2) utils::addBuffers(filter2_output, filter2_output, buffer, num_samples);
        if (destinations & R::kEffects) utils::addBuffers(raw_output, raw_output, buffer, num_samples);
        if (destinations & R::kMaster) utils::addBuffers(direct_output, direct_output, buffer, num_samples);
      };
      for (int i = 0; i < kNumOscillators; ++i)
        if (plan.runs[i]) route(routing.generator(i), oscillators_[i]->output(OscillatorModule::kLevelled)->buffer);
      route(routing.generator(kNumOscillators), sampler_->output(SampleModule::kLevelled)->buffer);
      return;
    }
    // Legacy presets and DAW destination automation retain the exact old paths.
    bool filter1_on = isFilter1On();''')

p = "src/synthesis/modules/filters_module.h"
replace(p, '#include "filter_module.h"', '#include "filter_module.h"\n#include <cstdint>')
replace(p, '      FiltersModule();', '''      enum { kEffectsOut, kDirectOut, kNumOutputs };
      FiltersModule();''')
replace(p, '      void processParallel(int num_samples);', '''      void processParallel(int num_samples);
      void processExplicit(int num_samples, uint64_t word);
      void setAudioRouting(const uint64_t* plan) { audio_routing_ = plan; }''')
replace(p, '      FilterModule* filter_1_;', '''      const uint64_t* audio_routing_ = nullptr;
      FilterModule* filter_1_;''')
p = "src/synthesis/modules/filters_module.cpp"
replace(p, '#include "filter_module.h"', '#include "filter_module.h"\n#include "modular_audio_plan.h"')
replace(p, 'FiltersModule::FiltersModule() : SynthModule(kNumInputs, 1)',
           'FiltersModule::FiltersModule() : SynthModule(kNumInputs, kNumOutputs)')
replace(p, '  void FiltersModule::process(int num_samples) {', '''  void FiltersModule::processExplicit(int num_samples, uint64_t word) {
    using R = vita_mod::AudioPlan;
    R routing; routing.word = word;
    Output* inputs[2] = {filter_1_input_.get(), filter_2_input_.get()};
    FilterModule* modules[2] = {filter_1_, filter_2_};
    for (int i = 0; i < 2; ++i) {
      inputs[i]->buffer = inputs[i]->owned_buffer.get();
      utils::copyBuffer(inputs[i]->buffer, input(i == 0 ? kFilter1Input : kFilter2Input)->source->buffer, num_samples);
    }
    auto* effects = output(kEffectsOut)->buffer;
    auto* direct = output(kDirectOut)->buffer;
    utils::zeroBuffer(effects, num_samples);
    // The plan compiler rejects cycles; only two existing physical filter cores
    // are bound in this milestone. A disabled or absent core passes input through.
    int first = routing.reverseFilters() ? 1 : 0;
    for (int step = 0; step < 2; ++step) {
      int i = step == 0 ? first : 1 - first;
      uint8_t destinations = routing.filter(i);
      if (!destinations) continue;
      getLocalProcessor(modules[i])->process(num_samples);
      const auto* buffer = modules[i]->isOn() ? modules[i]->output()->buffer : inputs[i]->buffer;
      if (destinations & R::kFilter1) utils::addBuffers(inputs[0]->buffer, inputs[0]->buffer, buffer, num_samples);
      if (destinations & R::kFilter2) utils::addBuffers(inputs[1]->buffer, inputs[1]->buffer, buffer, num_samples);
      if (destinations & R::kEffects) utils::addBuffers(effects, effects, buffer, num_samples);
      if (destinations & R::kMaster) utils::addBuffers(direct, direct, buffer, num_samples);
    }
  }

  void FiltersModule::process(int num_samples) {
    utils::zeroBuffer(output(kDirectOut)->buffer, num_samples);
    if (audio_routing_ && (*audio_routing_ & vita_mod::AudioPlan::kExplicit)) {
      processExplicit(num_samples, *audio_routing_);
      return;
    }''')

# Store explicit routing in the same preset/DAW state as the legacy controls.
# Legacy states omit the field; their automation remains unchanged.
p = "src/common/synth_base.h"
replace(p, '#include "synth_constants.h"', '#include "synth_constants.h"\n#include "modular_patch_graph.h"')
replace(p, '    void loadInitPreset();', '''    void loadInitPreset();
    bool setModularAudioGraph(const vita_mod::GraphState& graph);
    bool getModularAudioGraph(vita_mod::GraphState& graph) const;
    void clearModularAudioGraph();''')
replace(p, '    std::map<std::string, String> save_info_;', '''    mutable CriticalSection modular_graph_lock_;
    vita_mod::GraphState modular_audio_graph_;
    bool modular_audio_enabled_ = false;
    std::map<std::string, String> save_info_;''')
p = "src/common/synth_base.cpp"
replace(p, '#include "sound_engine.h"', '#include "sound_engine.h"\n#include "modular_audio_plan.h"')
replace(p, 'void SynthBase::initEngine() {', '''bool SynthBase::setModularAudioGraph(const vita_mod::GraphState& graph) {
  vita_mod::AudioPlan compiled;
  if (!vita_mod::compileAudioPlan(graph, compiled)) return false;
  const ScopedLock lock(modular_graph_lock_);
  modular_audio_graph_ = graph;
  modular_audio_enabled_ = true;
  engine_->setModularAudioRouting(compiled.word);
  return true;
}

bool SynthBase::getModularAudioGraph(vita_mod::GraphState& graph) const {
  const ScopedLock lock(modular_graph_lock_);
  if (!modular_audio_enabled_) return false;
  graph = modular_audio_graph_;
  return true;
}

void SynthBase::clearModularAudioGraph() {
  const ScopedLock lock(modular_graph_lock_);
  modular_audio_enabled_ = false;
  modular_audio_graph_ = vita_mod::GraphState{};
  engine_->setModularAudioRouting(0);
}

void SynthBase::initEngine() {
  clearModularAudioGraph();''')
p = "src/common/load_save.cpp"
replace(p, '#include "synth_oscillator.h"', '#include "synth_oscillator.h"\n#include "modular_audio_plan.h"\n#include "modular_patch_codec.h"')
replace(p, '  data["settings"] = settings_data;\n  return data;', '''  data["settings"] = settings_data;
  vita_mod::GraphState graph;
  if (synth->getModularAudioGraph(graph))
    data["vitamod_audio_graph"] = vita_mod::encodePatchGraph<json>(graph);
  return data;''')
replace(p, '  int compare_versions = compareVersionStrings(version, ProjectInfo::versionString);', '''  // Validate the entire explicit graph before changing parameters or audio.
  vita_mod::PatchGraph patch;
  bool has_graph = data.count("vitamod_audio_graph") != 0;
  if (has_graph) {
    vita_mod::AudioPlan plan;
    if (!vita_mod::decodePatchGraph(data["vitamod_audio_graph"], patch) ||
        !vita_mod::compileAudioPlan(patch.state(), plan))
      return false;
  }
  int compare_versions = compareVersionStrings(version, ProjectInfo::versionString);''')
replace(p, '  synth->checkOversampling();\n  \n  return true;', '''  synth->checkOversampling();
  if (has_graph) {
    if (!synth->setModularAudioGraph(patch.state())) return false;
  }
  else synth->clearModularAudioGraph();

  return true;''')


# Milestone 3: four independently addressed voice filter cores, generic
# topological routing schedule, and version-appended filter parameters.
p = "src/common/synth_constants.h"
replace(p, "constexpr int kNumFilters = 2;", "constexpr int kNumFilters = 4;")
p = "src/common/synth_parameters.cpp"
replace(p, '''    for (int filter = 0; filter < kNumFilters; ++filter)
      addParameterGroup(rack_presence, 1, filter, kFilterIdPrefix, kFilterNamePrefix);''', '''    constexpr int kModularFilterVersion = 0x010400;
    for (int filter = 0; filter < 2; ++filter)
      addParameterGroup(rack_presence, 1, filter, kFilterIdPrefix, kFilterNamePrefix);
    for (int filter = 2; filter < kNumFilters; ++filter)
      addParameterGroup(rack_presence, 1, filter, kFilterIdPrefix, kFilterNamePrefix, kModularFilterVersion);''')
replace(p, '''    for (int filter = 0; filter < kNumFilters; ++filter)
      addParameterGroup(filter_parameter_list, num_filter_parameters, filter, kFilterIdPrefix, kFilterNamePrefix);''', '''    for (int filter = 0; filter < 2; ++filter)
      addParameterGroup(filter_parameter_list, num_filter_parameters, filter, kFilterIdPrefix, kFilterNamePrefix);
    // No obsolete input switches for graph-only slots.
    for (int filter = 2; filter < kNumFilters; ++filter)
      for (const auto& parameter : filter_parameter_list)
        if (parameter.name.find("_input") == std::string::npos)
          addParameterGroup(&parameter, 1, filter, kFilterIdPrefix, kFilterNamePrefix, kModularFilterVersion);''')
replace(p, '    details_lookup_["filter_1_osc1_input"].default_value = 1.0f;', '''    for (int filter = 3; filter <= kNumFilters; ++filter) {
      std::string prefix = "filter_" + std::to_string(filter);
      details_lookup_[prefix + "_rack_present"].default_value = 0.0f;
      details_lookup_[prefix + "_on"].default_value = 1.0f;
    }
    details_lookup_["filter_1_osc1_input"].default_value = 1.0f;''')
p = "src/synthesis/modules/filter_module.cpp"
replace(p, '    if (prefix_ == "filter_1" || prefix_ == "filter_2")\n      rack_present_ = createBaseControl(prefix_ + "_rack_present");', '''    for (int i = 1; i <= kNumFilters; ++i)
      if (prefix_ == "filter_" + std::to_string(i))
        rack_present_ = createBaseControl(prefix_ + "_rack_present");''')

# Replace the one-word plan with a coherent, nonblocking two-word snapshot.
p = "src/synthesis/synth_engine/sound_engine.h"
replace(p, '#include <atomic>\n#include <cstdint>', '#include "modular_audio_plan.h"')
replace(p, '''      void setModularAudioRouting(uint64_t plan) {
        pending_audio_routing_.store(plan, std::memory_order_release);
      }''', '''      void setModularAudioRouting(const vita_mod::AudioPlan& plan) {
        pending_audio_routing_.publish(plan);
      }''')
replace(p, '''      std::atomic<uint64_t> pending_audio_routing_{0};
      uint64_t active_audio_routing_ = 0;''', '''      vita_mod::AudioPlanExchange pending_audio_routing_;
      vita_mod::AudioPlan active_audio_routing_;''')
p = "src/synthesis/synth_engine/sound_engine.cpp"
replace(p, '    active_audio_routing_ = pending_audio_routing_.load(std::memory_order_acquire);',
           '    pending_audio_routing_.tryRead(active_audio_routing_);')
p = "src/common/synth_base.cpp"
replace(p, 'engine_->setModularAudioRouting(compiled.word);', 'engine_->setModularAudioRouting(compiled);')
replace(p, 'engine_->setModularAudioRouting(0);', 'engine_->setModularAudioRouting(vita_mod::AudioPlan{});')

p = "src/synthesis/modules/synth_voice_handler.h"
replace(p, 'const uint64_t* audio_routing', 'const vita_mod::AudioPlan* audio_routing', 2)
p = "src/synthesis/modules/synth_voice_handler.cpp"
replace(p, 'const uint64_t* audio_routing', 'const vita_mod::AudioPlan* audio_routing')
replace(p, '    filters_module_->plug(producers_->output(ProducersModule::kToFilter2), FiltersModule::kFilter2Input);', '''    filters_module_->plug(producers_->output(ProducersModule::kToFilter2), FiltersModule::kFilter2Input);
    for (int i = 2; i < kNumFilters; ++i)
      filters_module_->plug(producers_->output(ProducersModule::kToExtraFilter + i - 2),
                            FiltersModule::kExtraFilterInput + i - 2);''')

p = "src/synthesis/modules/producers_module.h"
replace(p, '#include <cstdint>', '#include "modular_audio_plan.h"')
replace(p, '        kDirectOut,\n        kNumOutputs', '        kDirectOut,\n        kToExtraFilter,\n        kNumOutputs = kToExtraFilter + kNumFilters - 2')
replace(p, 'const uint64_t* plan', 'const vita_mod::AudioPlan* plan')
replace(p, 'const uint64_t* audio_routing_', 'const vita_mod::AudioPlan* audio_routing_')
p = "src/synthesis/modules/producers_module.cpp"
replace(p, '    if (audio_routing_) routing.word = *audio_routing_;', '    if (audio_routing_) routing = *audio_routing_;')
replace(p, '    if (routing.explicitRouting()) {', '''    // Clear every extra bus even in legacy mode, preventing stale graph data.
    for (int i = 2; i < kNumFilters; ++i)
      utils::zeroBuffer(output(kToExtraFilter + i - 2)->buffer, num_samples);
    static_assert(kNumFilters == vita_mod::AudioPlan::kFilters, "Update modular filter slot map");
    if (routing.explicitRouting()) {''')
replace(p, '''        if (destinations & R::kFilter2) utils::addBuffers(filter2_output, filter2_output, buffer, num_samples);''', '''        if (destinations & R::kFilter2) utils::addBuffers(filter2_output, filter2_output, buffer, num_samples);
        for (int i = 2; i < kNumFilters; ++i) if (destinations & R::filterBit(i)) {
          auto* dest = output(kToExtraFilter + i - 2)->buffer;
          utils::addBuffers(dest, dest, buffer, num_samples);
        }''')

p = "src/synthesis/modules/filters_module.h"
replace(p, '#include <cstdint>', '#include "modular_audio_plan.h"')
replace(p, '        kReset,\n        kNumInputs', '        kReset,\n        kExtraFilterInput,\n        kNumInputs = kExtraFilterInput + kNumFilters - 2')
replace(p, 'void processExplicit(int num_samples, uint64_t word);', 'void processExplicit(int num_samples, const vita_mod::AudioPlan& routing);')
replace(p, 'const uint64_t* plan', 'const vita_mod::AudioPlan* plan')
replace(p, 'const uint64_t* audio_routing_', 'const vita_mod::AudioPlan* audio_routing_')
replace(p, '      FilterModule* filter_2_;', '''      FilterModule* filter_2_;
      FilterModule* extra_filters_[kNumFilters - 2]{};
      std::shared_ptr<Output> extra_inputs_[kNumFilters - 2];''')
replace(p, '        filter_2_input_->ensureBufferSize(oversample * kMaxBufferSize);', '''        filter_2_input_->ensureBufferSize(oversample * kMaxBufferSize);
        for (auto& extra : extra_inputs_) extra->ensureBufferSize(oversample * kMaxBufferSize);''')
p = "src/synthesis/modules/filters_module.cpp"
replace(p, '    filter_2_input_ = std::make_shared<Output>();', '''    filter_2_input_ = std::make_shared<Output>();
    for (auto& extra : extra_inputs_) extra = std::make_shared<Output>();''')
replace(p, '    SynthModule::init();', '''    for (int i = 2; i < kNumFilters; ++i) {
      auto* module = new FilterModule("filter_" + std::to_string(i + 1));
      extra_filters_[i - 2] = module;
      addSubmodule(module);
      addProcessor(module);
      module->plug(extra_inputs_[i - 2].get(), FilterModule::kAudio);
      module->useInput(input(kReset), FilterModule::kReset);
      module->useInput(input(kKeytrack), FilterModule::kKeytrack);
      module->useInput(input(kMidi), FilterModule::kMidi);
    }
    SynthModule::init();''')
body(p, '  void FiltersModule::processExplicit(int num_samples, uint64_t word)', '''
    using R = vita_mod::AudioPlan;
    Output* inputs[kNumFilters] = {filter_1_input_.get(), filter_2_input_.get()};
    FilterModule* modules[kNumFilters] = {filter_1_, filter_2_};
    for (int i = 2; i < kNumFilters; ++i) {
      inputs[i] = extra_inputs_[i - 2].get();
      modules[i] = extra_filters_[i - 2];
    }
    for (int i = 0; i < kNumFilters; ++i) {
      inputs[i]->buffer = inputs[i]->owned_buffer.get();
      int input_index = i < 2 ? kFilter1Input + i : kExtraFilterInput + i - 2;
      utils::copyBuffer(inputs[i]->buffer, input(input_index)->source->buffer, num_samples);
    }
    auto* effects = output(kEffectsOut)->buffer;
    auto* direct = output(kDirectOut)->buffer;
    utils::zeroBuffer(effects, num_samples);
    for (int step = 0; step < kNumFilters; ++step) {
      int i = routing.order(step);
      uint8_t destinations = routing.filter(i);
      if (!destinations) continue;
      getLocalProcessor(modules[i])->process(num_samples);
      const auto* buffer = modules[i]->isOn() ? modules[i]->output()->buffer : inputs[i]->buffer;
      for (int j = 0; j < kNumFilters; ++j)
        if (destinations & R::filterBit(j))
          utils::addBuffers(inputs[j]->buffer, inputs[j]->buffer, buffer, num_samples);
      if (destinations & R::kEffects) utils::addBuffers(effects, effects, buffer, num_samples);
      if (destinations & R::kMaster) utils::addBuffers(direct, direct, buffer, num_samples);
    }
  ''')
replace(p, 'void FiltersModule::processExplicit(int num_samples, uint64_t word)', 
           'void FiltersModule::processExplicit(int num_samples, const vita_mod::AudioPlan& routing)')
replace(p, 'if (audio_routing_ && (*audio_routing_ & vita_mod::AudioPlan::kExplicit))',
           'if (audio_routing_ && audio_routing_->explicitRouting())')

# Extend the existing horizontal rack, leaving legacy route switches on
# slots 1/2 only. Extra slots are graph-only until cable authoring arrives.
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, '    std::unique_ptr<OpenGlToggleButton> filter_presence_[2];',
           '    std::unique_ptr<OpenGlToggleButton> filter_presence_[vital::kNumFilters];')
replace(p, '    std::unique_ptr<FilterSection> filter_section_2_;', '''    std::unique_ptr<FilterSection> filter_section_2_;
    std::unique_ptr<FilterSection> extra_filter_sections_[vital::kNumFilters - 2];
    FilterSection* filterAt(int index) {
      if (index == 0) return filter_section_1_.get();
      if (index == 1) return filter_section_2_.get();
      return extra_filter_sections_[index - 2].get();
    }''')
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '  filter_section_1_->addListener(this);', '''  filter_section_1_->addListener(this);
  for (int i = 2; i < vital::kNumFilters; ++i) {
    auto& editor = extra_filter_sections_[i - 2];
    editor = std::make_unique<FilterSection>(i + 1, mono_modulations, poly_modulations);
    addSubSection(editor.get(), false);
    filter_content_.addAndMakeVisible(editor.get());
    editor->addListener(this);
  }''')
replace(p, '  for (int i = 0; i < 2; ++i) {\n    filter_presence_[i] =',
           '  for (int i = 0; i < vital::kNumFilters; ++i) {\n    filter_presence_[i] =')
replace(p, '    filter_presence_[i]->setToggleState(true, dontSendNotification);',
           '''    filter_presence_[i]->setToggleState(i < 2, dontSendNotification);
    if (i >= 2) filter_presence_[i]->setTooltip("Graph-only filter: requires a modular audio connection.");''')
replace(p, '''  if (section == filter_section_1_.get() || section == filter_section_2_.get())
    filter_content_.addAndMakeVisible(section);''', '''  bool is_filter = false;
  for (int i = 0; i < vital::kNumFilters; ++i)
    if (section == filterAt(i)) is_filter = true;
  if (is_filter)
    filter_content_.addAndMakeVisible(section);''')
replace(p, '''  for (auto* editor : {filter_section_1_.get(), filter_section_2_.get()})
    if (editor->isVisible() && filter_content_.isParentOf(editor)) {''', '''  for (int i = 0; i < vital::kNumFilters; ++i) {
    auto* editor = filterAt(i);
    if (editor->isVisible() && filter_content_.isParentOf(editor)) {''')
replace(p, '      paintChildBackground(g, editor);\n    }\n  g.restoreState();',
           '      paintChildBackground(g, editor);\n    }\n  }\n  g.restoreState();')
replace(p, '  for (int i = 0; i < 2; ++i) {\n    auto* presence = filter_presence_[i].get();',
           '  for (int i = 0; i < vital::kNumFilters; ++i) {\n    auto* presence = filter_presence_[i].get();', 2)
replace(p, '    auto* editor = i == 0 ? filter_section_1_.get() : filter_section_2_.get();',
           '    auto* editor = filterAt(i);')
# For extra filter controls the legacy routing callbacks must never misidentify
# their filter as slot 2.
replace(p, '  else\n    filter_section_1_->clearFilterInput();',
           '  else if (section == filter_section_2_.get())\n    filter_section_1_->clearFilterInput();')
replace(p, '  int filter_index = section == filter_section_1_.get() ? 0 : 1;',
           '''  if (section != filter_section_1_.get() && section != filter_section_2_.get()) return;
  int filter_index = section == filter_section_1_.get() ? 0 : 1;''', 2)

p = "src/interface/editor_sections/filter_section.cpp"
replace(p, '  cutoff_->setExtraModulationTarget(filter_response_.get());\n\n  osc1_input_',
           '''  cutoff_->setExtraModulationTarget(filter_response_.get());

  if (index <= 2) {
  osc1_input_''')
replace(p, '  specify_input_ = true;\n\n  preset_selector_', '  }\n  specify_input_ = true;\n\n  preset_selector_')
replace(p, '  int inputs_width = 2 * component_width;', '''  if (!filter_input_) {
    placeKnobsInArea(Rectangle<int>(0, knob_y, getWidth(), knob_section_height),
                     { drive_.get(), mix_.get(), keytrack_.get() });
    return;
  }

  int inputs_width = 2 * component_width;''')
replace(p, 'void FilterSection::setOscillatorInput(int oscillator_index, bool input) {',
           'void FilterSection::setOscillatorInput(int oscillator_index, bool input) {\n  if (!osc1_input_) return;')
replace(p, '  sample_input_->setToggleState(input, dontSendNotification);',
           '  if (sample_input_) sample_input_->setToggleState(input, dontSendNotification);')
p = "src/interface/editor_sections/filter_section.h"
replace(p, 'void clearFilterInput() { filter_input_->setToggleState(false, sendNotification); }',
           'void clearFilterInput() { if (filter_input_) filter_input_->setToggleState(false, sendNotification); }')
p = "src/interface/editor_sections/modulation_matrix.cpp"
replace(p, '    { "filter_2_", "Filter 2", true },',
           '''    { "filter_2_", "Filter 2", true },
    { "filter_3_", "Filter 3", true },
    { "filter_4_", "Filter 4", true },''')


# Milestone 4a: graph-backed audio cable authoring in the actual synthesis rack.
# Generate the header-only OpenGL overlay with the other modular sources.
write("src/interface/editor_sections/audio_patch_overlay.h",
      (Path(__file__).resolve().parent / "modular" / "audio_patch_overlay.h").read_text(encoding="utf-8"))

for module, cls in [("oscillator_section", "OscillatorSection"), ("sample_section", "SampleSection")]:
    p = "src/interface/editor_sections/" + module + ".h"
    # Expose the existing route-control position as the output patch jack.
    replace(p, "    void resized() override;", """    void resized() override;
    Point<int> audioJackPoint() const;
    void setCableRoutingMode(bool enabled);""")
    replace(p, "    std::string destination_control_name_;",
               "    bool cable_routing_mode_ = false;\n    std::string destination_control_name_;")
    p = "src/interface/editor_sections/" + module + ".cpp"
    replace(p, "void " + cls + "::resized() {", "Point<int> " + cls + "::audioJackPoint() const { return {" +
            ("level_->getBounds().getCentreX()" if module=="oscillator_section" else "destination_selector_->getBounds().getCentreX()") +
            ", destination_selector_->getBounds().getCentreY()}; }\n\n" + '''void ''' + cls + '''::setCableRoutingMode(bool enabled) {
  cable_routing_mode_ = enabled;
  destination_selector_->setVisible(!enabled);
  destination_text_->setVisible(!enabled);
  prev_destination_->setVisible(!enabled);
  next_destination_->setVisible(!enabled);
  prev_destination_->getGlComponent()->setVisible(!enabled);
  next_destination_->getGlComponent()->setVisible(!enabled);
}

void ''' + cls + "::resized() {")
    replace(p, "  g.fillRoundedRectangle(destination_selector_->getBounds().toFloat(), label_rounding);",
               "  if (!cable_routing_mode_) g.fillRoundedRectangle(destination_selector_->getBounds().toFloat(), label_rounding);")

p = "src/interface/editor_sections/filter_section.h"
replace(p, '    void resized() override;', '''    void resized() override;
    void setCableRoutingMode(bool enabled);
    Point<int> audioJackPoint(bool input) {
      int margin = std::max(9, getWidth() / 24);
      return {input ? margin : getWidth() - margin, getHeight() - int(getKnobSectionHeight() / 2)};
    }''')
replace(p, '    bool specify_input_;', '    bool specify_input_;\n    bool cable_routing_mode_ = false;')
p = "src/interface/editor_sections/filter_section.cpp"
replace(p, '  if (!filter_input_) {\n    placeKnobsInArea(Rectangle<int>(0, knob_y, getWidth(), knob_section_height),',
           '''  if (!filter_input_ || cable_routing_mode_) {
    int jack_space = cable_routing_mode_ ? std::max(22, getWidth() / 12) : 0;
    placeKnobsInArea(Rectangle<int>(jack_space, knob_y, std::max(1, getWidth()-2*jack_space), knob_section_height),''')
replace(p, 'void FilterSection::resized() {', '''void FilterSection::setCableRoutingMode(bool enabled) {
  if (cable_routing_mode_ == enabled) return;
  cable_routing_mode_ = enabled;
  auto set_button = [enabled](OpenGlToggleButton* button) {
    if (button) {
      button->setVisible(!enabled);
      button->getGlComponent()->setVisible(!enabled);
    }
  };
  for (auto* button : {osc1_input_.get(), osc2_input_.get(), osc3_input_.get(), osc4_input_.get(), sample_input_.get()})
    set_button(button);
  for (auto& button : extra_osc_inputs_) set_button(button.get());
  if (filter_input_) {
    filter_input_->setVisible(!enabled);
    filter_input_->getGlComponent()->setVisible(!enabled);
  }
  if (getWidth()>0 && getHeight()>0) resized();
}

void FilterSection::resized() {''')

p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, '#include "synth_section.h"', '#include "synth_section.h"\n#include "audio_patch_overlay.h"')
replace(p, '    Component generator_content_, filter_content_;', '''    void refreshPatchMode();
    void activatePatchMode();
    void refreshPatchOverlay();
    void editPatchSlot(const vita_mod::Module& spec, bool present);
    void connectPatch(const vita_mod::Cable& cable);
    void showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches);
    void scrollForPatchDrag(Point<int> point);
    bool publishPatch(const vita_mod::GraphState& state, bool notify=true);
    void applyPatchMode(bool active);
    Component generator_content_, filter_content_;
    std::unique_ptr<AudioPatchOverlay> patch_overlay_;
    std::unique_ptr<OpenGlToggleButton> patch_mode_button_;
    vita_mod::GraphState visible_patch_;
    Rectangle<int> patch_panel_;
    bool patch_mode_ = false, setting_patch_values_ = false;
    unsigned patch_revision_ = 0;''')
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '#include "text_look_and_feel.h"', '#include "text_look_and_feel.h"\n#include "synth_gui_interface.h"')
replace(p, '  setOpaque(false);', '''  patch_mode_button_ = std::make_unique<OpenGlToggleButton>("Patch mode");
  patch_mode_button_->setLookAndFeel(TextLookAndFeel::instance());
  patch_mode_button_->setText("PATCH");
  patch_mode_button_->setTooltip("Convert the current audio routing to editable patch cables.");
  patch_mode_button_->setClickingTogglesState(false);
  addAndMakeVisible(patch_mode_button_.get());
  addOpenGlComponent(patch_mode_button_->getGlComponent());
  patch_mode_button_->onClick = [this] { activatePatchMode(); };
  patch_overlay_ = std::make_unique<AudioPatchOverlay>();
  addOpenGlComponent(patch_overlay_.get());
  patch_overlay_->setVisible(false);
  patch_overlay_->onConnect = [this](const vita_mod::Cable& c) { connectPatch(c); };
  patch_overlay_->onContext = [this](Point<int> point, std::vector<vita_mod::Cable> matches) {
    showPatchContext(point, std::move(matches));
  };
  patch_overlay_->onDragScroll = [this](Point<int> point) { scrollForPatchDrag(point); };
  setOpaque(false);''')
replace(p, '  if (button->getName().endsWith("_rack_present")) updateRackVisibility();', '''  if (button->getName().endsWith("_rack_present") && !setting_patch_values_) {
    if (patch_mode_) {
      for (int i=0;i<vital::kNumOscillators;++i)
        if (button==oscillator_presence_[i].get()) editPatchSlot(vita_mod::audioModule(vita_mod::Kind::Oscillator,i),button->getToggleState());
      for (int i=0;i<vital::kNumFilters;++i)
        if (button==filter_presence_[i].get()) editPatchSlot(vita_mod::audioModule(vita_mod::Kind::Filter,i),button->getToggleState());
    }
    updateRackVisibility();
  }''')
replace(p, '  SynthSection::setAllValues(controls);\n  updateRackVisibility();', '''  setting_patch_values_ = true;
  SynthSection::setAllValues(controls);
  setting_patch_values_ = false;
  refreshPatchMode();
  updateRackVisibility();''')
replace(p, '  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(), filter_viewport_.getWidth(), dontSendNotification);\n  repaintBackground();',
           '  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(), filter_viewport_.getWidth(), dontSendNotification);\n  refreshPatchOverlay();\n  repaintBackground();')
replace(p, '  filter_viewport_.setBounds(0, filter_y, getWidth(), filter_height);', '''  int patch_width = std::max(64, getWidth()/9);
  int filter_rack_width = std::max(1,getWidth()-patch_width-padding);
  filter_viewport_.setBounds(0, filter_y, filter_rack_width, filter_height);
  if (patch_mode_button_) {
    patch_mode_button_->setBounds(filter_rack_width+padding,filter_y,patch_width,heading);
    patch_panel_ = Rectangle<int>(filter_rack_width+padding,filter_y+heading+padding,
                                 patch_width,std::max(1,filter_height-heading-padding));
  }
  if (patch_overlay_) patch_overlay_->setBounds(getLocalBounds());''')
replace(p, '  int filter_width = std::max((getWidth() - padding) / 2, knob * 5);',
           '  int filter_width = std::max((filter_rack_width - padding) / 2, knob * 5);')
replace(p, '  int total_filter = std::max(getWidth(), x - padding);',
           '  int total_filter = std::max(filter_rack_width, x - padding);')
replace(p, '  filter_scroll_->setBounds(0, filter_y + filter_height + 1, getWidth(), scroll - 2);',
           '  filter_scroll_->setBounds(0, filter_y + filter_height + 1, filter_rack_width, scroll - 2);')
replace(p, '  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(), getWidth(), dontSendNotification);',
           '  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(), filter_rack_width, dontSendNotification);')
replace(p, '  laying_out_ = false;\n  SynthSection::resized();', 
           '  laying_out_ = false;\n  SynthSection::resized();\n  refreshPatchOverlay();')
replace(p, '  if (isShowing()) {\n    for (int i = 0; i < vital::kNumOscillators; ++i)',
           '  if (isShowing()) {\n    refreshPatchMode();\n    for (int i = 0; i < vital::kNumOscillators; ++i)')
# Append separate code kept in a repo file for review.
write(p, read(p) + "\n" + (Path(__file__).resolve().parent / "modular" / "audio_patch_rack_impl.inc").read_text(encoding="utf-8"))


# Milestone 4b: cable appearance settings independent of synth state.
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, '    void showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches);',
           '    void showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches);\n    void showCableSettings();')
replace(p, '    std::unique_ptr<OpenGlToggleButton> patch_mode_button_;',
           '    std::unique_ptr<OpenGlToggleButton> patch_mode_button_, cable_settings_button_;')
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '  patch_overlay_ = std::make_unique<AudioPatchOverlay>();', '''  cable_settings_button_ = std::make_unique<OpenGlToggleButton>("Cable settings");
  cable_settings_button_->setLookAndFeel(TextLookAndFeel::instance());
  cable_settings_button_->setText("CABLES");
  cable_settings_button_->setTooltip("Cable style and opacity settings");
  cable_settings_button_->setClickingTogglesState(false);
  addAndMakeVisible(cable_settings_button_.get());
  addOpenGlComponent(cable_settings_button_->getGlComponent());
  cable_settings_button_->onClick = [this] { showCableSettings(); };
  patch_overlay_ = std::make_unique<AudioPatchOverlay>();''')
replace(p, '    patch_panel_ = Rectangle<int>(filter_rack_width+padding,filter_y+heading+padding,\n                                 patch_width,std::max(1,filter_height-heading-padding));',
           '''    if(cable_settings_button_)
      cable_settings_button_->setBounds(filter_rack_width+padding,filter_y+filter_height-heading,patch_width,heading);
    patch_panel_ = Rectangle<int>(filter_rack_width+padding,filter_y+heading+padding,
                                 patch_width,std::max(1,filter_height-2*(heading+padding)));''')

# Milestone 4b: generator-to-oscillator amplitude modulation.
p = "src/synthesis/modules/oscillator_execution_plan.h"
replace(p, '      int second_dependency = -1;', '      int second_dependency = -1;\n      int amplitude_dependency = -1;')
replace(p, '!ready(nodes[i].second_dependency)) continue;', '!ready(nodes[i].second_dependency) ||\n              !ready(nodes[i].amplitude_dependency)) continue;')
p = "src/synthesis/modules/producers_module.cpp"
replace(p, '    using Plan = OscillatorExecutionPlan<kNumOscillators>;',
           '''    vita_mod::AudioPlan routing;
    if (audio_routing_) routing = *audio_routing_;
    using Plan = OscillatorExecutionPlan<kNumOscillators>;''')
replace(p, '      if (!nodes[i].active) continue;', '''      if (!nodes[i].active) continue;
      int am_source = routing.amplitudeSource(i);
      if (routing.explicitRouting() && am_source >= 0 && am_source < kNumOscillators)
        nodes[i].amplitude_dependency = am_source;''')
replace(p, '    for (std::size_t i = 0; i < plan.count; ++i)\n      getLocalProcessor(oscillators_[plan.order[i]])->process(num_samples);',
           '''    for (std::size_t i = 0; i < plan.count; ++i) {
      int dest = plan.order[i];
      getLocalProcessor(oscillators_[dest])->process(num_samples);
      int source = routing.amplitudeSource(dest);
      if (!routing.explicitRouting() || source < 0) continue;
      // The output jack is the post-level stereo signal. Apply it at sample
      // rate to the destination gain, retaining its existing knob/automation.
      const poly_float* modulation = source == kNumOscillators ?
          sampler_->output(SampleModule::kLevelled)->buffer :
          oscillators_[source]->output(OscillatorModule::kLevelled)->buffer;
      poly_float* levelled = oscillators_[dest]->output(OscillatorModule::kLevelled)->buffer;
      float depth = routing.amplitudeDepth(dest);
      for (int n = 0; n < num_samples; ++n)
        levelled[n] = levelled[n] * (poly_float(1.0f) + utils::clamp(modulation[n],-1.0f,1.0f)*depth);
    }''')
replace(p, '    vita_mod::AudioPlan routing;\n    if (audio_routing_) routing = *audio_routing_;\n    static_assert',
           '    static_assert')
p = "src/interface/editor_sections/oscillator_section.h"
replace(p, '    Point<int> audioJackPoint() const;', '    Point<int> audioJackPoint() const;\n    Rectangle<int> audioLevelBounds() const;')
p = "src/interface/editor_sections/oscillator_section.cpp"
replace(p, '#include "oscillator_section.h"', '#include "oscillator_section.h"\n#include "cable_geometry.h"')
replace(p, 'void OscillatorSection::setCableRoutingMode(bool enabled) {',
           'Rectangle<int> OscillatorSection::audioLevelBounds() const {\n  // Match OpenGlSlider::setSliderDisplayValues, not the control hit rectangle.\n  auto ring = vita_mod::knobRing(float(level_->getX()),float(level_->getY()),float(level_->getWidth()),float(level_->getHeight()),\n      level_->findValue(Skin::kKnobOffset),level_->findValue(Skin::kKnobArcSize),\n      level_->getKnobSizeScale(),level_->findValue(Skin::kKnobArcThickness));\n  return Rectangle<float>(ring.center.x-ring.radius,ring.center.y-ring.radius,ring.radius*2.f,ring.radius*2.f).getSmallestIntegerContainer();\n}\n\nvoid OscillatorSection::setCableRoutingMode(bool enabled) {')

# Milestone 4b UI regression: real rotary arc geometry and native depth flyout.
write("src/interface/editor_sections/patch_depth_dial.h",
      (Path(__file__).resolve().parent / "modular" / "patch_depth_dial.h").read_text(encoding="utf-8"))
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, '#include "audio_patch_overlay.h"', '#include "audio_patch_overlay.h"\n#include "patch_depth_dial.h"')
replace(p, 'public ScrollBar::Listener {', 'public ScrollBar::Listener, private Timer {')
replace(p, '    void showCableSettings();', '''    void showCableSettings();
    void timerCallback() override;
    void hidePatchDepth();
    void setPatchDepth(float depth);
    void showPatchDepthContext();
    std::unique_ptr<PatchDepthDial> patch_depth_dial_;
    vita_mod::Cable depth_cable_;
    bool depth_editing_=false, depth_syncing_=false;
    int depth_grace_=0;''')
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '  patch_overlay_->setVisible(false);', '''  patch_overlay_->setVisible(false);
  patch_depth_dial_ = std::make_unique<PatchDepthDial>();
  addAndMakeVisible(patch_depth_dial_.get());
  addOpenGlComponent(patch_depth_dial_->getQuadComponent());
  patch_depth_dial_->showDial(false);
  patch_depth_dial_->onDepthChanged = [this](float depth) {
    if(!depth_syncing_) setPatchDepth(depth);
  };
  patch_depth_dial_->onDragStart = [this] { depth_editing_=true; };
  patch_depth_dial_->onDragEnd = [this] { depth_editing_=false; depth_grace_=7; };
  patch_depth_dial_->onContext = [this] { showPatchDepthContext(); };''')
replace(p, 'SynthesisInterface::~SynthesisInterface() {', 'SynthesisInterface::~SynthesisInterface() {\n  stopTimer();')

# Milestone 4c: independent sample-rate pitch and phase paths in oscillator DSP.
p = "src/synthesis/producers/synth_oscillator.h"
replace(p, '      void setFirstOscillatorOutput(Output* oscillator)', '''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        patch_pitch_=pitch; patch_pitch_amount_=semitones;
        patch_phase_=phase; patch_phase_amount_=cycles;
      }
      void setFirstOscillatorOutput(Output* oscillator)''')
replace(p, '      std::shared_ptr<Output> phase_inc_buffer_;', '''      const poly_float* patch_pitch_=nullptr;
      const poly_float* patch_phase_=nullptr;
      float patch_pitch_amount_=0.f, patch_phase_amount_=0.f;
      std::shared_ptr<Output> phase_inc_buffer_;''')
p = "src/synthesis/producers/synth_oscillator.cpp"
replace(p, '      poly_float shift_phase = utils::mod(phase_buffer[i]) - 0.5f;', '''      poly_float phase_control = phase_buffer[i];
      if(patch_phase_ && patch_phase_amount_!=0.f) {
        phase_control += utils::clamp(patch_phase_[i],-1.f,1.f)*patch_phase_amount_;
        phase_control = utils::maskLoad(phase_control,phase_control + 1.f,poly_float::lessThan(phase_control,0.f));
      }
      poly_float shift_phase = utils::mod(phase_control) - 0.5f;''')
replace(p, '      poly_float frequency = base_frequency * futils::midiOffsetToRatio(midi - base_midi);', '''      if(patch_pitch_ && patch_pitch_amount_!=0.f)
        midi += utils::clamp(patch_pitch_[i],-1.f,1.f)*patch_pitch_amount_;
      poly_float frequency = base_frequency * futils::midiOffsetToRatio(midi - base_midi);''')
# With audio-rate pitch, select the conservative high-frequency wavetable
# for this block rather than using only the final sample.
replace(p, '    poly_float buffer_phase_inc = phase_inc_buffer_->buffer[num_samples - 1] * (1.0f / kPhaseMult);', '''    poly_float buffer_phase_inc = phase_inc_buffer_->buffer[num_samples - 1];
    if(patch_pitch_ && patch_pitch_amount_!=0.f)
      for(int i=0;i<num_samples-1;++i) buffer_phase_inc=utils::max(buffer_phase_inc,phase_inc_buffer_->buffer[i]);
    buffer_phase_inc *= (1.0f / kPhaseMult);''')
p = "src/synthesis/modules/dynamic_oscillator_processor.h"
replace(p, '      void setFirstOscillatorOutput(Output* output)', '''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        core()->setPatchModulation(pitch,semitones,phase,cycles);
      }
      void setFirstOscillatorOutput(Output* output)''')
p = "src/synthesis/modules/oscillator_module.h"
replace(p, '      void silence();', '''      void silence();
      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->setPatchModulation(pitch,semitones,phase,cycles);
      }''')
p = "src/synthesis/modules/oscillator_execution_plan.h"
replace(p, '      int amplitude_dependency = -1;', '      int amplitude_dependency = -1, pitch_dependency = -1, phase_dependency = -1;')
replace(p, '!ready(nodes[i].amplitude_dependency)) continue;', '!ready(nodes[i].amplitude_dependency) || !ready(nodes[i].pitch_dependency) ||\n              !ready(nodes[i].phase_dependency)) continue;')
p = "src/synthesis/modules/producers_module.cpp"
replace(p, '        nodes[i].amplitude_dependency = am_source;', '''        nodes[i].amplitude_dependency = am_source;
      int pitch_source=routing.pitchSource(i), phase_source=routing.phaseSource(i);
      if(routing.explicitRouting() && pitch_source>=0 && pitch_source<kNumOscillators)
        nodes[i].pitch_dependency=pitch_source;
      if(routing.explicitRouting() && phase_source>=0 && phase_source<kNumOscillators)
        nodes[i].phase_dependency=phase_source;''')
replace(p, '      getLocalProcessor(oscillators_[dest])->process(num_samples);', '''      auto signal=[&](int slot)->const poly_float* {
        if(!routing.explicitRouting() || slot<0) return nullptr;
        return slot==kNumOscillators ? sampler_->output(SampleModule::kLevelled)->buffer :
                oscillators_[slot]->output(OscillatorModule::kLevelled)->buffer;
      };
      auto* oscillator=static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[dest]));
      oscillator->setPatchModulation(signal(routing.pitchSource(dest)),
          routing.pitchDepth(dest)*vita_mod::AudioPlan::kPitchDepthSemitones,
          signal(routing.phaseSource(dest)),routing.phaseDepth(dest)*vita_mod::AudioPlan::kPhaseDepthCycles);
      oscillator->process(num_samples);''')
p = "src/interface/editor_sections/oscillator_section.h"
replace(p, '    Rectangle<int> audioLevelBounds() const;', '''    Rectangle<int> audioLevelBounds() const;
    Rectangle<int> audioPitchBounds() const;
    Rectangle<int> audioPhaseBounds() const;''')
p = "src/interface/editor_sections/oscillator_section.cpp"
replace(p, 'void OscillatorSection::setCableRoutingMode(bool enabled) {', '''Rectangle<int> OscillatorSection::audioPitchBounds() const { return transpose_->getBounds(); }
Rectangle<int> OscillatorSection::audioPhaseBounds() const { return phase_->getBounds(); }

void OscillatorSection::setCableRoutingMode(bool enabled) {''')

# Native engine smoke test, called by Windows CI. No GUI or audio device
# required; render actual notes, verify removed slots mute and state restores.
p = "src/standalone/main.cpp"
replace(p, '#include "tuning.h"', '#include "tuning.h"\n#include <cmath>\n#include "modular_patch_graph_test.h"\n#include "modular_patch_codec.h"\n#include "modular_audio_plan_test.h"\n#include "modular_audio_editor_test.h"\n#include "amplitude_test.h"\n#include "pitch_phase_test.h"\n#include "voice_utilities_test.h"\n#include "cable_geometry.h"\n#include "oscillator_execution_plan_test.h"\n#include "synth_oscillator.h"\n#include "sound_engine.h"')
replace(p, '      else if (command.contains(" --help ") || command.contains(" -h ")) {',
        '''      else if (command.contains(" --rack-test ")) {
        struct RackTestSynth : HeadlessSynth {
          using SynthBase::saveToJson;
          using SynthBase::loadFromJson;
        };
        RackTestSynth synth;
        synth.loadInitPreset();
        auto& controls = synth.getControls();
        bool graph_ok = vita_mod::modularPatchGraphSelfTest();
        bool codec_ok = vita_mod::modularPatchCodecSelfTest<json>();
        bool audio_plan_ok = vita_mod::modularAudioPlanSelfTest();
        bool utilities_ok = vita_mod::voiceUtilitiesSelfTest();
        std::cout << "One-sample delay and signed mix: " << (utilities_ok ? "passed" : "failed") << newLine;
        bool audio_editor_ok = vita_mod::modularAudioEditorSelfTest();
        bool view_ok = vita_mod::cableGeometrySelfTest();
        bool am_plan_ok = vita_mod::amplitudeSelfTest();
        bool pitch_phase_ok = vita_mod::pitchPhaseSelfTest();
        std::cout << "Pitch/phase plan and bulk disconnect: " << (pitch_phase_ok ? "passed" : "failed") << newLine;
        std::cout << "Cable styles: " << (view_ok ? "passed" : "failed") << newLine;
        std::cout << "Amplitude modulation plan: " << (am_plan_ok ? "passed" : "failed") << newLine;
        std::cout << "Patch editor legacy conversion and slot edits: " << (audio_editor_ok ? "passed" : "failed") << newLine;
        std::cout << "Compiled modular audio plan: " << (audio_plan_ok ? "passed" : "failed") << newLine;
        std::cout << "Modular patch graph: " << (graph_ok ? "passed" : "failed") << newLine;
        std::cout << "Modular patch snapshot codec: " << (codec_ok ? "passed" : "failed") << newLine;
        bool planner_ok = vital::oscillatorExecutionPlanSelfTest();
        std::cout << (planner_ok ? "Runtime oscillator plan: passed 625 graph configurations" :
                                  "Runtime oscillator plan: failed") << newLine;
        bool ok = controls.count("osc_4_rack_present") && controls.count("filter_2_rack_present");
        if (ok) {
          for (int i = 1; i <= vital::kNumOscillators; ++i)
            controls["osc_" + std::to_string(i) + "_on"]->set(i == 4 ? 1.0f : 0.0f);
          controls["sample_on"]->set(0.0f);
          controls["osc_4_rack_present"]->set(1.0f);
          controls["osc_4_destination"]->set((float)vital::constants::kEffects);
          auto renderPeak = [&]() {
            std::vector<float> audio(8192, 0.0f);
            synth.renderAudioForResynthesis(audio.data(), (int)audio.size(), 60);
            float peak = 0.0f;
            for (float sample : audio) {
              if (!std::isfinite(sample)) return -1.0f;
              peak = std::max(peak, std::abs(sample));
            }
            return peak;
          };
          float audible = renderPeak();
          controls["osc_4_rack_present"]->set(0.0f);
          float muted = renderPeak();
          controls["osc_4_rack_present"]->set(1.0f);
          controls["osc_4_destination"]->set((float)vital::constants::kFilter1);
          controls["filter_1_on"]->set(1.0f);
          controls["filter_1_rack_present"]->set(1.0f);
          float filtered = renderPeak();
          controls["filter_1_rack_present"]->set(0.0f);
          float bypassed = renderPeak();
          auto state = synth.saveToJson();
          controls["osc_4_rack_present"]->set(0.0f);
          bool restored = synth.loadFromJson(state);
          ok = audible > 0.05f && muted >= 0.0f && muted < 0.001f &&
               filtered > 0.05f && bypassed > 0.05f && restored &&
               controls["osc_4_rack_present"]->value() > 0.5f &&
               controls["filter_1_rack_present"]->value() < 0.5f &&
               renderPeak() > 0.05f;
          auto legacy = state;
          legacy["synth_version"] = "1.0.6";
          auto& settings = legacy["settings"];
          settings.erase("osc_4_rack_present");
          settings.erase("osc_4_on");
          settings.erase("filter_1_rack_present");
          while (settings["wavetables"].size() > 3) settings["wavetables"].erase(settings["wavetables"].size() - 1);
          bool legacy_loaded = synth.loadFromJson(legacy);
          ok = ok && legacy_loaded && controls["osc_4_rack_present"]->value() < 0.5f &&
               controls["filter_1_rack_present"]->value() > 0.5f;
          // Previous 1.1.0 patches contain four wavetable slots; extra
          // module parameters must default absent rather than inherit state.
          auto four_slot = state;
          four_slot["synth_version"] = "1.1.0";
          auto& four_settings = four_slot["settings"];
          while (four_settings["wavetables"].size() > 4)
            four_settings["wavetables"].erase(four_settings["wavetables"].size() - 1);
          for (int i = 5; i <= vital::kNumOscillators; ++i) {
            std::string prefix = "osc_" + std::to_string(i) + "_";
            for (auto it = four_settings.begin(); it != four_settings.end();) {
              if (it.key().compare(0, prefix.size(), prefix) == 0) it = four_settings.erase(it);
              else ++it;
            }
            controls[prefix + "rack_present"]->set(1.0f);
          }
          bool four_loaded = synth.loadFromJson(four_slot);
          ok = ok && four_loaded && controls["osc_4_rack_present"]->value() > 0.5f;
          for (int i = 5; i <= vital::kNumOscillators; ++i)
            ok = ok && controls["osc_" + std::to_string(i) + "_rack_present"]->value() < 0.5f;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.0f);
          for (int i = 1; i <= vital::kNumOscillators; ++i)
            controls["osc_" + std::to_string(i) + "_on"]->set(0.0f);
          // Test every newly available physical slot independently.
          for (int i = 5; i <= vital::kNumOscillators; ++i) {
            std::string prefix = "osc_" + std::to_string(i);
            controls[prefix + "_on"]->set(1.0f);
            controls[prefix + "_rack_present"]->set(1.0f);
            controls[prefix + "_destination"]->set((float)vital::constants::kEffects);
            float added = renderPeak();
            controls[prefix + "_rack_present"]->set(0.0f);
            float removed = renderPeak();
            ok = ok && added > 0.05f && removed >= 0.0f && removed < 0.001f;
            std::cout << "OSC" << i << " peak: " << added << ", removed: " << removed << newLine;
            controls[prefix + "_on"]->set(0.0f);
          }
          for (int i = 1; i <= vital::kNumOscillators; ++i) {
            std::string prefix = "osc_" + std::to_string(i);
            controls[prefix + "_on"]->set(1.0f);
            controls[prefix + "_rack_present"]->set(1.0f);
            controls[prefix + "_destination"]->set((float)vital::constants::kEffects);
            controls[prefix + "_level"]->set(0.2f);
          }
          float eight_peak = renderPeak();
          auto eight_state = synth.saveToJson();
          controls["osc_8_rack_present"]->set(0.0f);
          bool eight_restored = synth.loadFromJson(eight_state);
          ok = ok && eight_peak > 0.05f && eight_restored &&
               controls["osc_8_rack_present"]->value() > 0.5f && renderPeak() > 0.05f;
          std::cout << "Eight-core mix/state: " << eight_peak << ", restored: " << eight_restored << newLine;
          // Real audio: independent sources, a mutual FM dependency,
          // cycle recovery, and removal of a modulation source.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.0f);
          for (int i = 1; i <= vital::kNumOscillators; ++i) {
            std::string prefix = "osc_" + std::to_string(i);
            controls[prefix + "_on"]->set(i <= 2 ? 1.0f : 0.0f);
            controls[prefix + "_rack_present"]->set(i <= 2 ? 1.0f : 0.0f);
            controls[prefix + "_destination"]->set((float)vital::constants::kEffects);
            controls[prefix + "_level"]->set(0.7f);
          }
          float independent = renderPeak();
          controls["osc_1_distortion_type"]->set((float)vital::SynthOscillator::kFmOscillatorA);
          controls["osc_2_distortion_type"]->set((float)vital::SynthOscillator::kFmOscillatorA);
          float cyclic = renderPeak();
          controls["osc_2_distortion_type"]->set((float)vital::SynthOscillator::kNone);
          float recovered = renderPeak();
          controls["osc_2_rack_present"]->set(0.0f);
          float absent_source = renderPeak();
          ok = ok && independent > 0.05f && cyclic >= 0.0f && cyclic < 0.001f &&
               recovered > 0.05f && absent_source > 0.05f;
          // Exercise topology changes during the same sustained note as
          // well: no allSoundsOff, preset load, or graph allocation between edits.
          auto* engine = synth.getEngine();
          controls["osc_1_distortion_type"]->set((float)vital::SynthOscillator::kNone);
          controls["osc_2_rack_present"]->set(0.0f);
          engine->allSoundsOff();
          engine->noteOn(60, 0.7f, 0, 0);
          auto livePeak = [&]() {
            float peak = 0.0f;
            // Allow existing gain smoothing to settle; check every sample for
            // finite output and measure the final block without normalization.
            for (int block = 0; block < 64; ++block) {
              engine->process(64);
              const auto* out = engine->output(0)->buffer;
              for (int i = 0; i < 64; ++i) {
                float sample = out[i][0];
                if (!std::isfinite(sample)) return -1.0f;
                if (block == 63) peak = std::max(peak, std::abs(sample));
              }
            }
            return peak;
          };
          float live_before = livePeak();
          unsigned attaches = engine->oscillatorAttachCount(0);
          unsigned detaches = engine->oscillatorDetachCount(0);
          controls["osc_1_rack_present"]->set(0.0f);
          float live_removed = livePeak();
          controls["osc_1_rack_present"]->set(1.0f);
          float live_restored = livePeak();
          bool lifecycle = engine->oscillatorAttachCount(0) > attaches &&
                           engine->oscillatorDetachCount(0) > detaches;
          ok = ok && lifecycle;
          std::cout << "Runtime core detach/reattach: " << (lifecycle ? "passed" : "failed") << newLine;
          engine->allSoundsOff();
          ok = ok && live_before > 0.0001f && live_removed >= 0.0f &&
               live_removed < 0.001f && live_restored > 0.0001f;
          std::cout << "Held-note add/remove: " << live_before << ", " << live_removed
                    << ", " << live_restored << newLine;
          std::cout << "Independent: " << independent << ", FM cycle: " << cyclic
                    << ", recovered: " << recovered << ", absent source: " << absent_source << newLine;
          std::cout << "OSC4 peak: " << audible << ", removed: " << muted
                    << ", filter: " << filtered << ", bypass: " << bypassed << newLine;
          // Exercise the actual compiled audio graph through existing per-voice
          // DSP cores and the separate master/FX buses, not just the planner.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.0f);
          for (int i = 1; i <= vital::kNumOscillators; ++i) {
            std::string prefix = "osc_" + std::to_string(i);
            controls[prefix + "_on"]->set(i == 8 ? 1.0f : 0.0f);
            controls[prefix + "_rack_present"]->set(i == 8 ? 1.0f : 0.0f);
            controls[prefix + "_destination"]->set((float)vital::constants::kEffects);
            controls[prefix + "_level"]->set(0.5f);
          }
          using namespace vita_mod;
          using K = Kind; using S = Scope; using P = PortKind;
          PatchGraph patch;
          auto source = patch.add(testModule(K::Oscillator,S::Voice,"OSC 8","generators","osc_8",{{"out",P::AudioOut}}));
          auto a = patch.add(testModule(K::Filter,S::Voice,"A","filters","filter_1",{{"in",P::AudioIn},{"out",P::AudioOut}}));
          auto b = patch.add(testModule(K::Filter,S::Voice,"B","filters","filter_2",{{"in",P::AudioIn},{"out",P::AudioOut}}));
          auto master = patch.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}}));
          auto fx = patch.add(testModule(K::FxLane,S::Global,"FX 1","destinations","",{{"in",P::AudioIn},{"out",P::AudioOut}}));
          auto edge = [](ModuleId from, ModuleId to) { return Cable{{from,"out"},{to,"in"},1.f}; };
          bool routing_ok = patch.connect(edge(fx,master)) && patch.connect(edge(source,master)) &&
                            synth.setModularAudioGraph(patch.state());
          float direct_peak = renderPeak();
          routing_ok = routing_ok && patch.disconnect(edge(source,master)) && synth.setModularAudioGraph(patch.state());
          float no_cable_peak = renderPeak();
          routing_ok = routing_ok && patch.connect(edge(source,fx)) && synth.setModularAudioGraph(patch.state());
          float fx_peak = renderPeak();
          // Explicit routes can change during the same note without allocating
          // inside render. Destination automation remains a legacy-only feature.
          engine->allSoundsOff();
          engine->noteOn(60, 0.7f, 0, 0);
          float live_fx = livePeak();
          routing_ok = routing_ok && patch.disconnect(edge(source,fx)) && synth.setModularAudioGraph(patch.state());
          float live_no_cable = livePeak();
          routing_ok = routing_ok && patch.connect(edge(source,master)) && synth.setModularAudioGraph(patch.state());
          float live_direct = livePeak();
          // A simultaneous FX and direct route should increase level, not replace
          // the other connection. With FX bypassed these signals are coherent.
          routing_ok = routing_ok && patch.connect(edge(source,fx)) && synth.setModularAudioGraph(patch.state());
          float fanout = livePeak();
          engine->allSoundsOff();

          // Route real audio through both physical filters in each direction.
          // Leave their legacy destination switches unrelated to the patch.
          routing_ok = routing_ok && patch.disconnect(edge(source,master)) && patch.disconnect(edge(source,fx)) &&
                       patch.connect(edge(source,a)) && patch.connect(edge(a,b)) && patch.connect(edge(b,master));
          for (int i=1;i<=2;++i) {
            std::string prefix="filter_"+std::to_string(i);
            controls[prefix+"_rack_present"]->set(1.f);
            controls[prefix+"_on"]->set(1.f);
          }
          routing_ok = routing_ok && synth.setModularAudioGraph(patch.state());
          float serial = renderPeak();
          controls["filter_1_on"]->set(0.f);
          controls["filter_2_on"]->set(0.f);
          float graph_bypass = renderPeak();
          controls["filter_1_on"]->set(1.f);
          controls["filter_2_on"]->set(1.f);
          routing_ok = routing_ok && patch.reorder(b,0,ReorderPolicy::FollowSerialOrder)==EditResult::Changed &&
                       synth.setModularAudioGraph(patch.state());
          float reverse = renderPeak();

          // Real serialized patch restoration, including malformed graph rollback.
          synth.setPresetName("Modular Routing Demo");
          auto graph_state = synth.saveToJson();
          if (command.contains(" --write-modular-demo ")) {
            File demo = File::getCurrentWorkingDirectory().getChildFile("VitaMod-Modular-Routing-Demo.vital");
            routing_ok = routing_ok && demo.replaceWithText(graph_state.dump());
          }
          synth.clearModularAudioGraph();
          bool graph_restored = synth.loadFromJson(graph_state);
          GraphState saved_graph;
          routing_ok = routing_ok && graph_restored && synth.getModularAudioGraph(saved_graph) &&
                       encodePatchGraph<json>(saved_graph)==graph_state["vitamod_audio_graph"] && renderPeak()>0.05f;
          auto malformed = graph_state;
          malformed["vitamod_audio_graph"]["schema"]=99;
          bool malformed_rejected = !synth.loadFromJson(malformed);
          routing_ok = routing_ok && malformed_rejected && synth.getModularAudioGraph(saved_graph) &&
                       encodePatchGraph<json>(saved_graph)==graph_state["vitamod_audio_graph"];
          // A graph-free 1.2.0 preset restores legacy destination authority.
          auto old_graph_state=graph_state;
          old_graph_state.erase("vitamod_audio_graph");
          old_graph_state["synth_version"]="1.2.0";
          routing_ok = routing_ok && synth.loadFromJson(old_graph_state) &&
                       !synth.getModularAudioGraph(saved_graph) && renderPeak()>0.05f;
          routing_ok = routing_ok && synth.setModularAudioGraph(patch.state());
          synth.loadInitPreset();
          routing_ok = routing_ok && !synth.getModularAudioGraph(saved_graph);
          routing_ok = routing_ok && direct_peak>0.05f && no_cable_peak>=0.f && no_cable_peak<0.001f &&
                       fx_peak>0.05f && live_fx>0.0001f && live_no_cable>=0.f && live_no_cable<0.001f &&
                       live_direct>0.0001f && fanout>live_direct*1.5f &&
                       serial>0.05f && graph_bypass>0.05f && reverse>0.05f;
          std::cout << "Modular routing direct/empty/FX: " << direct_peak << ", " << no_cable_peak << ", " << fx_peak << newLine;
          std::cout << "Modular routing live FX/empty/direct/fanout: " << live_fx << ", " << live_no_cable
                    << ", " << live_direct << ", " << fanout << newLine;
          std::cout << "Modular filter routing forward/bypass/reverse: " << serial << ", " << graph_bypass << ", " << reverse << newLine;
          std::cout << "Modular routing preset round-trip: " << (graph_restored && malformed_rejected ? "passed" : "failed") << newLine;
          std::cout << "Modular DSP routing: " << (routing_ok ? "passed" : "failed") << newLine;
          ok = ok && routing_ok;
          // Migrate the old 1.3 graph while the new physical slots are occupied.
          auto previous_graph = graph_state;
          previous_graph["synth_version"] = "1.3.0";
          auto& previous_settings = previous_graph["settings"];
          for (auto it = previous_settings.begin(); it != previous_settings.end();) {
            if (it.key().compare(0,9,"filter_3_")==0 || it.key().compare(0,9,"filter_4_")==0)
              it = previous_settings.erase(it);
            else ++it;
          }
          controls["filter_3_rack_present"]->set(1.f);
          controls["filter_4_rack_present"]->set(1.f);
          bool four_ok = synth.loadFromJson(previous_graph) &&
                         controls["filter_3_rack_present"]->value()<0.5f &&
                         controls["filter_4_rack_present"]->value()<0.5f &&
                         renderPeak()>0.05f;
          // Test actual DSP attenuation through each of the new filter cores,
          // not just nonzero output or a compiled graph.
          auto rawNotePeak = [&]() {
            engine->allSoundsOff();
            engine->noteOn(60,0.7f,0,0);
            float peak=livePeak();
            engine->allSoundsOff();
            return peak;
          };
          PatchGraph chain;
          auto generator=chain.add(testModule(K::Oscillator,S::Voice,"OSC 8","generators","osc_8",{{"out",P::AudioOut}}));
          std::array<ModuleId,4> filters{};
          for (int i=0;i<4;++i) {
            Module m=testModule(K::Filter,S::Voice,"Filter","filters","",{{"in",P::AudioIn},{"out",P::AudioOut}});
            m.name="Filter "+std::to_string(i+1);
            m.host_binding="filter_"+std::to_string(i+1);
            filters[i]=chain.add(m);
            controls[m.host_binding+"_rack_present"]->set(1.f);
            controls[m.host_binding+"_on"]->set(0.f);
            controls[m.host_binding+"_cutoff"]->set(8.f);
            controls[m.host_binding+"_mix"]->set(1.f);
          }
          auto out=chain.add(testModule(K::Master,S::Global,"OUT","destinations","",{{"in",P::AudioIn}}));
          auto chain_link=[&](ModuleId from,ModuleId to){return chain.connect(edge(from,to));};
          auto chain_unlink=[&](ModuleId from,ModuleId to){return chain.disconnect(edge(from,to));};
          for (int i=2;i<4;++i) {
            four_ok=four_ok && chain_link(generator,filters[i]) && chain_link(filters[i],out) &&
                             synth.setModularAudioGraph(chain.state());
            float bypass_peak=rawNotePeak();
            std::string prefix="filter_"+std::to_string(i+1);
            controls[prefix+"_on"]->set(1.f);
            float filtered_peak=rawNotePeak();
            controls[prefix+"_on"]->set(0.f);
            four_ok=four_ok && bypass_peak>0.0001f && filtered_peak>=0.f && filtered_peak<bypass_peak*0.7f;
            std::cout << "Filter " << i+1 << " raw bypass/lowpass: " << bypass_peak << ", " << filtered_peak << newLine;
            four_ok=four_ok && chain_unlink(generator,filters[i]) && chain_unlink(filters[i],out);
          }
          // Non-slot-ordered serial route: 4 -> 2 -> 3 -> 1 -> OUT.
          for (int i=1;i<=4;++i) {
            std::string prefix="filter_"+std::to_string(i);
            controls[prefix+"_on"]->set(1.f);
            controls[prefix+"_cutoff"]->set(100.f);
          }
          four_ok=four_ok && chain_link(generator,filters[3]) && chain_link(filters[3],filters[1]) &&
                           chain_link(filters[1],filters[2]) && chain_link(filters[2],filters[0]) &&
                           chain_link(filters[0],out) && synth.setModularAudioGraph(chain.state());
          float four_serial=renderPeak();
          synth.setPresetName("Four Filter Routing Demo");
          auto four_state=synth.saveToJson();
          if (command.contains(" --write-modular-demo ")) {
            File demo = File::getCurrentWorkingDirectory().getChildFile("VitaMod-Four-Filter-Demo.vital");
            four_ok=four_ok && demo.replaceWithText(four_state.dump());
          }
          // Keep the note on while disconnecting the terminal and restoring it.
          engine->allSoundsOff();
          engine->noteOn(60,0.7f,0,0);
          float chain_before=livePeak();
          four_ok=four_ok && chain_unlink(filters[0],out) && synth.setModularAudioGraph(chain.state());
          float chain_muted=livePeak();
          four_ok=four_ok && chain_link(filters[0],out) && synth.setModularAudioGraph(chain.state());
          float chain_after=livePeak();
          engine->allSoundsOff();
          // Split filter 4 across two branches, then sum at filter 1.
          four_ok=four_ok && chain_unlink(filters[1],filters[2]) && chain_link(filters[3],filters[2]) &&
                           chain_link(filters[1],filters[0]) && synth.setModularAudioGraph(chain.state());
          float four_parallel=renderPeak();
          four_ok=four_ok && synth.loadFromJson(four_state) && synth.getModularAudioGraph(saved_graph) &&
                           encodePatchGraph<json>(saved_graph)==four_state["vitamod_audio_graph"] &&
                           controls["filter_3_rack_present"]->value()>0.5f &&
                           controls["filter_4_rack_present"]->value()>0.5f && renderPeak()>0.05f;
          synth.loadInitPreset();
          four_ok=four_ok && controls["filter_3_rack_present"]->value()<0.5f &&
                           controls["filter_4_rack_present"]->value()<0.5f &&
                           !synth.getModularAudioGraph(saved_graph);
          four_ok=four_ok && four_serial>0.05f && four_parallel>0.05f &&
                           chain_before>0.0001f && chain_muted>=0.f && chain_muted<0.001f &&
                           chain_after>0.0001f;
          std::cout << "Four-filter serial/parallel: " << four_serial << ", " << four_parallel << newLine;
          std::cout << "Four-filter held note: " << chain_before << ", " << chain_muted << ", " << chain_after << newLine;
          std::cout << "Four-filter routing and state: " << (four_ok ? "passed" : "failed") << newLine;
          ok=ok && four_ok;
          // Native audio-rate gain test, including source-only generator,
          // reverse physical slot dependency, signed depth and round trip.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for (int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1 || i==8 ? 1.f : 0.f);
            controls[prefix+"_rack_present"]->set(i==1 || i==8 ? 1.f : 0.f);
            controls[prefix+"_level"]->set(i==8 ? 1.f : .7f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          PatchGraph am;
          auto carrier=am.add(audioModule(Kind::Oscillator,0));
          auto modulator=am.add(audioModule(Kind::Oscillator,7));
          auto am_out=am.add(audioModule(Kind::Master));
          Cable am_cable{{modulator,"out"},{carrier,"level"},0.f};
          bool am_ok=audioConnect(am,carrier,am_out) && am.connect(am_cable) &&
                     synth.setModularAudioGraph(am.state());
          auto measurePeak=[&]() {
            engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
            float settled=livePeak(), peak=0.f;
            for(int block=0;block<64;++block) {
              engine->process(64);
              const auto* buffer=engine->output(0)->buffer;
              for(int n=0;n<64;++n) {
                float sample=buffer[n][0];
                if(!std::isfinite(sample)) return -1.f;
                peak=std::max(peak,std::abs(sample));
              }
            }
            engine->allSoundsOff();
            return settled<0.f ? -1.f : peak;
          };
          float am_zero=measurePeak();
          am_ok=am_ok && am.setDepth(am_cable.from,am_cable.to,1.f) && synth.setModularAudioGraph(am.state());
          float am_positive=measurePeak();
          am_ok=am_ok && am.setDepth(am_cable.from,am_cable.to,-1.f) && synth.setModularAudioGraph(am.state());
          float am_negative=measurePeak();
          auto am_state=synth.saveToJson();
          am_ok=am_ok && synth.loadFromJson(am_state) && synth.getModularAudioGraph(saved_graph) &&
                encodePatchGraph<json>(saved_graph)==am_state["vitamod_audio_graph"];
          controls["osc_8_on"]->set(0.f);
          float am_off=measurePeak();
          am_ok=am_ok && am_zero>0.0001f && am_positive>0.f && am_negative>0.f &&
                std::max(am_positive,am_negative)>am_zero*1.01f &&
                std::abs(am_off-am_zero)<am_zero*.15f;
          std::cout << "Audio-rate gain baseline/positive/negative/source off: " << am_zero << ", "
                    << am_positive << ", " << am_negative << ", " << am_off << newLine;
          std::cout << "Audio-rate modulation DSP and state: " << (am_ok ? "passed" : "failed") << newLine;
          ok=ok && am_ok;
          // Frequency/phase changes may leave peak amplitude nearly unchanged.
          // Measure normalized first-difference energy on sustained notes, with
          // an inaudible source two octaves above the carrier.
          controls["osc_8_on"]->set(1.f);
          controls["osc_8_transpose"]->set(24.f);
          PatchGraph pm;
          auto pm_carrier=pm.add(audioModule(Kind::Oscillator,0));
          auto pm_source=pm.add(audioModule(Kind::Oscillator,7));
          auto pm_out=pm.add(audioModule(Kind::Master));
          bool pm_ok=audioConnect(pm,pm_carrier,pm_out) && synth.setModularAudioGraph(pm.state());
          auto motion=[&]() {
            engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
            float settled=livePeak(); double sum=0.0, delta=0.0; float prev=0.f;
            for(int block=0;block<128;++block) {
              engine->process(64);
              const auto* buffer=engine->output(0)->buffer;
              for(int n=0;n<64;++n) {
                float sample=buffer[n][0];
                if(!std::isfinite(sample)) return -1.0;
                sum+=double(sample)*sample;
                if(block||n) { double diff=sample-prev; delta+=diff*diff; }
                prev=sample;
              }
            }
            engine->allSoundsOff();
            return sum>1e-9 && settled>=0 ? delta/sum : -1.0;
          };
          double baseline=motion();
          Cable pitch_cable{{pm_source,"out"},{pm_carrier,"pitch"},1.f};
          Cable phase_cable{{pm_source,"out"},{pm_carrier,"phase"},1.f};
          pm_ok=pm_ok && pm.connect(pitch_cable) && synth.setModularAudioGraph(pm.state());
          double pitch_motion=motion();
          pm_ok=pm_ok && pm.disconnect(pitch_cable) && pm.connect(phase_cable) && synth.setModularAudioGraph(pm.state());
          double phase_motion=motion();
          auto pm_state=synth.saveToJson();
          pm_ok=pm_ok && synth.loadFromJson(pm_state) && synth.getModularAudioGraph(saved_graph) &&
                 encodePatchGraph<json>(saved_graph)==pm_state["vitamod_audio_graph"];
          pm_ok=pm_ok && pm.connect(pitch_cable) && synth.setModularAudioGraph(pm.state());
          double both_motion=motion();
          controls["osc_8_on"]->set(0.f);
          double source_off=motion();
          pm_ok=pm_ok && baseline>0.0 && pitch_motion>0.0 && phase_motion>0.0 && both_motion>0.0 &&
                 std::abs(pitch_motion-baseline)>baseline*.01 &&
                 std::abs(phase_motion-baseline)>baseline*.01 &&
                 std::abs(source_off-baseline)<baseline*.15;
          std::cout << "Pitch/phase normalized motion baseline/pitch/phase/both/off: " << baseline << ", "
                    << pitch_motion << ", " << phase_motion << ", " << both_motion << ", " << source_off << newLine;
          std::cout << "Audio-rate pitch and phase DSP and state: " << (pm_ok ? "passed" : "failed") << newLine;
          ok=ok && pm_ok;
        }
        ok = ok && planner_ok && graph_ok && codec_ok && audio_plan_ok && audio_editor_ok && utilities_ok && view_ok && am_plan_ok && pitch_phase_ok;
        std::cout << (ok ? "VitaMod rack self-test passed" : "VitaMod rack self-test failed") << newLine;
        setApplicationReturnValue(ok ? 0 : 1);
        quit();
      }
      else if (command.contains(" --help ") || command.contains(" -h ")) {''')

# Eight stable macro parameters. Rack order is presentation metadata, never a
# renumbering of automation or source names. Older patches reveal their four macros.
for file in ["macro_rack_order.h", "macro_rack_test.h"]:
    write("src/common/" + file, (Path(__file__).parent / "modular" / file).read_text())
p = "src/common/synth_constants.h"
replace(p, "constexpr int kNumMacros = 4;", "constexpr int kNumMacros = 8;")
p = "src/common/synth_parameters.cpp"
anchor = '    { "pitch_bend_range",'
extra = "".join(f'''    {{ "macro_control_{i}", 0x010800, 0.0, 1.0, 0.0, 0.0, 1.0,
      ValueDetails::kLinear, false, "", "Macro {i}", nullptr }},
''' for i in range(5,9))
replace(p, anchor, extra + anchor)
p = "src/common/synth_base.h"
replace(p, "    String getMacroName(int index);", '''    String getMacroName(int index);
    String getMacroRackOrder() const {
      auto it = save_info_.find("vitamod_macro_order");
      return it == save_info_.end() ? String() : it->second;
    }
    void setMacroRackOrder(const String& order) { save_info_["vitamod_macro_order"] = order; }''')
p = "src/common/load_save.cpp"
replace(p, '  data["settings"] = settings_data;', '''  data["vitamod_macro_order"] = synth->getMacroRackOrder().toStdString();
  data["settings"] = settings_data;''')
replace(p, "void LoadSave::loadSaveState(std::map<std::string, String>& state, json data) {", '''void LoadSave::loadSaveState(std::map<std::string, String>& state, json data) {
  state["vitamod_macro_order"] = data.count("vitamod_macro_order") && data["vitamod_macro_order"].is_string()
      ? String(data["vitamod_macro_order"].get<std::string>()) : String("1234");''')
replace(p, "void LoadSave::initSaveInfo(std::map<std::string, String>& save_info) {", '''void LoadSave::initSaveInfo(std::map<std::string, String>& save_info) {
  save_info["vitamod_macro_order"] = "";''')
# Compact, unlimited-by-the-two-row-legacy-tab geometry for macro sources.
p = "src/interface/editor_components/modulation_button.h"
replace(p, "    Rectangle<int> getModulationAreaBounds();", '''    Rectangle<int> getModulationAreaBounds();
    void setCompactRows(bool compact) { compact_rows_ = compact; }
    void setDrawSourceLabel(bool draw) { draw_source_label_ = draw; }
    bool isCompactRows() const { return compact_rows_; }
    int compactHeight(int width, int connections) const;''')
replace(p, "    String text_override_;", "    bool compact_rows_ = false;\n    bool draw_source_label_ = true;\n    String text_override_;")
p = "src/interface/editor_components/modulation_button.cpp"
replace(p, '#include "modulation_button.h"', '#include "modulation_button.h"\n#include "macro_rack_order.h"')
replace(p, "  int y = all_bounds.getY() + all_bounds.getHeight() - width * (row + 1);", '''  int y = compact_rows_ ? all_bounds.getY() + width * row :
                          all_bounds.getY() + all_bounds.getHeight() - width * (row + 1);''')
replace(p, "Rectangle<int> ModulationButton::getModulationAreaBounds() {", '''int ModulationButton::compactHeight(int width, int connections) const {
  auto* section = findParentComponentOfClass<SynthSection>();
  int margin = section ? (int)section->findValue(Skin::kWidgetMargin) : 0;
  int meter = 1 + std::max(7, (int)(std::round(width * kMeterAreaRatio / 2.0f) * 2));
  int cell = std::max(1, (width - meter - 2 * margin) / kModulationKnobColumns);
  return (int)(kFontAreaHeightRatio * width) + cell * vita_mod::macroRows(connections) + margin;
}

Rectangle<int> ModulationButton::getModulationAreaBounds() {''')
replace(p, "  int max_widget_height = ceilf(widget_width * 2.0f / 3.0f);", '''  if (compact_rows_)
    return Rectangle<int>(widget_x, (int)(kFontAreaHeightRatio * getWidth()),
                          widget_width, std::max(0, height - (int)(kFontAreaHeightRatio * getWidth()) - widget_margin));
  int max_widget_height = ceilf(widget_width * 2.0f / 3.0f);''')
replace(p, "  g.drawText(text, meter_bounds.getRight(), 0, width - meter_bounds.getRight(),\n             font_area_height, Justification::centred);", '''  if (draw_source_label_)
    g.drawText(text, meter_bounds.getRight(), 0, width - meter_bounds.getRight(),
               font_area_height, Justification::centred);''')
p = "src/interface/editor_sections/modulation_manager.cpp"
replace(p, '''    slider->setVisible(showingInParents(modulation_button) && fullyVisibleInViewport(modulation_button));
    Point<int> point = getLocalPoint(modulation_button, Point<int>(0, 0));
    slider->setBounds(modulation_button->getModulationAmountBounds(i, total_connections) + point);''', '''    Point<int> point = getLocalPoint(modulation_button, Point<int>(0, 0));
    auto bounds = modulation_button->getModulationAmountBounds(i, total_connections) + point;
    bool visible = fullyVisibleInViewport(modulation_button);
    if (modulation_button->isCompactRows())
      if (auto* viewport = modulation_button->findParentComponentOfClass<Viewport>())
        visible = getLocalArea(viewport, viewport->getLocalBounds()).contains(bounds);
    slider->setBounds(bounds);
    slider->setVisible(showingInParents(modulation_button) && visible);''')
# Compact controls temporarily use the normal overflow callout until the next
# layout pass grows their row count; this avoids overlapping unrelated controls.
p = "src/interface/editor_sections/macro_knob_section.h"
replace(p, "class MacroLabel;", "class SynthBase;\nclass MacroLabel;")
replace(p, "class MacroKnobSection : public SynthSection {", "class MacroKnobSection : public SynthSection, private Timer, public ScrollBar::Listener {")
replace(p, "    MacroKnobSection(String name);", "    MacroKnobSection(String name, SynthBase* synth);")
replace(p, "    void resized() override;", '''    void resized() override;
    void reset() override;
    void paintChildrenShadows(Graphics&) override { }
    void scrollBarMoved(ScrollBar*, double position) override;

  private:
    class MacroViewport : public Viewport {
      public:
        std::function<void()> onScroll;
        void visibleAreaChanged(const Rectangle<int>& area) override {
          Viewport::visibleAreaChanged(area);
          if (onScroll) onScroll();
        }
    };
    void timerCallback() override;
    void refresh();
    void scrolled();
    void addMacro();
    void moveMacro(int slot, Point<int> screen);
    void dragMacro(Point<int> screen);
    void removeMacro(int slot);
    void saveOrder();
    SynthBase* synth_;
    Component content_;
    MacroViewport viewport_;
    std::unique_ptr<OpenGlScrollBar> scroll_;
    std::unique_ptr<OpenGlToggleButton> add_;
    std::vector<int> order_;
    int counts_[vital::kNumMacros] = {};
    bool laying_out_ = false;
    bool editing_ = false;''')
p = "src/interface/editor_sections/macro_knob_section.cpp"
replace(p, '#include "macro_knob_section.h"', '''#include "macro_knob_section.h"
#include "full_interface.h"
#include "macro_rack_order.h"
#include "text_look_and_feel.h"''')
replace(p, "class SingleMacroSection :", '''class MacroGrabHandle : public OpenGlImageComponent {
 public:
    MacroGrabHandle() : OpenGlImageComponent("Reorder macro") {
      setInterceptsMouseClicks(true, false);
      setMouseCursor(MouseCursor::DraggingHandCursor);
    }
    std::function<void(Point<int>)> onDrag, onDrop;
    std::function<void(const MouseEvent&)> onContext;
    void paint(Graphics& g) override {
      float w = (float)getWidth(), h = (float)getHeight();
      Path shape;
      shape.startNewSubPath(0, 0); shape.lineTo(w, h * .19f);
      shape.lineTo(w, h * .81f); shape.lineTo(0, h); shape.closeSubPath();
      g.setColour(findColour(Skin::kWidgetBackground, true));
      g.fillPath(shape);
      g.setColour(findColour(Skin::kBodyText, true).withAlpha(.65f));
      float d = std::max(1.5f, w * .16f);
      for (int x=0; x<2; ++x)
        for (int y=0; y<3; ++y)
          g.fillEllipse(w * .26f + x * d * 1.6f, h * .5f + (y-1)*d*1.6f-d/2, d,d);
    }
    void mouseDown(const MouseEvent& e) override {
      if (e.mods.isPopupMenu() && onContext) onContext(e);
    }
    void mouseDrag(const MouseEvent& e) override {
      if (!e.mods.isPopupMenu() && onDrag) onDrag(e.getScreenPosition());
    }
    void mouseUp(const MouseEvent& e) override {
      if (e.mouseWasDraggedSinceMouseDown() && !e.mods.isPopupMenu() && onDrop)
        onDrop(e.getScreenPosition());
    }
};

class SingleMacroSection :''')
replace(p, '      macro_source_->overrideText("");', '''      macro_source_->overrideText("");
      macro_source_->setCompactRows(true);
      macro_source_->setDrawSourceLabel(false);
      grab_ = std::make_unique<MacroGrabHandle>();
      addOpenGlComponent(grab_.get());''')
replace(p, "    void resized() override {\n      int knob_height = getHeight() / 2;", '''    MacroGrabHandle* grab() { return grab_.get(); }
    int totalHeight(int width, int connections) {
      return std::max(1, (int)getKnobSectionHeight()) + macro_source_->compactHeight(width, connections);
    }
    void resized() override {
      int knob_height = std::max(1, (int)getKnobSectionHeight());''')
replace(p, "      macro_source_->setFontSize(0);", "      macro_source_->setFontSize(findValue(Skin::kLabelHeight));")
replace(p, "      macro_label_->setBounds(getLabelBackgroundBounds(macro_knob_.get()));", '''      auto source_bounds = macro_source_->getBounds();
      int meter_right = macro_source_->getMeterBounds().getRight();
      macro_label_->setBounds(meter_right, source_bounds.getY(), width - meter_right,
                              (int)(ModulationButton::kFontAreaHeightRatio * width));
      int handle_width = std::max(8, width / 6);
      int handle_height = std::max(15, knob_height / 2);
      grab_->setBounds(0, (knob_height - handle_height) / 2, handle_width, handle_height);
      grab_->toFront(false);
      grab_->redrawImage(true);''')
replace(p, "      drawLabelBackgroundForComponent(g, macro_knob_.get());", "      // Name is rendered above the compact modulation row.")
replace(p, "    int index_;", "    std::unique_ptr<MacroGrabHandle> grab_;\n    int index_;")
# Replace only the rack implementation; keep the original knob, label editor,
# modulation source, and automation registration above.
s=read(p)
start=s.index("MacroKnobSection::MacroKnobSection(")
write(p,s[:start]+'''MacroKnobSection::MacroKnobSection(String name, SynthBase* synth) : SynthSection(name), synth_(synth) {
  setWantsKeyboardFocus(true);
  addAndMakeVisible(viewport_);
  viewport_.setViewedComponent(&content_, false);
  viewport_.setScrollBarsShown(false, false, true, false);
  viewport_.onScroll = [this] { scrolled(); };
  scroll_ = std::make_unique<OpenGlScrollBar>();
  scroll_->setShrinkLeft(true);
  addAndMakeVisible(scroll_.get());
  addOpenGlComponent(scroll_->getGlComponent());
  scroll_->addListener(this);
  for (int i = 0; i < vital::kNumMacros; ++i) {
    macros_[i] = std::make_unique<SingleMacroSection>(name + String(i), i);
    auto* macro = macros_[i].get();
    addSubSection(macro);
    content_.addAndMakeVisible(macro);
    macro->setVisible(false);
    auto* grab = macro->grab();
    grab->onDrag = [this](Point<int> screen) { dragMacro(screen); };
    grab->onDrop = [this,i](Point<int> screen) { moveMacro(i, screen); };
    grab->onContext = [this,grab,i](const MouseEvent& e) {
      PopupItems options;
      options.addItem(1, "Remove macro");
      showPopupSelector(grab, e.getPosition(), options, [this,i](int id) {
        if (id == 1) removeMacro(i);
      });
    };
  }
  add_ = std::make_unique<OpenGlToggleButton>("+ MACRO");
  add_->setText("+ MACRO");
  add_->setLookAndFeel(TextLookAndFeel::instance());
  add_->setClickingTogglesState(false);
  addOpenGlComponent(add_->getGlComponent());
  content_.addAndMakeVisible(add_.get());
  add_->onClick = [this] { addMacro(); };
  setSkinOverride(Skin::kMacro);
  startTimerHz(12);
}

MacroKnobSection::~MacroKnobSection() {
  stopTimer();
  viewport_.onScroll = {};
  scroll_->removeListener(this);
  viewport_.setViewedComponent(nullptr,false);
}

void MacroKnobSection::saveOrder() {
  synth_->setMacroRackOrder(String(vita_mod::encodeMacroOrder(order_)));
}

void MacroKnobSection::refresh() {
  if (!synth_ || editing_) return;
  auto next = vita_mod::decodeMacroOrder(synth_->getMacroRackOrder().toStdString());
  bool changed = next != order_;
  for (int i=0;i<vital::kNumMacros;++i) {
    std::string name = "macro_control_" + std::to_string(i+1);
    int connections = (int)synth_->getSourceConnections(name).size();
    if (counts_[i] != connections) { changed = true; counts_[i] = connections; }
    if ((connections || synth_->getNumModulations(name) || synth_->getControls().at(name)->value() != 0.0f) &&
        std::find(next.begin(),next.end(),i)==next.end()) next.push_back(i);
  }
  changed = changed || next != order_;
  if (!changed) return;
  order_ = std::move(next);
  saveOrder();
  resized();
  scrolled();
}

void MacroKnobSection::timerCallback() {
  if (isShowing() && !ModifierKeys::getCurrentModifiersRealtime().isAnyMouseButtonDown()) refresh();
}

void MacroKnobSection::reset() {
  SynthSection::reset();
  refresh();
}

void MacroKnobSection::addMacro() {
  refresh();
  int slot = vita_mod::nextMacroSlot(order_);
  if (slot < 0) return;
  order_.push_back(slot);
  saveOrder();
  resized();
  viewport_.setViewPosition(0, macros_[slot]->getY());
  scrolled();
}

void MacroKnobSection::dragMacro(Point<int> screen) {
  auto p = viewport_.getLocalPoint(nullptr,screen);
  int edge = std::max(10, viewport_.getHeight()/12);
  if (p.y < edge) viewport_.setViewPosition(0,viewport_.getViewPositionY()-edge/2);
  else if (p.y > viewport_.getHeight()-edge)
    viewport_.setViewPosition(0,viewport_.getViewPositionY()+edge/2);
}

void MacroKnobSection::moveMacro(int slot, Point<int> screen) {
  auto it = std::find(order_.begin(),order_.end(),slot);
  if (it == order_.end()) return;
  int y = content_.getLocalPoint(nullptr, screen).y;
  auto next = order_;
  next.erase(std::find(next.begin(),next.end(),slot));
  auto dest = std::find_if(next.begin(),next.end(),[&](int i) {
    return y < macros_[i]->getBounds().getCentreY();
  });
  next.insert(dest,slot);
  if (next == order_) return;
  order_ = std::move(next);
  saveOrder();
  resized();
  scrolled();
}

void MacroKnobSection::removeMacro(int slot) {
  auto it = std::find(order_.begin(),order_.end(),slot);
  if (it == order_.end()) return;
  auto* gui = findParentComponentOfClass<SynthGuiInterface>();
  if (!gui) return;
  editing_ = true;
  std::string name = "macro_control_" + std::to_string(slot+1);
  while (true) {
    auto connections = synth_->getSourceConnections(name);
    if (connections.empty()) break;
    gui->disconnectModulation(connections.front());
    if (synth_->getSourceConnections(name).size() >= connections.size()) break;
  }
  while (true) {
    auto connections = synth_->getDestinationConnections(name);
    if (connections.empty()) break;
    gui->disconnectModulation(connections.front());
    if (synth_->getDestinationConnections(name).size() >= connections.size()) break;
  }
  synth_->valueChangedInternal(name,0.f);
  macros_[slot]->setValue(name,0.f,dontSendNotification);
  synth_->setMacroName(slot,"MACRO " + String(slot+1));
  macros_[slot]->reset();
  counts_[slot] = 0;
  order_.erase(it);
  saveOrder();
  editing_ = false;
  resized();
  scrolled();
}

void MacroKnobSection::paintBackground(Graphics& g) {
  g.fillAll(findColour(Skin::kBackground,true));
  g.saveState();
  g.reduceClipRegion(viewport_.getBounds());
  for (int slot : order_) {
    auto* macro = macros_[slot].get();
    paintChildShadow(g,macro);
    paintChildBackground(g,macro);
  }
  g.restoreState();
}

void MacroKnobSection::scrolled() {
  if (laying_out_ || !scroll_) return;
  scroll_->setCurrentRange(viewport_.getViewPositionY(),viewport_.getHeight(),dontSendNotification);
  repaintBackground();
  if (auto* parent = findParentComponentOfClass<FullInterface>()) parent->modulationRackScrolled();
}

void MacroKnobSection::scrollBarMoved(ScrollBar*, double position) {
  viewport_.setViewPosition(0,(int)position);
}

void MacroKnobSection::resized() {
  if (getWidth() <= 0 || getHeight() <= 0) return;
  laying_out_ = true;
  int padding = std::max(1,(int)getPadding());
  int scroll_width = std::max(6,(int)findValue(Skin::kLargePadding));
  int width = std::max(1,getWidth()-scroll_width);
  viewport_.setBounds(0,0,width,getHeight());
  scroll_->setBounds(width,0,scroll_width,getHeight());
  scroll_->setColor(findColour(Skin::kLightenScreen,true));
  for (int i=0;i<vital::kNumMacros;++i)
    macros_[i]->setVisible(std::find(order_.begin(),order_.end(),i)!=order_.end());
  int y = 0;
  for (int slot : order_) {
    auto* macro = macros_[slot].get();
    int h = macro->totalHeight(width,counts_[slot]);
    macro->setBounds(0,y,width,h);
    y += h + padding;
  }
  int footer_height = std::max(16,(int)findValue(Skin::kTextButtonHeight));
  add_->setEnabled(order_.size() < vital::kNumMacros);
  add_->setText(order_.size() < vital::kNumMacros ? "+ MACRO" : "FULL");
  add_->setBounds(0,y,width,footer_height);
  content_.setSize(width,std::max(getHeight(),y+footer_height+padding));
  scroll_->setRangeLimits(0,content_.getHeight(),dontSendNotification);
  scroll_->setCurrentRange(viewport_.getViewPositionY(),viewport_.getHeight(),dontSendNotification);
  scroll_->setVisible(content_.getHeight()>viewport_.getHeight());
  laying_out_ = false;
  SynthSection::resized();
}
''')
p = "src/interface/editor_sections/extra_mod_section.cpp"
replace(p, 'std::make_unique<MacroKnobSection>("MACRO")', 'std::make_unique<MacroKnobSection>("MACRO", synth_data->synth)')
replace(p, "  int macro_height = 4 * (2 * knob_section_height - widget_margin + padding) - padding;", '''  int macro_height = std::max(1, getHeight() - 2 * (knob_section_height - widget_margin) - padding);''')
# Clip repaint of scrolled descendants to the entire rack.
p = "src/interface/editor_sections/full_interface.cpp"
replace(p, "  setting_all_values_ = false;\n  repaintSynthesisSection();", """  setting_all_values_ = false;
  if (extra_mod_section_) repaintChildBackground(extra_mod_section_.get());
  repaintSynthesisSection();""")
replace(p, "  if (master_controls_interface_ && master_controls_interface_->isParentOf(child))", '''  if (extra_mod_section_ && extra_mod_section_->isParentOf(child))
    child = extra_mod_section_.get();
  if (master_controls_interface_ && master_controls_interface_->isParentOf(child))''')
replace(p, "void FullInterface::repaintOpenGlBackground(OpenGlComponent* component) {", '''void FullInterface::repaintOpenGlBackground(OpenGlComponent* component) {
  if (extra_mod_section_ && extra_mod_section_->isParentOf(component)) {
    repaintChildBackground(extra_mod_section_.get());
    return;
  }''')
p = "src/standalone/main.cpp"
replace(p, '#include "pitch_phase_test.h"', '#include "pitch_phase_test.h"\n#include "macro_rack_test.h"')
replace(p, '        std::cout << (ok ? "VitaMod rack self-test passed"', '''        bool macro_ok = vita_mod::macroRackTest();
        synth.loadInitPreset();
        macro_ok = macro_ok && synth.getMacroRackOrder().isEmpty() && controls.count("macro_control_8");
        synth.setMacroRackOrder("815");
        synth.setMacroName(7,"SCREAM");
        controls["macro_control_8"]->set(.65f);
        macro_ok = macro_ok && synth.connectModulation("macro_control_8","osc_1_level");
        auto macro_state = synth.saveToJson();
        synth.loadInitPreset();
        macro_ok = macro_ok && synth.loadFromJson(macro_state) && synth.getMacroRackOrder()=="815" &&
          synth.getMacroName(7)=="SCREAM" && std::abs(controls["macro_control_8"]->value()-.65f)<.001f &&
          synth.isSourceConnected("macro_control_8");
        synth.loadInitPreset();
        macro_ok = macro_ok && synth.getMacroRackOrder().isEmpty() && !synth.isSourceConnected("macro_control_8");
        std::cout << "Expandable macro rack state and modulation source: " << (macro_ok ? "passed" : "failed") << newLine;
        ok = ok && macro_ok;
        std::cout << (ok ? "VitaMod rack self-test passed"''')

# 1.9.0: shared animated vertical reordering for macro and oscillator cards.
for file in ["rack_drag_order.h", "rack_drag_test.h"]:
    write("src/common/" + file, (Path(__file__).parent / "modular" / file).read_text())
write("src/interface/editor_sections/rack_drag_ui.h",
      (Path(__file__).parent / "modular" / "rack_drag_ui.h").read_text())
# Put the macro scrollbar in the existing outer gutter, not the card width.
p = "src/interface/editor_sections/full_interface.cpp"
replace(p, "  int x1 = extra_mod_section_->getRight() + padding;", '''  int x1 = extra_mod_section_->getX() + (int)findValue(Skin::kModulationButtonWidth) + padding;''')
replace(p, "extra_mod_width, extra_mod_height);", "extra_mod_width + voice_padding, extra_mod_height);")
replace(p, "  int keyboard_x = extra_mod_section_->getRight() + voice_padding;", "  int keyboard_x = left + extra_mod_width + 2 * voice_padding;")
p = "src/interface/editor_sections/full_interface.h"
replace(p, "    void modulationRackScrolled();", '''    void modulationRackScrolled();
    CriticalSection& rackGraphicsLock() { return open_gl_critical_section_; }''')
p = "src/interface/editor_sections/extra_mod_section.cpp"
replace(p, "  other_modulations_->setBounds(0, macro_height + padding, getWidth(), mod_height);",
        '''  int card_width = std::max(1, getWidth() - (int)findValue(Skin::kLargePadding));
  other_modulations_->setBounds(0, macro_height + padding, card_width, mod_height);''')
p = "src/interface/editor_sections/macro_knob_section.h"
replace(p, '#include "synth_constants.h"', '#include "synth_constants.h"\n#include "rack_drag_ui.h"')
replace(p, "    void moveMacro(int slot, Point<int> screen);", '''    void beginMacroDrag(int slot, Point<int> screen);
    void tickMacroDrag();
    void moveMacro(int slot, Point<int> screen);
    RackDragMotion macro_drag_;
    RackDragBackdrop macro_backing_;''')
p = "src/interface/editor_sections/macro_knob_section.cpp"
s = read(p)
start=s.index("class MacroGrabHandle :")
end=s.index("class SingleMacroSection :",start)
write(p,s[:start]+s[end:])
replace(p, "MacroGrabHandle", "RackGrabHandle", 2)
replace(p, "std::make_unique<RackGrabHandle>()", "std::make_unique<RackGrabHandle>(false)")
# third occurrence is the owned handle
replace(p, "std::unique_ptr<MacroGrabHandle>", "std::unique_ptr<RackGrabHandle>")
replace(p, "  scroll_->addListener(this);\n  for (int i", '''  scroll_->addListener(this);
  addOpenGlComponent(&macro_backing_);
  macro_backing_.lower();
  for (int i''')
replace(p, "    grab->onDrag = [this](Point<int> screen) { dragMacro(screen); };", '''    grab->onStart = [this,i](Point<int> screen) { beginMacroDrag(i,screen); };
    grab->onDrag = [this](Point<int> screen) { dragMacro(screen); };''')
replace(p, "  if (!synth_ || editing_) return;", "  if (!synth_ || editing_ || macro_drag_.active()) return;")
body(p, "void MacroKnobSection::timerCallback()", '''
  if(macro_drag_.active()) {
    if(!isShowing()) {
      macro_drag_.cancel([this](int i){return macros_[i].get();},macro_backing_);
      saveOrder(); resized(); startTimerHz(12); return;
    }
    tickMacroDrag(); return;
  }
  if (isShowing() && !ModifierKeys::getCurrentModifiersRealtime().isAnyMouseButtonDown()) refresh();
''')
replace(p, "void MacroKnobSection::reset() {\n  SynthSection::reset();", '''void MacroKnobSection::reset() {
  bool was_dragging=macro_drag_.active();
  macro_drag_.cancel([this](int i){return macros_[i].get();},macro_backing_);
  startTimerHz(12);
  SynthSection::reset();''')
replace(p, "  SynthSection::reset();\n  refresh();\n}", """  SynthSection::reset();
  refresh();
  if(was_dragging) { resized(); scrolled(); }
}""")
# Replace drag methods with common live motion.
s=read(p)
start=s.index("void MacroKnobSection::dragMacro(")
end=s.index("void MacroKnobSection::removeMacro(",start)
write(p,s[:start]+'''void MacroKnobSection::beginMacroDrag(int slot, Point<int> screen) {
  if(order_.size()<2 || macro_drag_.active()) return;
  auto* parent=findParentComponentOfClass<FullInterface>();
  if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  macro_drag_.begin(slot,screen,content_,macros_[slot].get(),macro_backing_);
  startTimerHz(60);
}

void MacroKnobSection::tickMacroDrag() {
  auto* parent=findParentComponentOfClass<FullInterface>();
  if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  laying_out_=true;
  bool changed=macro_drag_.tick(order_,vital::kNumMacros,std::max(1,(int)getPadding()),
      content_,viewport_,[this](int i){return macros_[i].get();},macro_backing_);
  laying_out_=false;
  if(changed) scrolled();
  if(!macro_drag_.active()) startTimerHz(12);
}

void MacroKnobSection::dragMacro(Point<int> screen) {
  if(!macro_drag_.held()) return;
  macro_drag_.pointer(screen);
}

void MacroKnobSection::moveMacro(int slot, Point<int> screen) {
  if(macro_drag_.slot()!=slot || !macro_drag_.held()) return;
  macro_drag_.pointer(screen);
  tickMacroDrag();
  macro_drag_.release();
  saveOrder();
  if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
  tickMacroDrag();
}

'''+s[end:])
replace(p, "  for (int slot : order_) {\n    auto* macro = macros_[slot].get();\n    paintChildShadow(g,macro);\n    paintChildBackground(g,macro);\n  }", '''  for (int slot : order_) {
    if(slot==macro_drag_.slot()) continue;
    auto* macro = macros_[slot].get();
    paintChildShadow(g,macro);
    paintChildBackground(g,macro);
  }
  if(macro_drag_.active()) {
    auto* macro=macros_[macro_drag_.slot()].get();
    paintChildShadow(g,macro); paintChildBackground(g,macro);
  }''')
replace(p, "  int scroll_width = std::max(6,(int)findValue(Skin::kLargePadding));", "  int scroll_width = std::max(1,(int)findValue(Skin::kLargePadding));")
replace(p, "  scroll_->setBounds(width,0,scroll_width,getHeight());", "  scroll_->setBounds(width+1,0,std::max(1,scroll_width-2),getHeight());")
replace(p, "MacroKnobSection::~MacroKnobSection() {\n  stopTimer();", """MacroKnobSection::~MacroKnobSection() {
  stopTimer();
  macro_drag_.cancel([this](int i){return macros_[i].get();},macro_backing_);""")
# If a resize or edit occurs mid-animation, settle before changing dimensions.
replace(p, "  laying_out_ = true;\n  int padding = std::max(1,(int)getPadding());", '''  if(macro_drag_.active()) {
    macro_drag_.cancel([this](int i){return macros_[i].get();},macro_backing_);
    saveOrder(); startTimerHz(12);
  }
  laying_out_ = true;
  int padding = std::max(1,(int)getPadding());''')
# Add independent presentation metadata for oscillator order. Stable slot IDs
# and the patch graph itself are not edited by a visual drag.
p = "src/common/synth_base.h"
replace(p, '    void setMacroRackOrder(const String& order) { save_info_["vitamod_macro_order"] = order; }', '''    void setMacroRackOrder(const String& order) { save_info_["vitamod_macro_order"] = order; }
    String getOscillatorRackOrder() const {
      auto it = save_info_.find("vitamod_oscillator_order");
      return it == save_info_.end() ? String("12345678") : it->second;
    }
    void setOscillatorRackOrder(const String& order) { save_info_["vitamod_oscillator_order"] = order; }''')
p = "src/common/load_save.cpp"
replace(p, '  data["vitamod_macro_order"] = synth->getMacroRackOrder().toStdString();', '''  data["vitamod_macro_order"] = synth->getMacroRackOrder().toStdString();
  data["vitamod_oscillator_order"] = synth->getOscillatorRackOrder().toStdString();''')
replace(p, '  state["vitamod_macro_order"] =', '''  state["vitamod_oscillator_order"] = data.count("vitamod_oscillator_order") && data["vitamod_oscillator_order"].is_string()
      ? String(data["vitamod_oscillator_order"].get<std::string>()) : String("12345678");
  state["vitamod_macro_order"] =''')
replace(p, '  save_info["vitamod_macro_order"] = "";', '''  save_info["vitamod_macro_order"] = "";
  save_info["vitamod_oscillator_order"] = "12345678";''')
# Oscillator right-side grip with enough room that existing knobs remain usable.
p = "src/interface/editor_sections/oscillator_section.h"
replace(p, '#include "open_gl_image_component.h"', '#include "open_gl_image_component.h"\n#include "rack_drag_ui.h"')
replace(p, "    Point<int> audioJackPoint() const;", '''    RackGrabHandle* grabHandle() { return rack_grab_.get(); }
    Point<int> audioJackPoint() const;''')
replace(p, "    void showTtwtSettings();", '''    std::unique_ptr<RackGrabHandle> rack_grab_;
    int rackGrabWidth() { return std::max(8,(int)(getTitleWidth()*.5f)); }
    void showTtwtSettings();''')
p = "src/interface/editor_sections/oscillator_section.cpp"
replace(p, "  next_distortion_->setShape(Paths::next());", '''  next_distortion_->setShape(Paths::next());
  rack_grab_ = std::make_unique<RackGrabHandle>(true);
  addOpenGlComponent(rack_grab_.get());''')
replace(p, "  int section2_x = getWidth() - 2 * top_row_width - 2 * widget_margin;", "  int section2_x = getWidth() - rackGrabWidth() - 2 * top_row_width - 2 * widget_margin;", 2)
replace(p, "  int section2_width = getWidth() - section2_x;", "  int section2_width = getWidth() - rackGrabWidth() - section2_x;")
replace(p, "  ttwt_overlay_.setRounding(findValue(Skin::kWidgetRoundedCorner));", '''  int grab_h = std::max(16,knob_section_height*2/3);
  int grab_w = rackGrabWidth();
  rack_grab_->setBounds(getWidth()-grab_w,(getHeight()-grab_h)/2,grab_w,grab_h);
  rack_grab_->toFront(false);
  rack_grab_->redrawImage(true);
  ttwt_overlay_.setRounding(findValue(Skin::kWidgetRoundedCorner));''')
# Synthesis rack motion and metadata.
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, '#include "patch_depth_dial.h"', '#include "patch_depth_dial.h"\n#include "rack_drag_ui.h"\n\nclass SynthBase;')
replace(p, "SynthesisInterface(Authentication* auth,", "SynthesisInterface(Authentication* auth, SynthBase* synth,")
replace(p, "    void refreshPatchMode();", '''    SynthBase* rack_synth_;
    std::vector<int> oscillator_order_, osc_drag_order_;
    RackDragMotion oscillator_drag_;
    RackDragBackdrop oscillator_backing_;
    void beginOscillatorDrag(int slot,Point<int> screen);
    void dragOscillator(Point<int> screen);
    void dropOscillator(Point<int> screen);
    void tickOscillatorDrag();
    void commitOscillatorOrder();
    void cancelOscillatorDrag();
    void refreshPatchMode();''')
p = "src/interface/editor_sections/full_interface.cpp"
replace(p, 'std::make_unique<SynthesisInterface>(&auth_,', 'std::make_unique<SynthesisInterface>(&auth_, synth_data->synth,')
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '#include "synthesis_interface.h"', '#include "synthesis_interface.h"\n#include "macro_rack_order.h"')
replace(p, "SynthesisInterface::SynthesisInterface(Authentication* auth,", "SynthesisInterface::SynthesisInterface(Authentication* auth, SynthBase* synth,")
replace(p, ': SynthSection("synthesis") {', ''': SynthSection("synthesis"), rack_synth_(synth) {
  oscillator_order_=vita_mod::completeRackOrder(vita_mod::decodeMacroOrder(synth->getOscillatorRackOrder().toStdString()),vital::kNumOscillators);''')
replace(p, "  generator_scroll_->setShrinkLeft(true);", '''  generator_scroll_->setShrinkLeft(true);
  addOpenGlComponent(&oscillator_backing_);
  oscillator_backing_.lower();''')
replace(p, "    oscillators_[i]->addListener(this);", '''    oscillators_[i]->addListener(this);
    auto* grab=oscillators_[i]->grabHandle();
    grab->onStart=[this,i](Point<int> screen){beginOscillatorDrag(i,screen);};
    grab->onDrag=[this](Point<int> screen){dragOscillator(screen);};
    grab->onDrop=[this](Point<int> screen){dropOscillator(screen);};''')
replace(p, "      if (!oscillator_presence_[i]->getToggleState()) {", '''      if (!oscillator_presence_[i]->getToggleState()) {
        oscillator_order_.erase(std::remove(oscillator_order_.begin(),oscillator_order_.end(),i),oscillator_order_.end());
        oscillator_order_.push_back(i);
        rack_synth_->setOscillatorRackOrder(String(vita_mod::encodeMacroOrder(oscillator_order_)));''')
replace(p, "void SynthesisInterface::setAllValues(vital::control_map& controls) {", '''void SynthesisInterface::setAllValues(vital::control_map& controls) {
  cancelOscillatorDrag();
  oscillator_order_=vita_mod::completeRackOrder(vita_mod::decodeMacroOrder(rack_synth_->getOscillatorRackOrder().toStdString()),vital::kNumOscillators);''')
replace(p, "  if (getWidth() <= 0 || getHeight() <= 0) return;\n  laying_out_ = true;", '''  if (getWidth() <= 0 || getHeight() <= 0) return;
  if(oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); }
  laying_out_ = true;''')
replace(p, '''  for (int i = 0; i < vital::kNumOscillators; ++i) {
    auto* presence = oscillator_presence_[i].get();''', '''  for (int i : oscillator_order_) {
    auto* presence = oscillator_presence_[i].get();''', 2)
replace(p, """  for (auto& editor : oscillators_)
    if (editor->isVisible() && generator_content_.isParentOf(editor.get())) {
      paintChildShadow(g, editor.get());
      paintChildBackground(g, editor.get());
    }
  paintChildShadow(g, sample_section_.get());
  paintChildBackground(g, sample_section_.get());""", """  for (int i : oscillator_order_) {
    auto* editor=oscillators_[i].get();
    if(i!=oscillator_drag_.slot() && editor->isVisible() && generator_content_.isParentOf(editor)) {
      paintChildShadow(g,editor); paintChildBackground(g,editor);
    }
  }
  paintChildShadow(g, sample_section_.get());
  paintChildBackground(g, sample_section_.get());
  if(oscillator_drag_.active()) {
    auto* editor=oscillators_[oscillator_drag_.slot()].get();
    paintChildShadow(g,editor); paintChildBackground(g,editor);
  }""")
replace(p, "void SynthesisInterface::visibilityChanged() {\n  if (isShowing()) {", '''void SynthesisInterface::visibilityChanged() {
  if(!isShowing() && oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); resized(); }
  if (isShowing()) {''')
replace(p, "void SynthesisInterface::timerCallback() {", '''void SynthesisInterface::timerCallback() {
  if(oscillator_drag_.active()) { tickOscillatorDrag(); return; }''')
# This method is called by setAllValues, when switching patch modes, and at
# startup. Do not stop the reorder timer if the user is moving a card.
replace(p, "  if(active) startTimerHz(30);\n  else { stopTimer(); patch_overlay_->cancelDrag(); hidePatchDepth(); }", '''  if(oscillator_drag_.active()) startTimerHz(60);
  else if(active) startTimerHz(30);
  else stopTimer();
  if(!active) { patch_overlay_->cancelDrag(); hidePatchDepth(); }''')
write(p,read(p)+'''
void SynthesisInterface::beginOscillatorDrag(int slot,Point<int> screen) {
  if(oscillator_drag_.active() || !oscillators_[slot]->isShowing()) return;
  auto* parent=findParentComponentOfClass<FullInterface>();
  if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  osc_drag_order_.clear();
  for(int i:oscillator_order_)
    if(oscillators_[i]->isVisible() && generator_content_.isParentOf(oscillators_[i].get()))
      osc_drag_order_.push_back(i);
  if(osc_drag_order_.size()<2) return;
  hidePatchDepth();
  oscillator_drag_.begin(slot,screen,generator_content_,oscillators_[slot].get(),oscillator_backing_);
  startTimerHz(60);
}

void SynthesisInterface::tickOscillatorDrag() {
  auto* parent=findParentComponentOfClass<FullInterface>();
  if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  laying_out_=true;
  bool changed=oscillator_drag_.tick(osc_drag_order_,vital::kNumOscillators,std::max(1,(int)getPadding()),
      generator_content_,generator_viewport_,[this](int i){return oscillators_[i].get();},oscillator_backing_);
  laying_out_=false;
  if(changed) rackScrolled();
  if(!oscillator_drag_.active()) {
    if(patch_mode_) startTimerHz(30); else stopTimer();
    updateRackVisibility();
  }
}

void SynthesisInterface::dragOscillator(Point<int> screen) {
  if(!oscillator_drag_.held()) return;
  oscillator_drag_.pointer(screen);
}

void SynthesisInterface::dropOscillator(Point<int> screen) {
  if(!oscillator_drag_.held()) return;
  oscillator_drag_.pointer(screen); tickOscillatorDrag();
  oscillator_drag_.release();
  commitOscillatorOrder(); tickOscillatorDrag();
}

void SynthesisInterface::commitOscillatorOrder() {
  if(osc_drag_order_.empty()) return;
  int index=0;
  auto next=oscillator_order_;
  for(int& i:next)
    if(std::find(osc_drag_order_.begin(),osc_drag_order_.end(),i)!=osc_drag_order_.end())
      i=osc_drag_order_[index++];
  if(next==oscillator_order_) return;
  oscillator_order_=std::move(next);
  rack_synth_->setOscillatorRackOrder(String(vita_mod::encodeMacroOrder(oscillator_order_)));
  if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
}

void SynthesisInterface::cancelOscillatorDrag() {
  oscillator_drag_.cancel([this](int i){return oscillators_[i].get();},oscillator_backing_);
  osc_drag_order_.clear();
  if(patch_mode_) startTimerHz(30); else stopTimer();
}
''')
replace(p, "SynthesisInterface::~SynthesisInterface() {\n  stopTimer();", """SynthesisInterface::~SynthesisInterface() {
  stopTimer();
  oscillator_drag_.cancel([this](int i){return oscillators_[i].get();},oscillator_backing_);""")
# Native checks exercise midpoint swaps in both directions, unequal heights,
# easing, stable slots, preset persistence, and reset migration.
p = "src/standalone/main.cpp"
replace(p, '#include "macro_rack_test.h"', '#include "macro_rack_test.h"\n#include "rack_drag_test.h"')
replace(p, '        ok = ok && macro_ok;', '''        bool drag_ok=vita_mod::rackDragTest();
        synth.setOscillatorRackOrder("38124567");
        auto ordered_state=synth.saveToJson();
        synth.loadInitPreset();
        drag_ok=drag_ok && synth.getOscillatorRackOrder()=="12345678" &&
                synth.loadFromJson(ordered_state) && synth.getOscillatorRackOrder()=="38124567";
        ordered_state.erase("vitamod_oscillator_order");
        drag_ok=drag_ok && synth.loadFromJson(ordered_state) && synth.getOscillatorRackOrder()=="12345678";
        std::cout << "Animated rack ordering and oscillator order state: " << (drag_ok ? "passed" : "failed") << newLine;
        ok = ok && macro_ok && drag_ok;''')

# 1.10.0 rack polish: scroll-first UI, sampler and horizontal filters,
# output jacks inside the filter lane, menu routing controls, drag occlusion.
write("src/interface/editor_components/rack_wheel.h",
      (Path(__file__).parent / "modular" / "rack_wheel.h").read_text())
p = "src/interface/editor_components/open_gl_multi_quad.h"
replace(p, "explicit OpenGlScrollBar(bool vertical = true) : ScrollBar(vertical) {", "explicit OpenGlScrollBar(bool vertical = true) : ScrollBar(vertical), vertical_(vertical) {")
replace(p, "    void setColor(Colour color) { color_ = color; bar_.setColor(color); }", '''    void mouseWheelMove(const MouseEvent&, const MouseWheelDetails& wheel) override {
      float delta = !vertical_ && wheel.deltaX != 0.f ? wheel.deltaX : wheel.deltaY;
      if(delta != 0.f)
        setCurrentRangeStart(getCurrentRangeStart() - delta * std::max(120.0,getCurrentRangeSize()));
    }
    void setColor(Colour color) { color_ = color; bar_.setColor(color); }''')
replace(p, "    OpenGlScrollQuad bar_;", "    OpenGlScrollQuad bar_;\n    bool vertical_;")
p = "src/interface/editor_components/synth_slider.h"
replace(p, "    bool scroll_enabled_;", "    Component::SafePointer<Viewport> rack_wheel_viewport_;\n    bool scroll_enabled_;")
replace(p, "    void setScrollEnabled(bool enabled) {", '''    void setRackWheelViewport(Viewport* viewport) { rack_wheel_viewport_=viewport; }
    void setScrollEnabled(bool enabled) {''')
p = "src/interface/editor_components/synth_slider.cpp"
replace(p, '#include "synth_slider.h"', '#include "synth_slider.h"\n#include "rack_wheel.h"')
replace(p, "void SynthSlider::mouseWheelMove(const MouseEvent& e, const MouseWheelDetails& wheel) {", '''void SynthSlider::mouseWheelMove(const MouseEvent& e, const MouseWheelDetails& wheel) {
  if(!e.mods.isAnyMouseButtonDown()) {
    auto* viewport=rack_wheel_viewport_.getComponent();
    if(!viewport) viewport=findParentComponentOfClass<Viewport>();
    if(viewport) { scrollVitaRack(*viewport,wheel); return; }
  }''')
p = "src/interface/editor_components/modulation_button.cpp"
replace(p, '#include "modulation_button.h"', '#include "modulation_button.h"\n#include "rack_wheel.h"')
replace(p, '''  if (onReorder && !e.mods.isAnyMouseButtonDown()) {
    if (auto* viewport = findParentComponentOfClass<Viewport>()) {
      int delta = (int)std::round(wheel.deltaY * getHeight() * 3);
      if (delta == 0 && wheel.deltaY != 0.0f) delta = wheel.deltaY > 0.0f ? 1 : -1;
      viewport->setViewPosition(0, viewport->getViewPositionY() - delta);
      return;
    }
  }''', '''  if (!e.mods.isAnyMouseButtonDown())
    if (auto* viewport = findParentComponentOfClass<Viewport>()) { scrollVitaRack(*viewport,wheel); return; }''')
# The global modulation manager overlays must respect the lifted card's
# z-order too, because otherwise they render after the entire synthesis rack.
p = "src/interface/editor_sections/macro_knob_section.h"
replace(p, "    void reset() override;", '''    void reset() override;
    SynthSection* liftedCard() const;''')
p = "src/interface/editor_sections/macro_knob_section.cpp"
write(p,read(p)+'''
SynthSection* MacroKnobSection::liftedCard() const {
  return macro_drag_.active()?macros_[macro_drag_.slot()].get():nullptr;
}
''')
p = "src/interface/editor_sections/extra_mod_section.h"
replace(p, "    void resized() override;", "    void resized() override;\n    SynthSection* liftedCard() const;")
p = "src/interface/editor_sections/extra_mod_section.cpp"
write(p,read(p)+'''
SynthSection* ExtraModSection::liftedCard() const {
  return macro_knobs_?macro_knobs_->liftedCard():nullptr;
}
''')
p = "src/interface/editor_sections/full_interface.h"
replace(p, "    CriticalSection& rackGraphicsLock()", '''    bool rackOccludes(Component* owner, Rectangle<int> screen) const;
    SynthesisInterface* synthesisRack() const { return synthesis_interface_.get(); }
    CriticalSection& rackGraphicsLock()''')
p = "src/interface/editor_sections/full_interface.cpp"
write(p,read(p)+'''
bool FullInterface::rackOccludes(Component* owner,Rectangle<int> screen) const {
  for(auto* lifted:{extra_mod_section_?extra_mod_section_->liftedCard():nullptr,
                    synthesis_interface_?synthesis_interface_->liftedCard():nullptr}) {
    if(!lifted || !lifted->isShowing() || owner==lifted || (owner && lifted->isParentOf(owner))) continue;
    auto bounds=lifted->getScreenBounds();
    if(auto* viewport=lifted->findParentComponentOfClass<Viewport>()) bounds=bounds.getIntersection(viewport->getScreenBounds());
    if(bounds.intersects(screen)) return true;
  }
  return false;
}
''')
p = "src/interface/editor_sections/modulation_manager.cpp"
replace(p, "  bool showingInParents(Component* component) {", '''  bool rackOverlayOccluded(Component* owner,Rectangle<int> screen) {
    if(owner) if(auto* full=owner->findParentComponentOfClass<FullInterface>())
      return full->rackOccludes(owner,screen);
    return false;
  }
  bool showingInParents(Component* component) {''')
# full_interface.h already included?
if '#include "full_interface.h"' not in read(p):
    replace(p, '#include "modulation_manager.h"', '#include "modulation_manager.h"\n#include "full_interface.h"')
replace(p, "  if (component && fullyVisibleInViewport(component)) {", "  if (component && fullyVisibleInViewport(component) && !rackOverlayOccluded(component,component->getScreenBounds())) {")
replace(p, "    bool show = meter.second->isModulated() && showingInParents(slider) && slider->isActive();", '''    bool show = meter.second->isModulated() && showingInParents(slider) && slider->isActive() &&
                !rackOverlayOccluded(slider,slider->getScreenBounds());''')
replace(p, "|| !showingInParents(button) || !active) {", "|| !showingInParents(button) || !active || rackOverlayOccluded(button,button->getScreenBounds())) {")
replace(p, "    slider->setVisible(showingInParents(modulation_button) && visible);", '''    slider->setRackWheelViewport(modulation_button->findParentComponentOfClass<Viewport>());
    slider->setVisible(showingInParents(modulation_button) && visible &&
                       !rackOverlayOccluded(modulation_button,slider->getScreenBounds()));''')
replace(p, "  expand_button->setVisible(showingInParents(modulation_button) && fullyVisibleInViewport(modulation_button));", '''  expand_button->setVisible(showingInParents(modulation_button) && fullyVisibleInViewport(modulation_button) &&
                            !rackOverlayOccluded(modulation_button,expand_button->getScreenBounds()));''')
replace(p, "    amount_controls.push_back(modulation_amount_sliders_[index].get());", '''    modulation_amount_sliders_[index]->setRackWheelViewport(nullptr);
    amount_controls.push_back(modulation_amount_sliders_[index].get());''')
# Sampler can be moved anywhere in the same generator list as oscillators.
p = "src/interface/editor_sections/sample_section.h"
replace(p, '#include "synth_section.h"', '#include "synth_section.h"\n#include "rack_drag_ui.h"')
replace(p, "    Point<int> audioJackPoint() const;", '''    RackGrabHandle* grabHandle() { return rack_grab_.get(); }
    Point<int> audioJackPoint() const;''')
replace(p, "  private:", '''  private:
    std::unique_ptr<RackGrabHandle> rack_grab_;
    int rackGrabWidth() { return std::max(8,(int)(getTitleWidth()*.5f)); }''')
p = "src/interface/editor_sections/sample_section.cpp"
replace(p, "  setSkinOverride(Skin::kSample);", '''  setSkinOverride(Skin::kSample);
  rack_grab_=std::make_unique<RackGrabHandle>(true);
  addOpenGlComponent(rack_grab_.get());''')
replace(p, "int section2_x = getWidth() - 2 * section_width + widget_margin;", "int section2_x = getWidth() - rackGrabWidth() - 2 * section_width + widget_margin;")
replace(p, "int section2_x = getWidth() - 2 * pitch_width + widget_margin;", "int section2_x = getWidth() - rackGrabWidth() - 2 * pitch_width + widget_margin;")
replace(p, "int buttons_width = getWidth() - buttons_x - widget_margin;", "int buttons_width = getWidth() - rackGrabWidth() - buttons_x - widget_margin;")
replace(p, "  bounce_->setBounds(button_x2, widget_margin + buttons_height / 2, button_width, button_width);", '''  bounce_->setBounds(button_x2, widget_margin + buttons_height / 2, button_width, button_width);
  int grab_h=std::max(12,getHeight()/2), grab_w=rackGrabWidth();
  rack_grab_->setBounds(getWidth()-grab_w,(getHeight()-grab_h)/2,grab_w,grab_h);
  rack_grab_->toFront(false); rack_grab_->redrawImage(true);''')
# Voice filter title itself is the drag target, without a new visual handle.
p = "src/interface/editor_sections/filter_section.h"
replace(p, '#include "synth_section.h"', '#include "synth_section.h"\n#include "rack_drag_ui.h"')
replace(p, "    void setCableRoutingMode(bool enabled);", '''    void setCableRoutingMode(bool enabled);
    RackGrabHandle* grabHandle() { return title_drag_.get(); }''')
replace(p, "  private:\n    FilterSection", "  private:\n    std::unique_ptr<RackGrabHandle> title_drag_;\n    FilterSection")
p = "src/interface/editor_sections/filter_section.cpp"
replace(p, "  specify_input_ = true;", '''  specify_input_ = true;
  title_drag_=std::make_unique<RackGrabHandle>(false,false);
  addOpenGlComponent(title_drag_.get());''')
replace(p, "  filter_label_2_->setColor(body_text);", '''  filter_label_2_->setColor(body_text);
  if(title_drag_) {
    auto title=getTitleBounds();
    title.setLeft(std::max(title.getX(),getPowerButtonBounds().getRight()));
    title_drag_->setBounds(title);
    title_drag_->toFront(false);
  }''')
# Persist generator order (sampler is slot 9) and filter order independently.
p = "src/common/synth_base.h"
replace(p, 'return it == save_info_.end() ? String("12345678") : it->second;', 'return it == save_info_.end() ? String("123456789") : it->second;')
replace(p, '    void setOscillatorRackOrder(const String& order) { save_info_["vitamod_oscillator_order"] = order; }', '''    void setOscillatorRackOrder(const String& order) { save_info_["vitamod_oscillator_order"] = order; }
    String getFilterRackOrder() const {
      auto it=save_info_.find("vitamod_filter_order");
      return it==save_info_.end()?String("1234"):it->second;
    }
    void setFilterRackOrder(const String& order) { save_info_["vitamod_filter_order"]=order; }''')
p = "src/common/load_save.cpp"
replace(p, '  data["vitamod_oscillator_order"] = synth->getOscillatorRackOrder().toStdString();', '''  data["vitamod_oscillator_order"] = synth->getOscillatorRackOrder().toStdString();
  data["vitamod_filter_order"] = synth->getFilterRackOrder().toStdString();''')
replace(p, 'String("12345678");\n  state["vitamod_macro_order"]', '''String("123456789");
  state["vitamod_filter_order"] = data.count("vitamod_filter_order") && data["vitamod_filter_order"].is_string()
      ? String(data["vitamod_filter_order"].get<std::string>()) : String("1234");
  state["vitamod_macro_order"]''')
replace(p, '  save_info["vitamod_oscillator_order"] = "12345678";', '''  save_info["vitamod_oscillator_order"] = "123456789";
  save_info["vitamod_filter_order"] = "1234";''')
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, "    void updateRackVisibility();", '''    void updateRackVisibility();
    SynthSection* liftedCard() const;
    bool patchModeActive() const { return patch_mode_; }
    void enablePatchMode() { activatePatchMode(); }
    void openCableSettings(Component* anchor,Point<int> position) { showCableSettings(anchor,position); }''')
replace(p, "    void showCableSettings();", "    void showCableSettings(Component* anchor,Point<int> position);")
replace(p, "    std::vector<int> oscillator_order_, osc_drag_order_;", '''    std::vector<int> oscillator_order_, osc_drag_order_, filter_order_, filter_drag_order_;
    RackDragMotion filter_drag_{true};
    RackDragBackdrop filter_backing_;
    SynthSection* generatorAt(int index) const {
      return index==vital::kNumOscillators ? static_cast<SynthSection*>(sample_section_.get()) :
                                            static_cast<SynthSection*>(oscillators_[index].get());
    }
    void beginFilterDrag(int slot,Point<int> screen);
    void dragFilter(Point<int> screen);
    void dropFilter(Point<int> screen);
    void tickFilterDrag();
    void commitFilterOrder();
    void cancelFilterDrag();''')
replace(p, "    std::unique_ptr<OpenGlToggleButton> patch_mode_button_, cable_settings_button_;", "    std::unique_ptr<OpenGlToggleButton> add_filter_;")
replace(p, "    Rectangle<int> patch_panel_;", "    Rectangle<int> patch_panel_; // end-of-list terminal geometry, in filter content coordinates")
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, 'vita_mod::completeRackOrder(vita_mod::decodeMacroOrder(synth->getOscillatorRackOrder().toStdString()),vital::kNumOscillators);', '''vita_mod::decodeRackSlots(synth->getOscillatorRackOrder().toStdString(),vital::kNumOscillators+1);
  filter_order_=vita_mod::decodeRackSlots(synth->getFilterRackOrder().toStdString(),vital::kNumFilters);''')
replace(p, 'vita_mod::completeRackOrder(vita_mod::decodeMacroOrder(rack_synth_->getOscillatorRackOrder().toStdString()),vital::kNumOscillators);', '''vita_mod::decodeRackSlots(rack_synth_->getOscillatorRackOrder().toStdString(),vital::kNumOscillators+1);
  cancelFilterDrag();
  filter_order_=vita_mod::decodeRackSlots(rack_synth_->getFilterRackOrder().toStdString(),vital::kNumFilters);''')
replace(p, "vita_mod::encodeMacroOrder(oscillator_order_)", "vita_mod::encodeRackSlots(oscillator_order_)",2)
# wire filter labels and sampler, plus generic add/filter action.
replace(p, "  sample_section_->addListener(this);", '''  sample_section_->addListener(this);
  auto* sample_grab=sample_section_->grabHandle();
  sample_grab->onStart=[this](Point<int> screen){beginOscillatorDrag(vital::kNumOscillators,screen);};
  sample_grab->onDrag=[this](Point<int> screen){dragOscillator(screen);};
  sample_grab->onDrop=[this](Point<int> screen){dropOscillator(screen);};
  addOpenGlComponent(&filter_backing_);
  filter_backing_.lower();
  for(int i=0;i<vital::kNumFilters;++i) {
    auto* grip=filterAt(i)->grabHandle();
    grip->onStart=[this,i](Point<int> screen){beginFilterDrag(i,screen);};
    grip->onDrag=[this](Point<int> screen){dragFilter(screen);};
    grip->onDrop=[this](Point<int> screen){dropFilter(screen);};
  }''')
s=read(p)
start=s.index("  patch_mode_button_ = std::make_unique")
end=s.index("  patch_overlay_ = std::make_unique",start)
write(p,s[:start]+'''  add_filter_=std::make_unique<OpenGlToggleButton>("Add Filter");
  add_filter_->setText("+ FILTER");
  add_filter_->setLookAndFeel(TextLookAndFeel::instance());
  add_filter_->setClickingTogglesState(false);
  filter_content_.addAndMakeVisible(add_filter_.get());
  addOpenGlComponent(add_filter_->getGlComponent());
  add_filter_->onClick=[this] {
    for(int i=0;i<vital::kNumFilters;++i) if(!filter_presence_[i]->getToggleState()) {
      filter_order_.erase(std::remove(filter_order_.begin(),filter_order_.end(),i),filter_order_.end());
      filter_order_.push_back(i);
      rack_synth_->setFilterRackOrder(String(vita_mod::encodeRackSlots(filter_order_)));
      filter_presence_[i]->setToggleState(true,sendNotificationSync);
      filter_viewport_.setViewPosition(filterAt(i)->getX(),0);
      rackScrolled(); return;
    }
  };
'''+s[end:])
# complete generators including sampler in layout, but oscillator presence buttons only
replace(p, '''  for (int i : oscillator_order_) {
    auto* presence = oscillator_presence_[i].get();''', '''  for (int i : oscillator_order_) {
    if(i==vital::kNumOscillators) {
      sample_section_->setBounds(0,y,generator_width,knob);
      sample_section_->setScrollWheelEnabled(false);
      y+=knob+padding; continue;
    }
    auto* presence = oscillator_presence_[i].get();''')
replace(p, '''  sample_section_->setBounds(0, y, generator_width, knob);
  sample_section_->setScrollWheelEnabled(false);
  y += knob + padding;''', "")
replace(p, '''  for (int i : oscillator_order_) {
    auto* presence = oscillator_presence_[i].get();''', '''  for (int i : oscillator_order_) {
    if(i==vital::kNumOscillators) continue;
    auto* presence = oscillator_presence_[i].get();''')
# Generator and filter paint order respects both lifted cards.
replace(p, "    auto* editor=oscillators_[i].get();", "    auto* editor=generatorAt(i);")
replace(p, '''  paintChildShadow(g, sample_section_.get());
  paintChildBackground(g, sample_section_.get());
''', "")
replace(p, "auto* editor=oscillators_[oscillator_drag_.slot()].get();", "auto* editor=generatorAt(oscillator_drag_.slot());")
replace(p, '''  for (int i = 0; i < vital::kNumFilters; ++i) {
    auto* editor = filterAt(i);
    if (editor->isVisible() && filter_content_.isParentOf(editor)) {''', '''  for (int i : filter_order_) {
    auto* editor = filterAt(i);
    if (i!=filter_drag_.slot() && editor->isVisible() && filter_content_.isParentOf(editor)) {''')
replace(p, '''  g.restoreState();
  paintOpenGlChildrenBackgrounds(g);''', '''  if(filter_drag_.active()) {
    auto* editor=filterAt(filter_drag_.slot());
    paintChildShadow(g,editor); paintChildBackground(g,editor);
  }
  g.restoreState();
  paintOpenGlChildrenBackgrounds(g);''')
# remove fixed panel, expand viewport and lay out filter add/end ports.
s=read(p)
start=s.index("  int patch_width =")
end=s.index("  if (patch_overlay_) patch_overlay_->setBounds",start)
write(p,s[:start]+'''  int filter_rack_width=std::max(1,getWidth());
  filter_viewport_.setBounds(0,filter_y,filter_rack_width,filter_height);
'''+s[end:])
s=read(p)
start=s.index("  int x = 0;\n  int filter_width")
end=s.index("  filter_content_.setSize",start)
write(p,s[:start]+'''  int x=0;
  int filter_width=std::max((filter_rack_width-padding)/2,knob*5);
  int filter_card_height=std::max(1,filter_height-heading-padding);
  int count=0;
  for(int i:filter_order_) {
    auto* presence=filter_presence_[i].get();
    bool present=presence->getToggleState();
    presence->setText("- FILTER "+String(i+1));
    presence->setVisible(present);
    presence->getGlComponent()->setVisible(present);
    auto* editor=filterAt(i);
    if(editor->getParentComponent()!=&filter_content_) continue;
    editor->setVisible(present);
    editor->setBounds(x,0,filter_width,filter_card_height);
    editor->setScrollWheelEnabled(false);
    if(present) {
      presence->setBounds(x,filter_card_height+padding,filter_width,heading);
      x+=filter_width+padding; ++count;
    }
  }
  int add_width=std::max(heading*3,filter_width/4);
  add_filter_->setVisible(count<vital::kNumFilters);
  add_filter_->getGlComponent()->setVisible(count<vital::kNumFilters);
  if(count<vital::kNumFilters) {
    add_filter_->setBounds(x,std::max(0,(filter_card_height-heading)/2),add_width,heading);
    x+=add_width+padding;
  }
  patch_panel_={};
  if(patch_mode_) {
    int terminal_width=std::max(68,heading*4);
    patch_panel_=Rectangle<int>(x,0,terminal_width,filter_card_height);
    x+=terminal_width+padding;
  }
  int total_filter=std::max(filter_rack_width,x-padding);
'''+s[end:])
replace(p, "  if(oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); }", '''  if(oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); }
  if(filter_drag_.active()) { commitFilterOrder(); cancelFilterDrag(); }''')
replace(p, "  if(!isShowing() && oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); resized(); }", '''  if(!isShowing() && oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); resized(); }
  if(!isShowing() && filter_drag_.active()) { commitFilterOrder(); cancelFilterDrag(); resized(); }''')
replace(p, "  if (!patch_overlay_ || !patch_mode_button_) return;", "  if (!patch_overlay_) return;")
replace(p, '''  patch_mode_button_->setText(active ? "PATCH ON" : "PATCH");
  patch_mode_button_->setEnabled(!active);
''', "")
replace(p, "  if(oscillator_drag_.active()) startTimerHz(60);", "  if(oscillator_drag_.active() || filter_drag_.active()) startTimerHz(60);")
replace(p, "  if(oscillator_drag_.active()) { tickOscillatorDrag(); return; }", '''  if(oscillator_drag_.active()) { tickOscillatorDrag(); return; }
  if(filter_drag_.active()) { tickFilterDrag(); return; }''')
replace(p, "  if(oscillator_drag_.active() || !oscillators_[slot]->isShowing()) return;", "  if(oscillator_drag_.active() || filter_drag_.active() || !generatorAt(slot)->isShowing()) return;")
replace(p, "if(oscillators_[i]->isVisible() && generator_content_.isParentOf(oscillators_[i].get()))", "if(generatorAt(i)->isVisible() && generator_content_.isParentOf(generatorAt(i)))")
replace(p, "oscillator_drag_.begin(slot,screen,generator_content_,oscillators_[slot].get(),oscillator_backing_);", "oscillator_drag_.begin(slot,screen,generator_content_,generatorAt(slot),oscillator_backing_);")
replace(p, "oscillator_drag_.tick(osc_drag_order_,vital::kNumOscillators,", "oscillator_drag_.tick(osc_drag_order_,vital::kNumOscillators+1,")
replace(p, "[this](int i){return oscillators_[i].get();}", "[this](int i){return generatorAt(i);}",3)
# Menu controls use the original dual options, now anchored at preset menu.
replace(p, "void SynthesisInterface::showCableSettings() {\n  if(!patch_overlay_ || !cable_settings_button_) return;", '''void SynthesisInterface::showCableSettings(Component* anchor,Point<int> position) {
  if(!patch_overlay_) return;''')
replace(p, "showDualPopupSelector(this,cable_settings_button_->getBounds().getTopLeft(),getDualPopupWidth(),options,", "showDualPopupSelector(anchor,position,getDualPopupWidth(),options,")
# replace overlay endpoint positioning block, including occlusion and edge hood geometry
body(p, "void SynthesisInterface::refreshPatchOverlay()", '''
  if(!patch_overlay_ || !patch_mode_ || laying_out_ || getWidth()<=0 || getHeight()<=0) return;
  using namespace vita_mod;
  std::vector<AudioPatchOverlay::Jack> jacks;
  auto* lifted=liftedCard();
  Rectangle<int> lifted_bounds;
  ModuleId lifted_id=0;
  if(lifted) {
    auto clip=oscillator_drag_.active()?generator_viewport_.getBounds():filter_viewport_.getBounds();
    lifted_bounds=getLocalArea(lifted,lifted->getLocalBounds()).getIntersection(clip);
    int slot=oscillator_drag_.active()?oscillator_drag_.slot():filter_drag_.slot();
    lifted_id=boundModule(visible_patch_,oscillator_drag_.active()?
      (slot==vital::kNumOscillators?audioModule(Kind::Sampler):audioModule(Kind::Oscillator,slot)):audioModule(Kind::Filter,slot));
  }
  auto add=[&](ModuleId id,bool input,Point<int> p,Rectangle<int> clip,Colour color,
               String label=String(),float radius=0.f,std::string parameter="",Rectangle<int> text={},
               Rectangle<int> owner={},int facing=0) {
    if(!id || clip.getWidth()<=0 || clip.getHeight()<=0) return;
    Endpoint e=parameter.empty()?audioEndpoint(visible_patch_,id,input?PortKind::AudioIn:PortKind::AudioOut):parameterEndpoint(visible_patch_,id,parameter);
    if(!e.module) return;
    bool visible=clip.reduced(3).contains(p);
    Point<float> pos(float(jlimit(clip.getX()+3,std::max(clip.getX()+3,clip.getRight()-4),p.x)),
                     float(jlimit(clip.getY()+3,std::max(clip.getY()+3,clip.getBottom()-4),p.y)));
    int margin=radius>0?int(radius)+2:10;
    Rectangle<int> bounds=text.isEmpty()?Rectangle<int>(p.x-margin,p.y-margin,2*margin,2*margin):text;
    bool occluded=id!=lifted_id && lifted_bounds.intersects(bounds);
    jacks.push_back({e,pos,input,visible,color,label,radius,clip,text,owner,facing,occluded});
  };
  auto purple=Colour(0xffaf8af4),gold=Colour(0xffffb13c),neutral=Colour(0xffb6c0c3);
  for(int i=0;i<vital::kNumOscillators;++i) {
    auto* editor=oscillators_[i].get();
    if(!editor || !editor->isVisible() || !generator_content_.isParentOf(editor)) continue;
    auto id=boundModule(visible_patch_,audioModule(Kind::Oscillator,i));
    auto clip=generator_viewport_.getBounds();
    auto owner=getLocalArea(editor,editor->getLocalBounds());
    auto point=getLocalPoint(editor,editor->audioJackPoint());
    point.y=owner.getBottom()-10;
    add(id,false,point,clip,purple,String(),0.f,"",{},owner,0);
    auto level=editor->audioLevelBounds();
    float radius=0.5f*std::min(level.getWidth(),level.getHeight());
    if(radius>0.f) add(id,true,getLocalPoint(editor,level.getCentre()),clip,purple,String(),radius,"level");
    for(const auto& item:{std::make_pair(std::string("pitch"),editor->audioPitchBounds()),
                          std::make_pair(std::string("phase"),editor->audioPhaseBounds())}) {
      auto bounds=getLocalArea(editor,item.second).reduced(2);
      float half=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      if(half>0.f) add(id,true,bounds.getCentre(),clip,purple,String(),half,item.first,bounds);
    }
  }
  if(sample_section_ && sample_section_->isVisible() && generator_content_.isParentOf(sample_section_.get())) {
    auto* editor=sample_section_.get(); auto owner=getLocalArea(editor,editor->getLocalBounds());
    auto point=getLocalPoint(editor,editor->audioJackPoint()); point.y=owner.getBottom()-10;
    add(boundModule(visible_patch_,audioModule(Kind::Sampler)),false,point,generator_viewport_.getBounds(),purple,String(),0.f,"",{},owner,0);
  }
  for(int i=0;i<vital::kNumFilters;++i) {
    auto* editor=filterAt(i);
    if(!editor || !editor->isVisible() || !filter_content_.isParentOf(editor)) continue;
    auto id=boundModule(visible_patch_,audioModule(Kind::Filter,i));
    auto owner=getLocalArea(editor,editor->getLocalBounds());
    for(bool input:{true,false})
      add(id,input,getLocalPoint(editor,editor->audioJackPoint(input)),filter_viewport_.getBounds(),gold,String(),0.f,"",{},owner,input?1:2);
  }
  auto terminals=getLocalArea(&filter_content_,patch_panel_);
  if(!patch_panel_.isEmpty()) {
    int x=terminals.getX()+14;
    add(boundModule(visible_patch_,audioModule(Kind::Master)),true,{x,terminals.getY()+terminals.getHeight()/3},filter_viewport_.getBounds(),neutral,"OUT",0.f,"",{},terminals,3);
    add(boundModule(visible_patch_,audioModule(Kind::FxLane)),true,{x,terminals.getY()+2*terminals.getHeight()/3},filter_viewport_.getBounds(),neutral,"FX 1",0.f,"",{},terminals,3);
  }
  patch_overlay_->update(visible_patch_,std::move(jacks),terminals,lifted_bounds,lifted_id);
''')
# Filter dragging copies the generator motion logic, with horizontal axis.
write(p,read(p)+'''
SynthSection* SynthesisInterface::liftedCard() const {
  if(oscillator_drag_.active()) return generatorAt(oscillator_drag_.slot());
  if(filter_drag_.active()) return const_cast<SynthesisInterface*>(this)->filterAt(filter_drag_.slot());
  return nullptr;
}

void SynthesisInterface::beginFilterDrag(int slot,Point<int> screen) {
  if(oscillator_drag_.active() || filter_drag_.active() || !filterAt(slot)->isShowing()) return;
  auto* parent=findParentComponentOfClass<FullInterface>(); if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  filter_drag_order_.clear();
  for(int i:filter_order_) if(filterAt(i)->isVisible() && filter_content_.isParentOf(filterAt(i))) filter_drag_order_.push_back(i);
  if(filter_drag_order_.size()<2) return;
  hidePatchDepth();
  filter_drag_.begin(slot,screen,filter_content_,filterAt(slot),filter_backing_);
  startTimerHz(60);
}
void SynthesisInterface::tickFilterDrag() {
  auto* parent=findParentComponentOfClass<FullInterface>(); if(!parent) return;
  ScopedLock lock(parent->rackGraphicsLock());
  laying_out_=true;
  bool changed=filter_drag_.tick(filter_drag_order_,vital::kNumFilters,std::max(1,(int)getPadding()),
      filter_content_,filter_viewport_,[this](int i){return filterAt(i);},filter_backing_);
  for(int i:filter_drag_order_) filter_presence_[i]->setTopLeftPosition(filterAt(i)->getX(),filter_presence_[i]->getY());
  laying_out_=false;
  if(changed) rackScrolled();
  if(!filter_drag_.active()) { if(patch_mode_) startTimerHz(30); else stopTimer(); updateRackVisibility(); }
}
void SynthesisInterface::dragFilter(Point<int> screen) { if(filter_drag_.held()) filter_drag_.pointer(screen); }
void SynthesisInterface::dropFilter(Point<int> screen) {
  if(!filter_drag_.held()) return;
  filter_drag_.pointer(screen); tickFilterDrag(); filter_drag_.release(); commitFilterOrder(); tickFilterDrag();
}
void SynthesisInterface::commitFilterOrder() {
  if(filter_drag_order_.empty()) return;
  auto next=filter_order_; int index=0;
  for(int& i:next) if(std::find(filter_drag_order_.begin(),filter_drag_order_.end(),i)!=filter_drag_order_.end())
    i=filter_drag_order_[index++];
  if(next==filter_order_) return;
  filter_order_=std::move(next);
  rack_synth_->setFilterRackOrder(String(vita_mod::encodeRackSlots(filter_order_)));
  if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
}
void SynthesisInterface::cancelFilterDrag() {
  filter_drag_.cancel([this](int i){return filterAt(i);},filter_backing_);
  filter_drag_order_.clear();
  if(patch_mode_) startTimerHz(30); else stopTimer();
}
''')
replace(p, "  oscillator_drag_.cancel([this](int i){return generatorAt(i);},oscillator_backing_);\n  generator_viewport_", """  oscillator_drag_.cancel([this](int i){return generatorAt(i);},oscillator_backing_);
  filter_drag_.cancel([this](int i){return filterAt(i);},filter_backing_);
  generator_viewport_""")
# top preset menu: route controls into existing selector, using unique local IDs.
p = "src/interface/editor_components/synth_preset_selector.cpp"
replace(p, '#include "synth_preset_selector.h"', '#include "synth_preset_selector.h"\n#include "full_interface.h"\n#include "synthesis_interface.h"')
replace(p, "  // No account menu in VitaMod.", '''  // No account menu in VitaMod.
  auto* full=findParentComponentOfClass<FullInterface>();
  auto* rack=full?full->synthesisRack():nullptr;
  if(rack) {
    options.addItem(20001,rack->patchModeActive()?"Patch mode (enabled)":"Enable patch mode");
    options.addItem(20002,"Cable settings...");
  }''')
replace(p, '''  showPopupSelector(this, Point<int>(anchor->getX(), anchor->getBottom()), options,
                    [=](int selection) { menuCallback(selection, this); });''', '''  auto position=Point<int>(anchor->getX(),anchor->getBottom());
  showPopupSelector(this,position,options,[=](int selection) {
    if(selection==20001 && rack) rack->enablePatchMode();
    else if(selection==20002 && rack) rack->openCableSettings(this,position);
    else menuCallback(selection,this);
  });''')
# Native coverage for ninth generator position and filter state; no audio
# graph or stable parameter identities are modified by presentation changes.
p = "src/standalone/main.cpp"
replace(p, 'synth.setOscillatorRackOrder("38124567");', 'synth.setOscillatorRackOrder("938124567");\n        synth.setFilterRackOrder("3142");')
replace(p, 'synth.getOscillatorRackOrder()=="12345678"', 'synth.getOscillatorRackOrder()=="123456789"', 2)
replace(p, 'synth.getOscillatorRackOrder()=="38124567";', 'synth.getOscillatorRackOrder()=="938124567" && synth.getFilterRackOrder()=="3142";')
replace(p, 'ordered_state.erase("vitamod_oscillator_order");', 'ordered_state.erase("vitamod_oscillator_order");\n        ordered_state.erase("vitamod_filter_order");')
replace(p, 'synth.loadFromJson(ordered_state) && synth.getOscillatorRackOrder()=="123456789";', 'synth.loadFromJson(ordered_state) && synth.getOscillatorRackOrder()=="123456789" && synth.getFilterRackOrder()=="1234";')

# Rack context actions and compact wheel sections.
p = "src/interface/editor_sections/synthesis_interface.h"
replace(p, "    void editPatchSlot(const vita_mod::Module& spec, bool present);", """    void editPatchSlot(const vita_mod::Module& spec, bool present);
    void showRemoveModule(Component* anchor, Point<int> position, bool filter, int slot);
    std::unique_ptr<RackGrabHandle> oscillator_title_actions_[vital::kNumOscillators];""")
p = "src/interface/editor_sections/synthesis_interface.cpp"
replace(p, '#include "synth_gui_interface.h"', '#include "synth_gui_interface.h"\n#include "modulation_connection_processor.h"')
replace(p, "    grab->onDrop=[this](Point<int> screen){dropOscillator(screen);};", """    grab->onDrop=[this](Point<int> screen){dropOscillator(screen);};
    grab->onContext=[this,grab,i](const MouseEvent& e){showRemoveModule(grab,e.getPosition(),false,i);};
    auto& title=oscillator_title_actions_[i];
    title=std::make_unique<RackGrabHandle>(false,false);
    oscillators_[i]->addAndMakeVisible(title.get());
    title->setMouseCursor(MouseCursor::NormalCursor);
    title->onContext=[this,i](const MouseEvent& e){showRemoveModule(oscillator_title_actions_[i].get(),e.getPosition(),false,i);};""")
replace(p, "    grip->onDrop=[this](Point<int> screen){dropFilter(screen);};", """    grip->onDrop=[this](Point<int> screen){dropFilter(screen);};
    grip->onContext=[this,grip,i](const MouseEvent& e){showRemoveModule(grip,e.getPosition(),true,i);};""")
replace(p, "    presence->setVisible(present);\n    presence->getGlComponent()->setVisible(present);", """    presence->setVisible(false);
    presence->getGlComponent()->setVisible(false);""",2)
replace(p, "    editor->setBounds(0, y, generator_width, card_height);", """    editor->setBounds(0, y, generator_width, card_height);
    int title_width=std::max(1,(int)editor->findValue(Skin::kTitleWidth));
    oscillator_title_actions_[i]->setBounds(0,title_width,title_width,std::max(1,card_height-title_width));
    oscillator_title_actions_[i]->toFront(false);""")
s=read(p)
start=s.index("  int actions = 0;\n",s.index("void SynthesisInterface::resized()"))
end=s.index("  int total_generator",start)
s=s[:start]+'''  int actions=0;
  for(int i=0;i<vital::kNumOscillators;++i)
    if(oscillator_presence_[i]->getToggleState()) ++actions;
  bool available=actions<vital::kNumOscillators;
  add_oscillator_->setVisible(available);
  add_oscillator_->getGlComponent()->setVisible(available);
  if(available) {
    add_oscillator_->setBounds(0,y,std::max(1,button_width-padding),heading);
    y+=heading+padding;
  }
'''+s[end:]
write(p,s)
replace(p, "int filter_card_height=std::max(1,filter_height-heading-padding);","int filter_card_height=filter_height;")
replace(p, "      presence->setBounds(x,filter_card_height+padding,filter_width,heading);\n","")
replace(p, "  for(int i:filter_drag_order_) filter_presence_[i]->setTopLeftPosition(filterAt(i)->getX(),filter_presence_[i]->getY());\n","")
replace(p, """  g.restoreState();
  paintOpenGlChildrenBackgrounds(g);""", """  if(!patch_panel_.isEmpty()) {
    auto terminals=getLocalArea(&filter_content_,patch_panel_);
    int gap=std::max(1,(int)getPadding());
    int h=std::max(1,(terminals.getHeight()-gap)/2);
    for(int i=0;i<2;++i) {
      Rectangle<int> card(terminals.getX(),terminals.getY()+i*(h+gap),terminals.getWidth(),h);
      g.setColour(oscillators_[0]->findColour(Skin::kBody,true));
      g.fillRoundedRectangle(card.toFloat(),findValue(Skin::kBodyRounding));
      setLabelFont(g);
      g.setColour(findColour(Skin::kBodyText,true));
      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23),Justification::centred,false);
    }
  }
  g.restoreState();
  paintOpenGlChildrenBackgrounds(g);""")
replace(p, """    int x=terminals.getX()+14;
    add(boundModule(visible_patch_,audioModule(Kind::Master)),true,{x,terminals.getY()+terminals.getHeight()/3},filter_viewport_.getBounds(),neutral,"OUT",0.f,"",{},terminals,3);
    add(boundModule(visible_patch_,audioModule(Kind::FxLane)),true,{x,terminals.getY()+2*terminals.getHeight()/3},filter_viewport_.getBounds(),neutral,"FX 1",0.f,"",{},terminals,3);""", """    int gap=std::max(1,(int)getPadding());
    int h=std::max(1,(terminals.getHeight()-gap)/2);
    for(int i=0;i<2;++i) {
      Rectangle<int> card(terminals.getX(),terminals.getY()+i*(h+gap),terminals.getWidth(),h);
      add(boundModule(visible_patch_,audioModule(i==0?Kind::Master:Kind::FxLane)),true,
          {card.getX()+10,card.getCentreY()},filter_viewport_.getBounds(),neutral,String(),0.f,"",{},card,1);
    }""")
s=read(p)
s+='''

void SynthesisInterface::showRemoveModule(Component* anchor,Point<int> position,bool filter,int slot) {
  PopupItems options;
  options.addItem(1,filter?"Remove filter":"Remove oscillator");
  showPopupSelector(anchor,position,options,[this,filter,slot](int id) {
    if(id!=1) return;
    auto* presence=filter?filter_presence_[slot].get():oscillator_presence_[slot].get();
    if(!presence->getToggleState()) return;
    if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) {
      std::string prefix=std::string(filter?"filter_":"osc_")+std::to_string(slot+1)+"_";
      auto connections=rack_synth_->getModulationConnections();
      std::vector<std::pair<std::string,std::string>> remove;
      for(auto* c:connections)
        if(c->destination_name.compare(0,prefix.size(),prefix)==0)
          remove.emplace_back(c->source_name,c->destination_name);
      for(const auto& c:remove) gui->disconnectModulation(c.first,c.second);
    }
    presence->setToggleState(false,sendNotificationSync);
  });
}
'''
write(p,s)
# Modulator removal: both the glance tab and the main editor's header.
p="src/interface/editor_components/modulation_button.h"
replace(p,"    std::function<void(int)> onReorder;","    std::function<void(int)> onReorder;\n    std::function<void()> onRemove;")
p="src/interface/editor_components/modulation_button.cpp"
replace(p,"if (connections.empty() && !onReorder)","if (connections.empty() && !onReorder && !onRemove)")
replace(p,'    std::string disconnect = "Disconnect from ";','    if(onRemove) options.addItem(100002,"Remove modulator");\n    std::string disconnect = "Disconnect from ";')
replace(p,"      if (onReorder && (selection == 100000 || selection == 100001))","      if (onRemove && selection == 100002) onRemove();\n      else if (onReorder && (selection == 100000 || selection == 100001))")
p="src/interface/editor_sections/modulation_interface.h"
replace(p,'#include "synth_section.h"','#include "synth_section.h"\n#include "rack_drag_ui.h"')
replace(p,"    void addModulator(int group);","""    void addModulator(int group);
    void removeModulator(ModulationButton* button);
    void createHeaderAction(ModulationButton* button);
    std::map<ModulationButton*,std::unique_ptr<RackGrabHandle>> header_actions_;
    bool removing_=false;""")
p="src/interface/editor_sections/modulation_interface.cpp"
replace(p,"    button->onReorder = [this, button](int direction) { moveSourceTab(button, direction); };","""    button->onReorder = [this, button](int direction) { moveSourceTab(button, direction); };
    button->onRemove=[this,button]{removeModulator(button);};
    createHeaderAction(button);""",3)
replace(p,"    y += editor_heading_height_;\n    editor->setBounds", """    header_actions_.at(button)->setBounds(0,y,rack_width,editor_heading_height_);
    y += editor_heading_height_;
    editor->setBounds""")
replace(p,"      button->setVisible(visible);\n      if (auto* editor","      button->setVisible(visible);\n      header_actions_.at(button)->setVisible(visible);\n      if (auto* editor")
replace(p,"if (!laying_out_ && revealUsedSources(false))","if (!laying_out_ && !removing_ && revealUsedSources(false))")
s=read(p)
s+='''
void ModulationInterface::createHeaderAction(ModulationButton* button) {
  auto action=std::make_unique<RackGrabHandle>(false,false);
  auto* anchor=action.get();
  rack_.addAndMakeVisible(anchor);
  anchor->setVisible(false);
  anchor->setMouseCursor(MouseCursor::NormalCursor);
  anchor->onContext=[this,anchor,button](const MouseEvent& e) {
    PopupItems options; options.addItem(1,"Remove modulator");
    showPopupSelector(anchor,e.getPosition(),options,[this,button](int id){if(id==1) removeModulator(button);});
  };
  header_actions_.emplace(button,std::move(action));
}

void ModulationInterface::removeModulator(ModulationButton* button) {
  if(removing_ || std::find(source_order_.begin(),source_order_.end(),button)==source_order_.end()) return;
  auto* gui=findParentComponentOfClass<SynthGuiInterface>();
  if(!gui || !synth_) return;
  removing_=true;
  const std::string name=button->getName().toStdString(),prefix=name+"_";
  auto connections=synth_->getModulationConnections();
  std::vector<std::pair<std::string,std::string>> remove;
  for(auto* c:connections)
    if(c->source_name==name || c->destination_name.compare(0,prefix.size(),prefix)==0)
      remove.emplace_back(c->source_name,c->destination_name);
  for(const auto& c:remove) gui->disconnectModulation(c.first,c.second);
  // Restore the bounded DSP slot's default controls, so a removed source is
  // not resurrected by the legacy preset discovery path after reload.
  auto* editor=editorForSource(button);
  for(const auto& c:synth_->getControls()) if(c.first.compare(0,prefix.size(),prefix)==0) {
    float initial=vital::Parameters::getDetails(c.first).default_value;
    synth_->valueChangedInternal(c.first,initial);
    if(editor) editor->setValue(c.first,initial,dontSendNotification);
  }
  button->setActiveModulation(false);
  button->select(false);
  source_order_.erase(std::remove(source_order_.begin(),source_order_.end(),button),source_order_.end());
  removing_=false;
  resized();
  sourceListScrolled(source_viewport_.getViewPositionY());
  rackScrolled(rack_viewport_.getViewPositionY());
  gui->notifyChange();
}
'''
write(p,s)
# Compact wheel source tiles; excessive connection rows scroll independently
# rather than squeezing the macro rack to nothing.
p="src/interface/editor_sections/extra_mod_section.h"
replace(p,"class ExtraModSection : public SynthSection {","class ExtraModSection : public SynthSection, private Timer {")
replace(p,"    std::unique_ptr<ModulationTabSelector> other_modulations_;","""    void timerCallback() override;
    class WheelViewport : public Viewport {
      public:
        std::function<void()> changed;
        void visibleAreaChanged(const Rectangle<int>& a) override {
          Viewport::visibleAreaChanged(a);
          if(changed) changed();
        }
    };
    SynthBase* synth_=nullptr;
    int wheel_counts_[2]={};
    bool layout_wheels_=false;
    WheelViewport wheel_viewport_;
    std::unique_ptr<ModulationTabSelector> other_modulations_;""")
replace(p,"class MacroKnobSection;","class MacroKnobSection;\nclass SynthBase;")
p="src/interface/editor_sections/extra_mod_section.cpp"
replace(p,'#include "synth_gui_interface.h"','#include "synth_gui_interface.h"\n#include "full_interface.h"')
replace(p,'  other_modulations_->setVertical(true);','''  other_modulations_->setVertical(true);
  other_modulations_->setExternalLayout(true);
  synth_=synth_data->synth;
  for(int i=0;i<2;++i) other_modulations_->getButton(i)->setCompactRows(true);
  addAndMakeVisible(wheel_viewport_);
  wheel_viewport_.setViewedComponent(other_modulations_.get(),false);
  wheel_viewport_.setScrollBarsShown(false,false,true,false);
  wheel_viewport_.changed=[this] {
    if(layout_wheels_) return;
    repaintBackground();
    if(auto* full=findParentComponentOfClass<FullInterface>()) full->modulationRackScrolled();
  };
  startTimerHz(12);''')
replace(p,'ExtraModSection::~ExtraModSection() { }','''ExtraModSection::~ExtraModSection() {
  stopTimer();
  wheel_viewport_.changed={};
  wheel_viewport_.setViewedComponent(nullptr,false);
}''')
body(p,'void ExtraModSection::paintBackground(Graphics& g)', '''paintChildBackground(g,macro_knobs_.get());
  g.saveState();
  g.reduceClipRegion(wheel_viewport_.getBounds());
  paintChildBackground(g,other_modulations_.get());
  g.restoreState();''')
replace(p,"paintTabShadow(g, other_modulations_->getBounds());","paintTabShadow(g, wheel_viewport_.getBounds());")
body(p,'void ExtraModSection::resized()', '''if(getWidth()<=0 || getHeight()<=0) return;
  layout_wheels_=true;
  int padding=std::max(1,(int)getPadding());
  int card_width=std::max(1,getWidth()-(int)findValue(Skin::kLargePadding));
  int heights[2];
  for(int i=0;i<2;++i) heights[i]=other_modulations_->getButton(i)->compactHeight(card_width,wheel_counts_[i]);
  int total=heights[0]+heights[1]+padding;
  int wheel_height=std::min(total,std::max(1,getHeight()*2/3));
  int macro_height=std::max(1,getHeight()-wheel_height-padding);
  macro_knobs_->setBounds(0,0,getWidth(),macro_height);
  wheel_viewport_.setBounds(0,macro_height+padding,card_width,wheel_height);
  other_modulations_->setSize(card_width,total);
  other_modulations_->getButton(0)->setBounds(0,0,card_width,heights[0]);
  other_modulations_->getButton(1)->setBounds(0,heights[0]+padding,card_width,heights[1]);
  other_modulations_->setFontSize(getModFontSize());
  layout_wheels_=false;
  SynthSection::resized();''')
s=read(p)
s+='''
void ExtraModSection::timerCallback() {
  if(!synth_ || !isShowing()) return;
  int counts[2]={(int)synth_->getSourceConnections("pitch_wheel").size(),
                 (int)synth_->getSourceConnections("mod_wheel").size()};
  if(counts[0]==wheel_counts_[0] && counts[1]==wheel_counts_[1]) return;
  wheel_counts_[0]=counts[0]; wheel_counts_[1]=counts[1];
  if(auto* full=findParentComponentOfClass<FullInterface>()) {
    ScopedLock lock(full->rackGraphicsLock());
    resized(); repaintBackground(); full->modulationRackScrolled();
  }
}
'''
write(p,s)

# Expanded, mixed generator/filter voice scheduler and four-way audio-rate fan-in.
for filename in ("voice_patch_router.h","expanded_audio_test.h"):
    write("src/synthesis/modules/"+filename,
          (Path(__file__).resolve().parent/"modular"/filename).read_text(encoding="utf-8"))
p="src/synthesis/modules/producers_module.h"
replace(p,"      void process(int num_samples) override;",'''      void process(int num_samples) override;
      void preparePatch(int num_samples);
      bool patchOscillatorActive(int slot) const;
      uint16_t patchLegacyDependencies(int slot) const;
      void silencePatchOscillator(int slot);
      const poly_float* patchSignal(int slot) const;
      void processPatchOscillator(int slot,int samples,const poly_float* pitch,float semitones,
                                  const poly_float* phase,float cycles,const poly_float* level,float depth);''')
p="src/synthesis/modules/producers_module.cpp"
# Existing legacy ordering, FM/RM, summation and automation path are retained.
# Explicit graphs are now rendered by VoicePatchRouter, never this old split router.
s=read(p)
a=s.index("    vita_mod::AudioPlan routing;",s.index("void ProducersModule::process("))
b=s.index("      auto distortion",a)
s=s[:a]+'''    using Plan = OscillatorExecutionPlan<kNumOscillators>;
    std::array<Plan::Node, kNumOscillators> nodes{};
    for (int i = 0; i < kNumOscillators; ++i) {
      auto* module = oscillators_[i];
      nodes[i].active = module->isProcessingEnabled();
      if (!nodes[i].active) continue;
'''+s[b:]
a=s.index("      auto signal=[&]",s.index("void ProducersModule::process("))
b=s.index("\n    }\n\n    poly_float* filter1_output",a)
s=s[:a]+'''      auto* oscillator=static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[dest]));
      oscillator->setPatchModulation(nullptr,0.f,nullptr,0.f);
      oscillator->process(num_samples);'''+s[b:]
a=s.index("    if (routing.explicitRouting()) {",s.index("void ProducersModule::process("))
b=s.index("    // Legacy presets",a)
s=s[:a]+s[b:]
idx=s.rindex("} // namespace vital")
s=s[:idx]+'''
  void ProducersModule::preparePatch(int num_samples) {
    SynthModule::process(num_samples);
    getLocalProcessor(sampler_)->process(num_samples);
    for(int i=0;i<kNumOutputs;++i) utils::zeroBuffer(output(i)->buffer,num_samples);
  }
  bool ProducersModule::patchOscillatorActive(int slot) const { return oscillators_[slot]->isProcessingEnabled(); }
  uint16_t ProducersModule::patchLegacyDependencies(int slot) const {
    uint16_t mask=0;
    auto distortion=oscillators_[slot]->getDistortionType();
    if(SynthOscillator::isFirstModulation(distortion)) mask|=uint16_t(1u<<getFirstModulationIndex(slot));
    if(SynthOscillator::isSecondModulation(distortion)) mask|=uint16_t(1u<<getSecondModulationIndex(slot));
    return mask;
  }
  void ProducersModule::silencePatchOscillator(int slot) {
    static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[slot]))->silence();
  }
  const poly_float* ProducersModule::patchSignal(int slot) const {
    return slot==kNumOscillators ? sampler_->output(SampleModule::kLevelled)->buffer
                               : oscillators_[slot]->output(OscillatorModule::kLevelled)->buffer;
  }
  void ProducersModule::processPatchOscillator(int slot,int samples,const poly_float* pitch,float semitones,
                                               const poly_float* phase,float cycles,const poly_float* level,float depth) {
    auto* module=static_cast<OscillatorModule*>(getLocalProcessor(oscillators_[slot]));
    module->setPatchModulation(pitch,semitones,phase,cycles);
    module->process(samples);
    if(level) {
      auto* signal=oscillators_[slot]->output(OscillatorModule::kLevelled)->buffer;
      for(int n=0;n<samples;++n) signal[n]*=poly_float(1.f)+utils::clamp(level[n],-1.f,1.f)*depth;
    }
  }
'''+s[idx:]
write(p,s)
p="src/synthesis/modules/filters_module.h"
replace(p,"      void processExplicit(int num_samples, const vita_mod::AudioPlan& routing);",'''      void preparePatch(int samples);
      void processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones);
      void routePatchSignal(uint8_t destinations,const poly_float* buffer,int samples);
      const poly_float* patchSignal(int slot) const;''')
replace(p,"    protected:\n      const vita_mod::AudioPlan*",'''    protected:
      FilterModule* patchModule(int slot) const { return slot==0?filter_1_:slot==1?filter_2_:extra_filters_[slot-2]; }
      Output* patchInput(int slot) const { return slot==0?filter_1_input_.get():slot==1?filter_2_input_.get():extra_inputs_[slot-2].get(); }
      const vita_mod::AudioPlan*''')
p="src/synthesis/modules/filters_module.cpp"
s=read(p)
a=s.index("  void FiltersModule::processExplicit(")
b=s.index("  void FiltersModule::process(int num_samples)",a)
s=s[:a]+'''  void FiltersModule::preparePatch(int samples) {
    for(int i=0;i<kNumFilters;++i) {
      auto* in=patchInput(i);
      in->buffer=in->owned_buffer.get();
      utils::zeroBuffer(in->buffer,samples);
    }
    utils::zeroBuffer(output(kEffectsOut)->buffer,samples);
    utils::zeroBuffer(output(kDirectOut)->buffer,samples);
  }
  void FiltersModule::processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones) {
    auto* module=static_cast<FilterModule*>(getLocalProcessor(patchModule(slot)));
    module->setPatchCutoff(cutoff,semitones);
    module->process(samples);
  }
  const poly_float* FiltersModule::patchSignal(int slot) const {
    auto* module=patchModule(slot);
    return module->isOn()?module->output()->buffer:patchInput(slot)->buffer;
  }
  void FiltersModule::routePatchSignal(uint8_t destinations,const poly_float* buffer,int samples) {
    using R=vita_mod::AudioPlan;
    if(!buffer) return;
    for(int i=0;i<kNumFilters;++i) if(destinations&R::filterBit(i)) {
      auto* dest=patchInput(i)->buffer;
      utils::addBuffers(dest,dest,buffer,samples);
    }
    if(destinations&R::kEffects) utils::addBuffers(output(kEffectsOut)->buffer,output(kEffectsOut)->buffer,buffer,samples);
    if(destinations&R::kMaster) utils::addBuffers(output(kDirectOut)->buffer,output(kDirectOut)->buffer,buffer,samples);
  }

'''+s[b:]
write(p,s)
replace(p,'''    if (audio_routing_ && audio_routing_->explicitRouting()) {
      processExplicit(num_samples, *audio_routing_);
      return;
    }''','''    for(int i=0;i<kNumFilters;++i)
      static_cast<FilterModule*>(getLocalProcessor(patchModule(i)))->setPatchCutoff(nullptr,0.f);''')
p="src/synthesis/modules/filter_module.h"
replace(p,"  class CombModule;","  class CombModule;\n  class PatchCutoffProcessor;")
replace(p,"      void hardReset() override;","      void hardReset() override;\n      void setPatchCutoff(const poly_float* buffer,float semitones);")
replace(p,"      Output* filter_mix_;","      Output* filter_mix_;\n      PatchCutoffProcessor* patch_cutoff_=nullptr;")
p="src/synthesis/modules/filter_module.cpp"
replace(p,"namespace vital {",'''namespace vital {
  // Inserted after Vital's native base + keytrack + modulation sum, before
  // each supported model's existing sample-resolution MIDI cutoff input.
  class PatchCutoffProcessor : public Processor {
   public:
    PatchCutoffProcessor() : Processor(1,1) {}
    Processor* clone() const override { return new PatchCutoffProcessor(*this); }
    void setSignal(const poly_float* buffer,float semitones) { signal_=buffer; depth_=semitones; }
    void process(int samples) override {
      auto* dest=output()->buffer;
      const auto* base=input()->source->buffer;
      if(!signal_ || depth_==0.f) { utils::copyBuffer(dest,base,samples); return; }
      for(int n=0;n<samples;++n)
        dest[n]=utils::clamp(base[n]+utils::clamp(signal_[n],-1.f,1.f)*depth_,8.f,136.f);
    }
   private:
    const poly_float* signal_=nullptr;
    float depth_=0.f;
  };

  void FilterModule::setPatchCutoff(const poly_float* buffer,float semitones) {
    if(patch_cutoff_) static_cast<PatchCutoffProcessor*>(getLocalProcessor(patch_cutoff_))->setSignal(buffer,semitones);
  }''')
replace(p,'    Output* midi_cutoff = createModControl(prefix_ + "_cutoff", true, true, current_keytrack->output());','''    Output* midi_cutoff = createModControl(prefix_ + "_cutoff", true, true, current_keytrack->output());
    for(int i=1;i<=kNumFilters;++i) if(prefix_=="filter_"+std::to_string(i)) {
      patch_cutoff_=new PatchCutoffProcessor();
      patch_cutoff_->plug(midi_cutoff);
      addProcessor(patch_cutoff_);
      midi_cutoff=patch_cutoff_->output();
      break;
    }''')
# Wrap existing sibling modules in a single voice-local scheduling context.
p="src/synthesis/modules/synth_voice_handler.h"
replace(p,'#include "producers_module.h"','#include "producers_module.h"\n#include "voice_patch_router.h"')
replace(p,"      ProducersModule* producers_;","      ProducersModule* producers_;\n      VoicePatchRouter* voice_patch_router_=nullptr;")
p="src/synthesis/modules/synth_voice_handler.cpp"
replace(p,"    createNoteArticulation();\n    createProducers();","""    createNoteArticulation();
    voice_patch_router_=new VoicePatchRouter(audio_routing_);
    addSubmodule(voice_patch_router_);
    addProcessor(voice_patch_router_);
    createProducers();""")
replace(p,"    createFilters(note_from_reference_->output());","    createFilters(note_from_reference_->output());\n    voice_patch_router_->setModules(producers_,filters_module_);")
replace(p,"    addSubmodule(producers_);\n    addProcessor(producers_);","    voice_patch_router_->addSubmodule(producers_);\n    voice_patch_router_->addProcessor(producers_);")
replace(p,"    addSubmodule(filters_module_);\n    addProcessor(filters_module_);","    voice_patch_router_->addSubmodule(filters_module_);\n    voice_patch_router_->addProcessor(filters_module_);")
# UI: cutoff slider is rectangular, same interaction as pitch/phase text targets.
p="src/interface/editor_sections/filter_section.h"
replace(p,"    RackGrabHandle* grabHandle() { return title_drag_.get(); }","""    RackGrabHandle* grabHandle() { return title_drag_.get(); }
    Rectangle<int> audioCutoffBounds() const;""")
p="src/interface/editor_sections/filter_section.cpp"
replace(p,"void FilterSection::resized() {","""Rectangle<int> FilterSection::audioCutoffBounds() const {
  return cutoff_ && cutoff_->isVisible()?cutoff_->getBounds():Rectangle<int>();
}
void FilterSection::resized() {""")
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,"  vita_mod::PatchGraph graph;\n  if(!graph.load(state)) return;\n  auto& controls=",'''  for(auto& m:state.modules) if(m.kind==vita_mod::Kind::Filter) {
    bool present=false;
    for(const auto& p:m.ports) if(p.key=="cutoff") present=true;
    if(!present) { m.ports.push_back({"cutoff",vita_mod::PortKind::Parameter,true}); upgraded=true; }
  }
  vita_mod::PatchGraph graph;
  if(!graph.load(state)) return;
  auto& controls=''')
replace(p,'''    for(bool input:{true,false})
      add(id,input,getLocalPoint(editor,editor->audioJackPoint(input)),filter_viewport_.getBounds(),gold,String(),0.f,"",{},owner,input?1:2);''','''    for(bool input:{true,false})
      add(id,input,getLocalPoint(editor,editor->audioJackPoint(input)),filter_viewport_.getBounds(),gold,String(),0.f,"",{},owner,input?1:2);
    auto cutoff=editor->audioCutoffBounds();
    if(!cutoff.isEmpty()) {
      auto bounds=getLocalArea(editor,cutoff).reduced(2);
      float radius=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      if(radius>0.f) add(id,true,bounds.getCentre(),filter_viewport_.getBounds(),gold,String(),radius,"cutoff",bounds);
    }''')
replace(p,'matches[i].to.port=="phase")','matches[i].to.port=="phase" || matches[i].to.port=="cutoff")')
# Add a source choice to the cable/parameter right-click menu.
replace(p,'''    options.addItem(int(i+1),"Disconnect "+label);''','''    if(matches[i].to.port=="level" || matches[i].to.port=="pitch" ||
       matches[i].to.port=="phase" || matches[i].to.port=="cutoff")
      options.addItem(int(20000+i),"Adjust depth: "+label);
    options.addItem(int(i+1),"Disconnect "+label);''')
replace(p,'''    if(revision!=patch_revision_ || selection<=0) return;
    if(selection!=10000''','''    if(revision!=patch_revision_ || selection<=0) return;
    if(selection>=20000 && size_t(selection-20000)<matches.size()) {
      preferred_depth_=matches[size_t(selection-20000)];
      hidePatchDepth();
      return;
    }
    if(selection!=10000''')
replace(p,'''patch_overlay_->depthTargetFor(depth_cable_.to,target)''','''patch_overlay_->depthTargetFor(depth_cable_.to,target,depth_cable_.from)''')
replace(p,'''patch_overlay_->depthTargetAt(mouse.toFloat(),hovered)''','''patch_overlay_->depthTargetAt(mouse.toFloat(),hovered,preferred_depth_)''')
replace(p,'''  showPatchContext(patch_depth_dial_->getBounds().getCentre(),{depth_cable_});''','''  std::vector<vita_mod::Cable> matches;
  for(const auto& c:visible_patch_.cables) if(c.to==depth_cable_.to) matches.push_back(c);
  showPatchContext(patch_depth_dial_->getBounds().getCentre(),std::move(matches));''')
p="src/interface/editor_sections/synthesis_interface.h"
replace(p,"    vita_mod::Cable depth_cable_;","    vita_mod::Cable depth_cable_,preferred_depth_;")
# Native end-to-end tests added below.
p="src/standalone/main.cpp"
replace(p,'#include "pitch_phase_test.h"','#include "pitch_phase_test.h"\n#include "expanded_audio_test.h"')
replace(p,"        bool pitch_phase_ok = vita_mod::pitchPhaseSelfTest();","""        bool pitch_phase_ok = vita_mod::pitchPhaseSelfTest();
        bool expansion_ok = vita_mod::expandedAudioSelfTest();
        std::cout << "Expanded audio graph and fan-in: " << (expansion_ok?"passed":"failed") << newLine;""")
replace(p,"&& am_plan_ok && pitch_phase_ok;","&& am_plan_ok && pitch_phase_ok && expansion_ok;")
replace(p,'''          ok=ok && pm_ok;''','''          ok=ok && pm_ok;
          // Exercise cutoff at audio frequency, a filter as a silent
          // modulation-only source, and two simultaneous routes.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            auto prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_level"]->set(i==8?1.f:.7f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_8_transpose"]->set(24.f);
          controls["filter_4_rack_present"]->set(1.f);
          controls["filter_4_on"]->set(1.f);
          controls["filter_4_model"]->set(vital::constants::kDigital);
          controls["filter_4_cutoff"]->set(65.f);
          controls["filter_4_mix"]->set(1.f);
          controls["filter_4_resonance"]->set(.2f);
          PatchGraph expanded;
          auto ca=expanded.add(audioModule(Kind::Oscillator,0));
          auto mo=expanded.add(audioModule(Kind::Oscillator,7));
          auto fi=expanded.add(audioModule(Kind::Filter,3));
          auto eo=expanded.add(audioModule(Kind::Master));
          Cable cutoff{{mo,"out"},{fi,"cutoff"},0.f};
          bool dsp_ok=audioConnect(expanded,ca,fi)&&audioConnect(expanded,fi,eo)&&
                      expanded.connect(cutoff)&&synth.setModularAudioGraph(expanded.state());
          double cutoff_zero=motion();
          dsp_ok=dsp_ok&&expanded.setDepth(cutoff.from,cutoff.to,1.f)&&synth.setModularAudioGraph(expanded.state());
          double cutoff_active=motion();
          controls["osc_8_on"]->set(0.f);
          double cutoff_off=motion();
          dsp_ok=dsp_ok&&cutoff_zero>0&&cutoff_active>0&&cutoff_off>0&&
                 std::abs(cutoff_active-cutoff_zero)>cutoff_zero*.01&&
                 std::abs(cutoff_off-cutoff_zero)<cutoff_zero*.20;
          std::cout<<"Cutoff test: "<<(dsp_ok?"passed":"failed")<<newLine;
          std::cout<<"Audio-rate cutoff normalized motion zero/active/source off: "<<cutoff_zero<<", "<<cutoff_active<<", "<<cutoff_off<<newLine;
          // Rewire so the filter output is not audible directly. It drives
          // oscillator phase before the carrier is evaluated in the same block.
          controls["osc_8_on"]->set(1.f);
          controls["filter_4_cutoff"]->set(110.f);
          Cable returned{{fi,"out"},{ca,"phase"},0.f};
          Cable second{{mo,"out"},{ca,"phase"},0.f};
          cutoff.amount=1.f; // Disconnect the current cable, not its initial zero-depth snapshot.
          dsp_ok=dsp_ok&&expanded.disconnect(cutoff)&&expanded.disconnect(edge(ca,fi))&&
                 expanded.disconnect(edge(fi,eo))&&audioConnect(expanded,mo,fi)&&audioConnect(expanded,ca,eo)&&
                 expanded.connect(returned)&&expanded.connect(second)&&synth.setModularAudioGraph(expanded.state());
          std::cout<<"Filter-return patch rewired: "<<(dsp_ok?"yes":"no")<<newLine;
          double filter_zero=motion();
          dsp_ok=dsp_ok&&expanded.setDepth(returned.from,returned.to,1.f)&&synth.setModularAudioGraph(expanded.state());
          double filter_active=motion();
          dsp_ok=dsp_ok&&expanded.setDepth(second.from,second.to,-1.f)&&synth.setModularAudioGraph(expanded.state());
          double filter_fan_in=motion();
          auto expanded_state=synth.saveToJson();
          dsp_ok=dsp_ok&&synth.loadFromJson(expanded_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==expanded_state["vitamod_audio_graph"];
          controls["osc_8_on"]->set(0.f);
          double filter_off=motion();
          dsp_ok=dsp_ok&&filter_zero>0&&filter_active>0&&filter_fan_in>0&&filter_off>0&&
              std::abs(filter_active-filter_zero)>filter_zero*.01&&
              std::abs(filter_fan_in-filter_active)>filter_active*.01&&
              std::abs(filter_off-filter_zero)<filter_zero*.20;
          std::cout<<"Filter return normalized motion zero/active/fan-in/source off: "<<filter_zero<<", "<<filter_active<<", "<<filter_fan_in<<", "<<filter_off<<newLine;
          // Test inter-filter modulation and live polyphonic graph edits.
          controls["osc_8_on"]->set(1.f);
          controls["filter_1_rack_present"]->set(1.f);
          controls["filter_1_on"]->set(1.f);
          controls["filter_1_model"]->set(vital::constants::kDigital);
          controls["filter_1_cutoff"]->set(65.f);
          controls["filter_1_mix"]->set(1.f);
          controls["filter_1_resonance"]->set(.2f);
          PatchGraph cross;
          auto a2=cross.add(audioModule(Kind::Oscillator,0));
          auto m2=cross.add(audioModule(Kind::Oscillator,7));
          auto src_filter=cross.add(audioModule(Kind::Filter,3));
          auto dst_filter=cross.add(audioModule(Kind::Filter,0));
          auto master2=cross.add(audioModule(Kind::Master));
          Cable cross_mod{{src_filter,"out"},{dst_filter,"cutoff"},0.f};
          bool cross_ok=audioConnect(cross,m2,src_filter)&&audioConnect(cross,a2,dst_filter)&&
              audioConnect(cross,dst_filter,master2)&&cross.connect(cross_mod)&&synth.setModularAudioGraph(cross.state());
          double cross_zero=motion();
          cross_ok=cross_ok&&cross.setDepth(cross_mod.from,cross_mod.to,1.f)&&synth.setModularAudioGraph(cross.state());
          double cross_active=motion();
          cross_ok=cross_ok&&cross_zero>0&&cross_active>0&&std::abs(cross_active-cross_zero)>cross_zero*.01;
          engine->allSoundsOff();
          engine->noteOn(60,.7f,0,0); engine->noteOn(67,.7f,0,0); engine->noteOn(72,.5f,0,0);
          float poly_before=livePeak();
          cross_ok=cross_ok&&cross.disconnect(edge(dst_filter,master2))&&synth.setModularAudioGraph(cross.state());
          float poly_muted=livePeak();
          cross_ok=cross_ok&&audioConnect(cross,dst_filter,master2)&&synth.setModularAudioGraph(cross.state());
          float poly_after=livePeak();
          engine->allSoundsOff();
          cross_ok=cross_ok&&poly_before>0.0001f&&poly_muted>=0&&poly_muted<.001f&&poly_after>0.0001f;
          std::cout<<"Filter-to-filter cutoff zero/active: "<<cross_zero<<", "<<cross_active<<newLine;
          std::cout<<"Expanded graph held polyphonic notes before/mute/after: "<<poly_before<<", "<<poly_muted<<", "<<poly_after<<newLine;
          dsp_ok=dsp_ok&&cross_ok;
          std::cout<<"Expanded audio-rate DSP and state: "<<(dsp_ok?"passed":"failed")<<newLine;
          ok=ok&&dsp_ok;''')

# Comb reset history must include the whole sample-rate cutoff buffer, not
# only its first/last values (audio-rate modulation can peak inside the block).
p="src/synthesis/filters/comb_filter.cpp"
replace(p, """    poly_float min_midi_cutoff = utils::min(filter_state_.midi_cutoff_buffer[0],
                                            filter_state_.midi_cutoff_buffer[num_samples - 1]);""",
"""    poly_float min_midi_cutoff=filter_state_.midi_cutoff_buffer[0];
    for(int n=1;n<num_samples;++n)
      min_midi_cutoff=utils::min(min_midi_cutoff,filter_state_.midi_cutoff_buffer[n]);""")

# Expanded model-specific filter inputs and independent voice terminal envelopes.
write("src/synthesis/modules/patch_filter_parameter.h",
      (Path(__file__).resolve().parent/"modular"/"patch_filter_parameter.h").read_text())
p="src/synthesis/modules/filter_module.h"
replace(p,'#include "formant_module.h"','#include "formant_module.h"\n#include "patch_filter_parameter.h"')
replace(p,"      void setPatchCutoff(const poly_float* buffer,float semitones);","""      void setPatchCutoff(const poly_float* buffer,float semitones);
      void setPatchParameters(const PatchFilterSignals& signals);""")
replace(p,"      PatchCutoffProcessor* patch_cutoff_=nullptr;","""      PatchCutoffProcessor* patch_cutoff_=nullptr;
      std::array<PatchFilterParameter*,vita_mod::kFilterParams> patch_params_{};
      PatchFilterSignal patch_mix_;
      Output* patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale);""")
p="src/synthesis/modules/filter_module.cpp"
replace(p,"  FilterModule::FilterModule(std::string prefix) :","""  Output* FilterModule::patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale) {
    if(mono_) return base;
    auto* patch=new PatchFilterParameter(audio,min,max,scale);
    patch->plug(base); addProcessor(patch); patch_params_[int(param)]=patch;
    return patch->output();
  }
  void FilterModule::setPatchParameters(const PatchFilterSignals& signals) {
    for(int i=0;i<vita_mod::kFilterParams;++i) if(patch_params_[i])
      static_cast<PatchFilterParameter*>(getLocalProcessor(patch_params_[i]))->setSignal(signals[i]);
    patch_mix_=signals[int(vita_mod::FilterParam::Mix)];
    static_cast<FormantModule*>(getLocalProcessor(formant_filter_))->setPatchParameters(signals);
  }
  FilterModule::FilterModule(std::string prefix) :""")
for key,enum,minv,maxv,scale in [
    ("keytrack","Keytrack",-1,1,1),("resonance","Resonance",0,1,1),
    ("drive","Drive",0,20,20),("blend","Blend",0,2,1),("blend_transpose","BlendTranspose",0,84,48)]:
    var="keytrack_amount" if key=="keytrack" else key
    replace(p,f'    Output* {var} = createModControl(prefix_ + "_{key}");',
      f'    Output* {var} = patchParameter(createModControl(prefix_ + "_{key}"),vita_mod::FilterParam::{enum},false,{minv}.f,{maxv}.f,{scale}.f);')
replace(p,"        audio_out[i] = utils::interpolate(audio_in[i], audio_out[i], current_mix);","""        poly_float patched_mix=current_mix;
        if(patch_mix_.buffer && patch_mix_.depth!=0.f)
          patched_mix=utils::clamp(current_mix+utils::clamp(patch_mix_.buffer[i],-1.f,1.f)*patch_mix_.depth,0.f,1.f);
        audio_out[i] = utils::interpolate(audio_in[i], audio_out[i], patched_mix);""")
p="src/synthesis/modules/formant_module.h"
replace(p,'#include "formant_filter.h"','#include "formant_filter.h"\n#include "patch_filter_parameter.h"')
replace(p,"      void init() override;","""      void init() override;
      void setPatchParameters(const PatchFilterSignals& signals);""")
replace(p,"      bool mono_;","""      bool mono_;
      std::array<PatchFilterParameter*,vita_mod::kFilterParams> patch_params_{};
      Output* patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale);""")
p="src/synthesis/modules/formant_module.cpp"
replace(p,"  void FormantModule::init() {","""  Output* FormantModule::patchParameter(Output* base,vita_mod::FilterParam param,bool audio,float min,float max,float scale) {
    if(mono_) return base;
    auto* patch=new PatchFilterParameter(audio,min,max,scale);
    patch->plug(base); addProcessor(patch); patch_params_[int(param)]=patch;
    return patch->output();
  }
  void FormantModule::setPatchParameters(const PatchFilterSignals& signals) {
    for(int i=0;i<vita_mod::kFilterParams;++i) if(patch_params_[i])
      static_cast<PatchFilterParameter*>(getLocalProcessor(patch_params_[i]))->setSignal(signals[i]);
  }
  void FormantModule::init() {""")
for key,enum,audio,minv,maxv,scale in [
    ("formant_x","FormantX",True,"0.f","1.f","1.f"),("formant_y","FormantY",True,"0.f","1.f","1.f"),
    ("formant_transpose","FormantTranspose",True,"-12.f","12.f","12.f"),
    ("formant_resonance","FormantResonance",False,"0.3f","1.f","0.7f"),
    ("formant_spread","FormantSpread",False,"-1.f","1.f","1.f")]:
    args=", true, true" if audio else ""
    replace(p,f'    Output* {key} = createModControl(prefix_ + "_{key}"{args});',
      f'    Output* {key} = patchParameter(createModControl(prefix_ + "_{key}"{args}),vita_mod::FilterParam::{enum},{str(audio).lower()},{minv},{maxv},{scale});')
p="src/synthesis/modules/filters_module.h"
replace(p,"void processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones);",
          "void processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones,const PatchFilterSignals& signals);")
p="src/synthesis/modules/filters_module.cpp"
replace(p,"void FiltersModule::processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones) {",
          "void FiltersModule::processPatchFilter(int slot,int samples,const poly_float* cutoff,float semitones,const PatchFilterSignals& signals) {")
replace(p,"    module->setPatchCutoff(cutoff,semitones);","    module->setPatchCutoff(cutoff,semitones);\n    module->setPatchParameters(signals);")
replace(p,"    for(int i=0;i<kNumFilters;++i)\n      static_cast<FilterModule*>(getLocalProcessor(patchModule(i)))->setPatchCutoff(nullptr,0.f);",
"""    for(int i=0;i<kNumFilters;++i) {
      auto* module=static_cast<FilterModule*>(getLocalProcessor(patchModule(i)));
      module->setPatchCutoff(nullptr,0.f); module->setPatchParameters({});
    }""")
# Filter model changes must invalidate targets immediately, not only on scroll.
p="src/interface/editor_sections/filter_section.h"
replace(p,"    Rectangle<int> audioCutoffBounds() const;","""    std::function<void()> onPatchTargetsChanged;
    std::vector<std::pair<std::string,Rectangle<int>>> audioParameterBounds() const;""")
p="src/interface/editor_sections/filter_section.cpp"
replace(p,"""Rectangle<int> FilterSection::audioCutoffBounds() const {
  return cutoff_ && cutoff_->isVisible()?cutoff_->getBounds():Rectangle<int>();
}""","""std::vector<std::pair<std::string,Rectangle<int>>> FilterSection::audioParameterBounds() const {
  std::vector<std::pair<std::string,Rectangle<int>>> result;
  auto add=[&](const char* key,const std::unique_ptr<SynthSlider>& slider) {
    if(slider && slider->isVisible()) result.emplace_back(key,slider->getBounds());
  };
  add("cutoff",cutoff_); add("resonance",resonance_); add("blend",blend_);
  add("drive",drive_); add("mix",mix_); add("keytrack",keytrack_); add("blend_transpose",blend_transpose_);
  add("formant_x",formant_x_); add("formant_y",formant_y_); add("formant_transpose",formant_transpose_);
  add("formant_resonance",formant_resonance_); add("formant_spread",formant_spread_);
  return result;
}""")
replace(p,"  drive_->setVisible(!formant && !comb);","  drive_->setVisible(!formant && !comb);\n  if(onPatchTargetsChanged) onPatchTargetsChanged();")
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,"    auto* grip=filterAt(i)->grabHandle();","    filterAt(i)->onPatchTargetsChanged=[this]{ if(!setting_patch_values_) refreshPatchOverlay(); };\n    auto* grip=filterAt(i)->grabHandle();")
replace(p,"""    bool present=false;
    for(const auto& p:m.ports) if(p.key=="cutoff") present=true;
    if(!present) { m.ports.push_back({"cutoff",vita_mod::PortKind::Parameter,true}); upgraded=true; }""",
"""    for(const auto& port:vita_mod::audioModule(vita_mod::Kind::Filter).ports) if(port.kind==vita_mod::PortKind::Parameter) {
      bool present=false;
      for(const auto& p:m.ports) if(p.key==port.key) present=true;
      if(!present) { m.ports.push_back(port); upgraded=true; }
    }""")
replace(p,"""    auto cutoff=editor->audioCutoffBounds();
    if(!cutoff.isEmpty()) {
      auto bounds=getLocalArea(editor,cutoff).reduced(2);
      float radius=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      if(radius>0.f) add(id,true,bounds.getCentre(),filter_viewport_.getBounds(),gold,String(),radius,"cutoff",bounds);
    }""","""    for(const auto& param:editor->audioParameterBounds()) {
      auto bounds=getLocalArea(editor,param.second);
      float radius=0.5f*std::min(bounds.getWidth(),bounds.getHeight());
      bool linear=param.first=="cutoff" || param.first=="resonance" || param.first=="blend" ||
        param.first=="formant_x" || param.first=="formant_y" || param.first=="formant_transpose";
      if(radius>0.f) add(id,true,bounds.getCentre(),filter_viewport_.getBounds(),gold,String(),radius,param.first,
                        linear?bounds:Rectangle<int>());
    }""")
replace(p,'if(matches[i].to.port=="level" || matches[i].to.port=="pitch" || matches[i].to.port=="phase" || matches[i].to.port=="cutoff")',
          'if(vita_mod::parameterEndpoint(visible_patch_,matches[i].to.module,matches[i].to.port).module)')
replace(p,'if(matches[i].to.port=="level" || matches[i].to.port=="pitch" ||\n       matches[i].to.port=="phase" || matches[i].to.port=="cutoff")',
          'if(vita_mod::parameterEndpoint(visible_patch_,matches[i].to.module,matches[i].to.port).module)')
# Envelope selection retains original velocity/voice-amplitude and square law.
# All bounded envelopes keep running so switching to an envelope on a held note
# is deterministic; voice lifetime follows the greater of both terminal gains.
p="src/common/synth_parameters.cpp"
replace(p,"    int num_env_parameters = sizeof(env_parameter_list) / sizeof(ValueDetails);","""    static const ValueDetails terminal_envelopes[] = {
      { "out_envelope", 0x010d00, 0.0, kNumEnvelopes-1.0, 0.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "OUT Envelope", nullptr },
      { "fx_envelope", 0x010d00, 0.0, kNumEnvelopes-1.0, 0.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "FX Envelope", nullptr }
    };
    for(const auto& detail:terminal_envelopes) {
      details_lookup_[detail.name]=detail; details_list_.push_back(&details_lookup_[detail.name]);
    }
    static const ValueDetails envelope_presence[] = {
      { "rack_present", 0x010d00, 0.0, 1.0, 0.0, 0.0, 1.0,
        ValueDetails::kIndexed, false, "", "In Rack", strings::kOffOnNames }
    };
    for(int env=0;env<kNumEnvelopes;++env)
      addParameterGroup(envelope_presence,1,env,kEnvIdPrefix,kEnvNamePrefix);
    details_lookup_["env_1_rack_present"].default_value=1.f;
    int num_env_parameters = sizeof(env_parameter_list) / sizeof(ValueDetails);""")
p="src/synthesis/modules/envelope_module.cpp"
replace(p,"  void EnvelopeModule::init() {","  void EnvelopeModule::init() {\n    createBaseControl(prefix_ + \"_rack_present\");")
p="src/synthesis/modules/synth_voice_handler.h"
replace(p,"      Processor* amplitude_;","      Processor* amplitude_;\n      Processor* direct_amplitude_=nullptr;\n      Processor* terminal_voice_killer_=nullptr;")
p="src/synthesis/modules/synth_voice_handler.cpp"
replace(p,"namespace vital {","""namespace vital {
  class TerminalEnvelopeSelect : public Processor {
   public:
    TerminalEnvelopeSelect():Processor(2+kNumEnvelopes,2) {}
    Processor* clone() const override { return new TerminalEnvelopeSelect(*this); }
    void process(int samples) override {
      for(int bus=0;bus<2;++bus) {
        int slot=std::max(0,std::min(kNumEnvelopes-1,int(std::round(input(bus)->at(0)[0]))));
        utils::copyBuffer(output(bus)->buffer,input(2+slot)->source->buffer,samples);
      }
    }
  };
  class TerminalVoiceKiller : public Processor {
   public:
    TerminalVoiceKiller():Processor(2,1) {}
    Processor* clone() const override { return new TerminalVoiceKiller(*this); }
    void process(int samples) override {
      for(int n=0;n<samples;++n) output()->buffer[n]=utils::max(input(0)->at(n),input(1)->at(n));
    }
  };
""")
replace(p,"    direct_output_->plug(amplitude_, 1);","    direct_output_->plug(direct_amplitude_, 1);")
replace(p,"    setVoiceKiller(amplitude_->output());","    setVoiceKiller(terminal_voice_killer_->output());")
replace(p,"new EnvelopeModule(prefix, i == 0)","new EnvelopeModule(prefix, true)")
replace(p,"""    Processor* control_amplitude = new SmoothMultiply();
    control_amplitude->plug(amplitude_envelope_->output(Envelope::kValue), SmoothMultiply::kAudioRate);
    control_amplitude->plug(amplitude, SmoothMultiply::kControlRate);
    control_amplitude->plug(reset(), SmoothMultiply::kReset);

    amplitude_ = new Square();
    amplitude_->plug(control_amplitude);

    addProcessor(control_amplitude);
    addProcessor(amplitude_);""",
"""    auto* selector=new TerminalEnvelopeSelect();
    selector->plug(createBaseControl("fx_envelope"),0);
    selector->plug(createBaseControl("out_envelope"),1);
    for(int i=0;i<kNumEnvelopes;++i) selector->plug(envelopes_[i]->output(EnvelopeModule::kValue),2+i);
    addProcessor(selector);
    auto gain=[&](int bus)->Processor* {
      auto* control_amplitude=new SmoothMultiply();
      control_amplitude->plug(selector->output(bus),SmoothMultiply::kAudioRate);
      control_amplitude->plug(amplitude,SmoothMultiply::kControlRate);
      control_amplitude->plug(reset(),SmoothMultiply::kReset);
      auto* square=new Square(); square->plug(control_amplitude);
      addProcessor(control_amplitude); addProcessor(square);
      return square;
    };
    amplitude_=gain(0); direct_amplitude_=gain(1);
    terminal_voice_killer_=new TerminalVoiceKiller();
    terminal_voice_killer_->plug(amplitude_,0); terminal_voice_killer_->plug(direct_amplitude_,1);
    addProcessor(terminal_voice_killer_);""")
replace(p,"    for (int i = 1; i < kNumEnvelopes; ++i)\n      envelopes_[i]->enable(false);","    // Envelopes are terminal-selectable and must track every note event.")
replace(p,'    if (source != "env_1")','    if (source.compare(0,4,"env_")!=0)')
# INIT and envelope presence persistence.
p="src/common/load_save.cpp"
replace(p,'  save_info["vitamod_macro_order"] = "";','  save_info["vitamod_macro_order"] = "1";')
p="src/interface/editor_sections/modulation_interface.cpp"
replace(p,"    source_order_.push_back(button);\n    resized();","""    source_order_.push_back(button);
    if(group==0 && synth_) {
      synth_->valueChangedInternal(button->getName().toStdString()+"_rack_present",1.f);
      if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
    }
    resized();""")
replace(p,"      bool used = false;\n      for (auto* connection : connections) {","""      bool used = false;
      if(g==0) {
        used=i==0 || controls.at(name+"_rack_present")->value()>.5f ||
          int(controls.at("out_envelope")->value())==i || int(controls.at("fx_envelope")->value())==i;
      }
      for (auto* connection : connections) {""")
replace(p,"          if (control.first.compare(0, prefix.size(), prefix) != 0) continue;","          if (control.first.compare(0, prefix.size(), prefix) != 0 || control.first==name+\"_rack_present\") continue;")
replace(p,'    PopupItems options; options.addItem(1,"Remove modulator");','    PopupItems options; options.addItem(1,button->getName()=="env_1"?"Reset ENV 1":"Remove modulator");')
replace(p,"  button->setActiveModulation(false);","""  if(name.compare(0,4,"env_")==0) {
    int slot=std::stoi(name.substr(4))-1;
    for(const char* bus:{"out_envelope","fx_envelope"}) if(int(synth_->getControls().at(bus)->value())==slot)
      synth_->valueChangedInternal(bus,0.f);
  }
  button->setActiveModulation(false);""")
replace(p,"  source_order_.erase(std::remove(source_order_.begin(),source_order_.end(),button),source_order_.end());","  if(name!=\"env_1\") source_order_.erase(std::remove(source_order_.begin(),source_order_.end(),button),source_order_.end());")
replace(p,"      if (used) {\n        source_order_.push_back(button);",
"""      if (used) {
        if(g==0) controls.at(name+"_rack_present")->set(1.f);
        source_order_.push_back(button);""")
# Selectors within the scrolling filter terminal cards.
p="src/interface/editor_sections/synthesis_interface.h"
replace(p,"    SynthBase* rack_synth_;","""    SynthBase* rack_synth_;
    std::unique_ptr<OpenGlToggleButton> terminal_env_[2];
    void showTerminalEnvelope(int bus);
    void updateTerminalEnvelopes();""")
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,"  patch_overlay_ = std::make_unique<AudioPatchOverlay>();","""  for(int i=0;i<2;++i) {
    terminal_env_[i]=std::make_unique<OpenGlToggleButton>(i==0?"OUT Envelope":"FX Envelope");
    auto* b=terminal_env_[i].get(); b->setLookAndFeel(TextLookAndFeel::instance());
    b->setClickingTogglesState(false); b->setText("ENV 1");
    b->setTooltip("Select the voice envelope for this output");
    filter_content_.addAndMakeVisible(b); addOpenGlComponent(b->getGlComponent());
    b->onClick=[this,i]{showTerminalEnvelope(i);};
  }
  patch_overlay_ = std::make_unique<AudioPatchOverlay>();""")
replace(p,'      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23),Justification::centred,false);',
          '      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23).withTrimmedBottom(card.getHeight()/3),Justification::centred,false);')
replace(p,"  int total_filter=std::max(filter_rack_width,x-padding);","""  for(int i=0;i<2;++i) {
    auto* b=terminal_env_[i].get();
    b->setVisible(patch_mode_); b->getGlComponent()->setVisible(patch_mode_);
    if(patch_mode_) {
      int h=std::max(1,(patch_panel_.getHeight()-padding)/2);
      Rectangle<int> card(patch_panel_.getX(),i*(h+padding),patch_panel_.getWidth(),h);
      b->setBounds(card.removeFromBottom(std::max(heading,h/3)).reduced(6,3));
    }
  }
  updateTerminalEnvelopes();
  int total_filter=std::max(filter_rack_width,x-padding);""")
replace(p,"void SynthesisInterface::timerCallback() {","""void SynthesisInterface::updateTerminalEnvelopes() {
  if(!rack_synth_) return;
  auto& controls=rack_synth_->getControls();
  for(int i=0;i<2;++i) {
    auto* b=terminal_env_[i].get(); if(!b) continue;
    String name="ENV "+String(1+int(controls.at(i==0?"out_envelope":"fx_envelope")->value()));
    if(b->getButtonText()!=name) b->setText(name);
  }
}
void SynthesisInterface::showTerminalEnvelope(int bus) {
  if(!rack_synth_) return;
  auto& controls=rack_synth_->getControls();
  const std::string key=bus==0?"out_envelope":"fx_envelope";
  int selected=int(controls.at(key)->value());
  PopupItems options;
  for(int i=0;i<vital::kNumEnvelopes;++i) {
    if(i==0 || i==selected || controls.at("env_"+std::to_string(i+1)+"_rack_present")->value()>.5f)
      options.addItem(i+1,"ENV "+std::to_string(i+1),i==selected);
  }
  auto* anchor=terminal_env_[bus].get();
  showPopupSelector(anchor,{0,anchor->getHeight()},options,[this,key](int choice) {
    if(choice<1 || choice>vital::kNumEnvelopes) return;
    rack_synth_->valueChangedInternal(key,float(choice-1));
    updateTerminalEnvelopes();
    if(auto* gui=findParentComponentOfClass<SynthGuiInterface>()) gui->notifyChange();
  });
}
void SynthesisInterface::timerCallback() {
  updateTerminalEnvelopes();""")
p="src/standalone/main.cpp"
replace(p,'synth.getMacroRackOrder().isEmpty()', 'synth.getMacroRackOrder()=="1"',count=2)


p="src/standalone/main.cpp"
replace(p,'          ok=ok&&dsp_ok;','''          ok=ok&&dsp_ok;
          // Formant controls must address their real DSP inputs, not cutoff.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1||i==8?1.f:0.f);
            controls[prefix+"_level"]->set(i==8?1.f:.7f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_8_transpose"]->set(12.f);
          controls["filter_4_rack_present"]->set(1.f);
          controls["filter_4_on"]->set(1.f);
          controls["filter_4_model"]->set(vital::constants::kFormant);
          controls["filter_4_style"]->set(0.f);
          controls["filter_4_formant_x"]->set(.5f);
          controls["filter_4_mix"]->set(1.f);
          PatchGraph model_patch;
          auto mc=model_patch.add(audioModule(Kind::Oscillator,0));
          auto ms=model_patch.add(audioModule(Kind::Oscillator,7));
          auto mf=model_patch.add(audioModule(Kind::Filter,3));
          auto mout=model_patch.add(audioModule(Kind::Master));
          auto fxc=model_patch.add(audioModule(Kind::FxLane));
          Cable formant{{ms,"out"},{mf,"formant_x"},0.f};
          bool model_ok=audioConnect(model_patch,mc,mf)&&audioConnect(model_patch,mf,mout)&&
              audioConnect(model_patch,fxc,mout)&&model_patch.connect(formant)&&synth.setModularAudioGraph(model_patch.state());
          double formant_zero=motion();
          model_ok=model_ok&&model_patch.setDepth(formant.from,formant.to,1.f)&&synth.setModularAudioGraph(model_patch.state());
          double formant_active=motion();
          model_ok=model_ok&&model_patch.setDepth(formant.from,formant.to,0.f)&&synth.setModularAudioGraph(model_patch.state());
          Cable mixmod{{ms,"out"},{mf,"mix"},1.f};
          model_ok=model_ok&&model_patch.connect(mixmod)&&synth.setModularAudioGraph(model_patch.state());
          double mix_active=motion();
          model_ok=model_ok&&formant_zero>0&&formant_active>0&&mix_active>0&&
              std::abs(formant_active-formant_zero)>formant_zero*.001&&std::abs(mix_active-formant_zero)>formant_zero*.001;
          std::cout<<"Formant X and wet/dry modulation: "<<formant_zero<<", "<<formant_active<<", "<<mix_active<<newLine;
          // Independent per-voice amplitude selection on the direct and FX inputs.
          controls["env_2_rack_present"]->set(1.f);
          controls["env_2_attack"]->set(0.f);
          controls["env_2_decay"]->set(0.f);
          controls["env_2_sustain"]->set(0.f);
          controls["env_2_release"]->set(0.f);
          controls["out_envelope"]->set(1.f);
          controls["fx_envelope"]->set(0.f);
          controls["filter_4_on"]->set(0.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          float direct_silent=livePeak();
          controls["out_envelope"]->set(0.f); float direct_live=livePeak();
          controls["out_envelope"]->set(1.f);
          model_ok=model_ok&&model_patch.disconnect(edge(mf,mout))&&audioConnect(model_patch,mf,fxc)&&synth.setModularAudioGraph(model_patch.state());
          float fx_live=livePeak();
          controls["fx_envelope"]->set(1.f); float fx_silent=livePeak();
          auto envelope_state=synth.saveToJson();
          model_ok=model_ok&&synth.loadFromJson(envelope_state)&&controls["out_envelope"]->value()==1.f&&
              controls["fx_envelope"]->value()==1.f&&controls["env_2_rack_present"]->value()==1.f&&
              direct_silent>=0.f&&direct_silent<.001f&&direct_live>.01f&&fx_live>.01f&&fx_silent>=0.f&&fx_silent<.001f;
          synth.loadInitPreset();
          model_ok=model_ok&&controls["out_envelope"]->value()==0.f&&controls["fx_envelope"]->value()==0.f&&
              controls["env_1_rack_present"]->value()==1.f&&controls["env_2_rack_present"]->value()==0.f;
          std::cout<<"Terminal envelopes OUT silent/live, FX live/silent: "<<direct_silent<<", "<<direct_live<<", "<<fx_live<<", "<<fx_silent<<newLine;
          std::cout<<"Model inputs and terminal envelope state: "<<(model_ok?"passed":"failed")<<newLine;
          ok=ok&&model_ok;''')

# Unified control source bridge: typed sources share the same fixed compiled
# banks and signed depths as audio sources. Their native DSP remains upstream.
write("src/synthesis/modules/control_source_catalog.h",
      (Path(__file__).resolve().parent/"modular"/"control_source_catalog.h").read_text())
p="src/interface/editor_sections/filter_section.cpp"
# Match the actual OpenGL slider geometry: not the generous hit rectangles.
replace(p,'#include "filter_section.h"','#include "filter_section.h"\n#include "cable_geometry.h"')
replace(p,'    if(slider && slider->isVisible()) result.emplace_back(key,slider->getBounds());','''    if(!slider || !slider->isVisible()) return;
    auto bounds=slider->getBounds();
    if(slider->isRotaryQuad()) {
      auto ring=vita_mod::knobRing(float(bounds.getX()),float(bounds.getY()),float(bounds.getWidth()),float(bounds.getHeight()),
        slider->findValue(Skin::kKnobOffset),slider->findValue(Skin::kKnobArcSize),
        slider->getKnobSizeScale(),slider->findValue(Skin::kKnobArcThickness));
      bounds=Rectangle<float>(ring.center.x-ring.radius,ring.center.y-ring.radius,2*ring.radius,2*ring.radius).getSmallestIntegerContainer();
    } else {
      int margin=std::max(0,int(slider->findValue(Skin::kWidgetMargin)-.5f));
      int width=std::max(3,slider->getLinearSliderWidth()+2);
      if(slider->isHorizontalQuad())
        bounds=Rectangle<int>(bounds.getX()+margin,bounds.getCentreY()-width/2,
          std::max(1,bounds.getWidth()-2*margin),width);
      else if(slider->isVerticalQuad())
        bounds=Rectangle<int>(bounds.getCentreX()-width/2,bounds.getY()+margin,
          width,std::max(1,bounds.getHeight()-2*margin));
    }
    result.emplace_back(key,bounds);''')
p="src/common/synth_base.h"
replace(p,'return it == save_info_.end() ? String() : it->second;',
          'return it == save_info_.end() ? String("1") : it->second;')
replace(p,"    bool getModularAudioGraph(vita_mod::GraphState& graph) const;","""    bool getModularAudioGraph(vita_mod::GraphState& graph) const;
    bool hasModularControlSource(const std::string& binding) const;
    bool removeModularControlSource(const std::string& binding);
    uint64_t modularGraphRevision() const { return modular_graph_revision_.load(); }""")
replace(p,"    bool modular_audio_enabled_ = false;","    bool modular_audio_enabled_ = false;\n    std::atomic<uint64_t> modular_graph_revision_{0};")
p="src/common/synth_base.cpp"
replace(p,"  engine_->setModularAudioRouting(compiled);","  engine_->setModularAudioRouting(compiled);\n  modular_graph_revision_.fetch_add(1);")
replace(p,"  engine_->setModularAudioRouting(vita_mod::AudioPlan{});","  engine_->setModularAudioRouting(vita_mod::AudioPlan{});\n  modular_graph_revision_.fetch_add(1);")
replace(p,"void SynthBase::clearModularAudioGraph() {","""bool SynthBase::hasModularControlSource(const std::string& binding) const {
  const ScopedLock lock(modular_graph_lock_);
  return modular_audio_enabled_ && vita_mod::graphHasControlSource(modular_audio_graph_,binding);
}
bool SynthBase::removeModularControlSource(const std::string& binding) {
  vita_mod::GraphState state;
  if(!getModularAudioGraph(state)) return false;
  vita_mod::PatchGraph graph;
  if(!graph.load(state)) return false;
  for(const auto& m:state.modules) if(m.host_binding==binding && vita_mod::isControlSourceModule(m))
    return graph.erase(m.id)==vita_mod::EditResult::Changed && setModularAudioGraph(graph.state());
  return false;
}
void SynthBase::clearModularAudioGraph() {""")
p="src/synthesis/modules/synth_voice_handler.h"
replace(p,"      const vita_mod::AudioPlan* audio_routing_;","""      const vita_mod::AudioPlan* audio_routing_;
      std::array<Output*,vita_mod::kControlSources> patch_control_sources_{};
      uint64_t previous_patch_control_mask_=0;
      void updatePatchControlSources();""")
p="src/synthesis/modules/synth_voice_handler.cpp"
replace(p,"    VoiceHandler::init();","""    // Bind native source outputs as real processor inputs so dependency
    // ordering places them upstream of the graph router in every voice batch.
    static_assert(kNumMacros==8 && kNumEnvelopes==6 && kNumLfos==8 && kNumRandomLfos==4,
                  "Control source catalog must match native slots");
    for(int i=0;i<kNumMacros;++i)
      data_->mod_sources["macro_control_"+std::to_string(i+1)]=macros[i];
    for(int i=0;i<kNumRandomLfos;++i)
      data_->mod_sources["random_"+std::to_string(i+1)]=random_lfos_[i]->output();
    data_->mod_sources["random"]=random_->output();
    data_->mod_sources["stereo"]=stereo_->output();
    for(int i=0;i<vita_mod::kControlSources;++i) {
      auto* source=data_->mod_sources.at(vita_mod::controlSourceSpec(i).binding);
      patch_control_sources_[i]=source;
      voice_patch_router_->plug(source,i);
    }
    VoiceHandler::init();""")
replace(p,"  void SynthVoiceHandler::process(int num_samples) {","""  void SynthVoiceHandler::updatePatchControlSources() {
    uint64_t mask=audio_routing_?audio_routing_->control_mask:0;
    for(int i=0;i<vita_mod::kControlSources;++i) {
      auto kind=vita_mod::controlSourceSpec(i).kind;
      // Envelopes already run continuously for the terminal selectors.
      // Only the normally dormant LFO/random processors need activation.
      if(kind!=vita_mod::Kind::Lfo && kind!=vita_mod::Kind::Random &&
         std::string(vita_mod::controlSourceSpec(i).binding)!="random") continue;
      auto* source=patch_control_sources_[i];
      if(!source || !source->owner) continue;
      auto bit=uint64_t(1)<<i;
      if(mask&bit) source->owner->enable(true);
      else if(previous_patch_control_mask_&bit) {
        bool native=false;
        for(auto* processor:enabled_modulation_processors_)
          if(processor->input(ModulationConnectionProcessor::kModulationInput)->source==source) { native=true; break; }
        if(!native) source->owner->enable(false);
      }
    }
    previous_patch_control_mask_=mask;
  }
  void SynthVoiceHandler::process(int num_samples) {
    updatePatchControlSources();""")
# Avoid allocating std::string on the callback for source kind dispatch.
replace(p,'std::string(vita_mod::controlSourceSpec(i).binding)!="random"','i!=33')
p="src/interface/editor_sections/synthesis_interface.h"
replace(p,"    SynthBase* rack_synth_;","""    SynthBase* rack_synth_;
    uint64_t observed_graph_revision_=0;
    void showControlSourceMenu(Point<int> position,const vita_mod::Endpoint& target);""")
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,"  patch_overlay_->onConnect = [this](const vita_mod::Cable& c) { connectPatch(c); };","""  patch_overlay_->onConnect = [this](const vita_mod::Cable& c) { connectPatch(c); };
  patch_overlay_->onControlContext=[this](Point<int> point,const vita_mod::Endpoint& target) {
    showControlSourceMenu(point,target);
  };""")
replace(p,"  visible_patch_=state; ++patch_revision_;","  visible_patch_=state; ++patch_revision_;\n  observed_graph_revision_=gui->getSynth()->modularGraphRevision();")
replace(p,"  if(!gui) return;\n  vita_mod::GraphState state;\n  if(!gui->getSynth()->getModularAudioGraph(state)) {","""  if(!gui) return;
  observed_graph_revision_=gui->getSynth()->modularGraphRevision();
  vita_mod::GraphState state;
  if(!gui->getSynth()->getModularAudioGraph(state)) {""")
replace(p,"void SynthesisInterface::timerCallback() {\n  updateTerminalEnvelopes();","""void SynthesisInterface::timerCallback() {
  updateTerminalEnvelopes();
  if(rack_synth_ && observed_graph_revision_!=rack_synth_->modularGraphRevision())
    refreshPatchMode();""")
replace(p,"void SynthesisInterface::showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches) {","""void SynthesisInterface::showControlSourceMenu(Point<int> point,const vita_mod::Endpoint& target) {
  using namespace vita_mod;
  if(!rack_synth_ || !patch_mode_ || !parameterEndpoint(visible_patch_,target.module,target.port).module) return;
  auto attempt=[&](int i,PatchGraph& graph) {
    auto spec=controlSourceModule(i);
    auto id=boundModule(graph.state(),spec);
    if(!id) id=graph.add(spec);
    AudioPlan plan;
    return id && graph.connect({{id,"out"},target,.5f}) && compileAudioPlan(graph.state(),plan);
  };
  PopupItems menu;
  const char* groups[]={"Macros","Envelopes","LFOs","Random generators","Performance sources"};
  const int starts[]={0,8,14,22,26,36};
  for(int group=0;group<5;++group) {
    PopupItems submenu(groups[group]);
    for(int i=starts[group];i<starts[group+1];++i) {
      PatchGraph candidate;
      if(candidate.load(visible_patch_) && attempt(i,candidate)) submenu.addItem(i+1,controlSourceSpec(i).name);
    }
    if(submenu.size()) menu.addItem(submenu);
  }
  if(!menu.size()) return;
  unsigned revision=patch_revision_;
  showDualPopupSelector(this,point,getDualPopupWidth(),menu,[this,target,revision](int selection) {
    using namespace vita_mod;
    if(revision!=patch_revision_ || selection<1 || selection>kControlSources) return;
    PatchGraph graph;
    if(!graph.load(visible_patch_)) return;
    auto spec=controlSourceModule(selection-1);
    auto id=boundModule(graph.state(),spec);
    if(!id) id=graph.add(spec);
    if(id && graph.connect({{id,"out"},target,.5f})) publishPatch(graph.state());
  });
}
void SynthesisInterface::showPatchContext(Point<int> point, std::vector<vita_mod::Cable> matches) {""")
# Existing connected right-click menus expose the addition workflow too.
replace(p,'  options.addItem(10000,"Disconnect all");','''  options.addItem(10000,"Disconnect all");
  vita_mod::Endpoint add_target;
  for(const auto& c:matches) if(vita_mod::parameterEndpoint(visible_patch_,c.to.module,c.to.port).module) {
    add_target=c.to; break;
  }
  if(add_target.module) options.addItem(30000,"Add graph modulation");''')
replace(p,'showPopupSelector(this,point,options,[this,matches,revision](int selection) {','showPopupSelector(this,point,options,[this,matches,revision,add_target,point](int selection) {')
replace(p,'    if(revision!=patch_revision_ || selection<=0) return;','''    if(revision!=patch_revision_ || selection<=0) return;
    if(selection==30000 && add_target.module) { showControlSourceMenu(point,add_target); return; }''')
# Add graph source names to hover depth dial tooltips (control sources don't
# yet have cross-rack drawn cables).
replace(p,'  patch_depth_dial_->setTooltip(String(target.cable.to.port)+": "+String(int(std::round(target.cable.amount*100.f)))+"%");','''  String source_name;
  for(const auto& m:visible_patch_.modules) if(m.id==target.cable.from.module) { source_name=String(m.name)+" > "; break; }
  patch_depth_dial_->setTooltip(source_name+String(target.cable.to.port)+": "+String(int(std::round(target.cable.amount*100.f)))+"%");''')
# Reveal graph-connected sources in the existing rack, remove graph routes
# alongside legacy connections when a module is deleted.
p="src/interface/editor_sections/modulation_interface.cpp"
replace(p,"      bool used = false;\n      if(g==0) {","      bool used = synth_->hasModularControlSource(name);\n      if(g==0) {")
replace(p,"        used=i==0 || controls.at(name+\"_rack_present\")->value()>.5f ||","        used=used || i==0 || controls.at(name+\"_rack_present\")->value()>.5f ||")
replace(p,"  const std::string name=button->getName().toStdString(),prefix=name+\"_\";","  const std::string name=button->getName().toStdString(),prefix=name+\"_\";\n  synth_->removeModularControlSource(name);")
p="src/interface/editor_sections/macro_knob_section.cpp"
replace(p,"    if ((connections || synth_->getNumModulations(name) || synth_->getControls().at(name)->value() != 0.0f) &&",
          "    if ((connections || synth_->hasModularControlSource(name) || synth_->getNumModulations(name) || synth_->getControls().at(name)->value() != 0.0f) &&")
replace(p,'  std::string name = "macro_control_" + std::to_string(slot+1);\n  while (true) {',
          '  std::string name = "macro_control_" + std::to_string(slot+1);\n  synth_->removeModularControlSource(name);\n  while (true) {')


p="src/standalone/main.cpp"
replace(p,"        synth.loadInitPreset();","        bool cold_macro_ok=synth.getMacroRackOrder()==\"1\";\n        synth.loadInitPreset();")
replace(p,"        bool macro_ok = vita_mod::macroRackTest();","        bool macro_ok = vita_mod::macroRackTest() && cold_macro_ok;")
replace(p,"          ok=ok&&model_ok;","""          ok=ok&&model_ok;
          // Native control outputs share the same patch banks as audio sources.
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            auto prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
            controls[prefix+"_level"]->set(.7f);
          }
          PatchGraph unified;
          auto uc=unified.add(audioModule(Kind::Oscillator,0));
          auto uo=unified.add(audioModule(Kind::Master));
          auto um=unified.add(controlSourceModule(7));
          auto ul=unified.add(controlSourceModule(14));
          auto ur=unified.add(controlSourceModule(22));
          Cable macro_cable{{um,"out"},{uc,"level"},-1.f};
          Cable lfo_cable{{ul,"out"},{uc,"pitch"},0.f};
          Cable random_cable{{ur,"out"},{uc,"phase"},0.f};
          bool unified_ok=audioConnect(unified,uc,uo)&&unified.connect(macro_cable)&&unified.connect(lfo_cable)&&
              unified.connect(random_cable)&&synth.setModularAudioGraph(unified.state());
          controls["macro_control_8"]->set(0.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          float macro_open=livePeak();
          controls["macro_control_8"]->set(1.f);
          float macro_closed=livePeak();
          controls["macro_control_8"]->set(0.f);
          float macro_reopen=livePeak();
          controls["lfo_1_sync"]->set(0.f);
          controls["lfo_1_frequency"]->set(4.f);
          double lfo_zero=motion();
          unified_ok=unified_ok&&unified.setDepth(lfo_cable.from,lfo_cable.to,1.f)&&synth.setModularAudioGraph(unified.state());
          double lfo_active=motion();
          unified_ok=unified_ok&&synth.isModSourceEnabled("lfo_1")&&synth.isModSourceEnabled("random_1")&&
              macro_open>.01f&&macro_closed>=0.f&&macro_closed<.001f&&macro_reopen>.01f&&
              lfo_zero>0&&lfo_active>0&&std::abs(lfo_active-lfo_zero)>lfo_zero*.01;
          unified_ok=unified_ok&&unified.setDepth(random_cable.from,random_cable.to,.5f)&&synth.setModularAudioGraph(unified.state());
          double random_active=motion();
          auto unified_state=synth.saveToJson();
          unified_ok=unified_ok&&random_active>0&&synth.loadFromJson(unified_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==unified_state["vitamod_audio_graph"]&&
              synth.hasModularControlSource("macro_control_8")&&synth.removeModularControlSource("lfo_1")&&
              !synth.hasModularControlSource("lfo_1")&&synth.hasModularControlSource("random_1");
          std::cout<<"Unified macro open/closed/reopened: "<<macro_open<<", "<<macro_closed<<", "<<macro_reopen<<newLine;
          std::cout<<"Unified LFO pitch and random phase: "<<lfo_zero<<", "<<lfo_active<<", "<<random_active<<newLine;
          std::cout<<"Unified native control source graph: "<<(unified_ok?"passed":"failed")<<newLine;
          ok=ok&&unified_ok;""")

# Measure several settled cycles instead of a single phase-dependent block.
p="src/standalone/main.cpp"
replace(p,"if (block == 63) peak = std::max(peak, std::abs(sample));",
          "if (block >= 56) peak = std::max(peak, std::abs(sample));")
replace(p,'              synth.hasModularControlSource("macro_control_8")&&synth.removeModularControlSource("lfo_1")&&',
"""              synth.hasModularControlSource("macro_control_8")&&synth.connectModulation("lfo_1","osc_1_pan")&&
              synth.removeModularControlSource("lfo_1")&&""")
replace(p,'          std::cout<<"Unified macro open/closed/reopened: "',"""          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          unified_ok=unified_ok&&livePeak()>=0.f&&synth.isSourceConnected("lfo_1")&&synth.isModSourceEnabled("lfo_1");
          engine->allSoundsOff();
          std::cout<<"Unified macro open/closed/reopened: " """.rstrip())
# Avoid redundant enable writes and do not let the GUI preview stop a live graph source.
p="src/common/synth_base.cpp"
replace(p,'  else if (!isSourceConnected(source))','  else if (!isSourceConnected(source) && !hasModularControlSource(source))')
p="src/synthesis/modules/synth_voice_handler.cpp"
replace(p,"      if(mask&bit) source->owner->enable(true);","      if(mask&bit) { if(!source->owner->enabled()) source->owner->enable(true); }")

p="src/standalone/main.cpp"
replace(p,"          using SynthBase::loadFromJson;","          using SynthBase::loadFromJson;\n          using SynthBase::processModulationChanges;")
replace(p,"          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);\n          unified_ok=unified_ok&&livePeak()>=0.f",
          "          synth.processModulationChanges();\n          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);\n          unified_ok=unified_ok&&livePeak()>=0.f")

# Unified presentation rack: immutable host/DSP bindings, independent layout order.
for file in ["voice_rack_layout.h","voice_rack_test.h"]:
    write("src/common/"+file,(Path(__file__).parent/"modular"/file).read_text())
p="src/common/synth_base.h"
replace(p,'    void setFilterRackOrder(const String& order) { save_info_["vitamod_filter_order"]=order; }','''    void setFilterRackOrder(const String& order) { save_info_["vitamod_filter_order"]=order; }
    String getVoiceRackOrder() const {
      auto it=save_info_.find("vitamod_voice_order");
      return it==save_info_.end()?String():it->second;
    }
    void setVoiceRackOrder(const String& order) { save_info_["vitamod_voice_order"]=order; }''')
p="src/common/load_save.cpp"
replace(p,'  data["vitamod_filter_order"] = synth->getFilterRackOrder().toStdString();','''  data["vitamod_filter_order"] = synth->getFilterRackOrder().toStdString();
  data["vitamod_voice_order"] = synth->getVoiceRackOrder().toStdString();''')
replace(p,'  state["vitamod_filter_order"] = data.count','''  state["vitamod_voice_order"] = data.count("vitamod_voice_order") && data["vitamod_voice_order"].is_string()
      ? String(data["vitamod_voice_order"].get<std::string>()) : String();
  state["vitamod_filter_order"] = data.count''')
replace(p,'  save_info["vitamod_filter_order"] = "1234";','''  save_info["vitamod_filter_order"] = "1234";
  save_info["vitamod_voice_order"] = "";''')
p="src/interface/editor_sections/synthesis_interface.h"
replace(p,'#include "rack_drag_ui.h"','#include "rack_drag_ui.h"\n#include "voice_rack_layout.h"')
s=read(p); a=s.index('    std::vector<int> oscillator_order_'); b=s.index('    void refreshPatchMode();',a)
s=s[:a]+'''    enum { kGenerators=vital::kNumOscillators+1, kVoiceCards=kGenerators+vital::kNumFilters };
    std::vector<int> voice_order_,drag_order_;
    int drag_slot_=-1,heading_=16,dock_height_=1,sampler_height_=1,osc_height_=1,filter_height_=1;
    bool drag_held_=false;
    Point<int> drag_pointer_,drag_offset_;
    RackDragBackdrop voice_backing_;
    std::unique_ptr<OpenGlToggleButton> half_add_[vital::kNumFilters];
    int half_after_[vital::kNumFilters]={};
    std::unique_ptr<OpenGlToggleButton> enable_patching_;
    SynthSection* generatorAt(int index) const {
      return index==vital::kNumOscillators ? static_cast<SynthSection*>(sample_section_.get()) :
                                            static_cast<SynthSection*>(oscillators_[index].get());
    }
    SynthSection* voiceCard(int id) const;
    bool voicePresent(int id) const;
    std::vector<int> visibleVoiceOrder() const;
    std::vector<int> voiceHeights() const;
    void loadVoiceOrder();
    void saveVoiceOrder();
    int freeVoiceSlot(bool filter) const;
    void showVoiceAdd(Component* anchor,int after,bool half_only);
    Rectangle<int> terminalCard(int i);
    void layoutVoiceCards(const std::vector<int>& order,bool animated);
    void beginVoiceDrag(int id,Point<int> screen);
    void tickVoiceDrag();
    void dropVoiceDrag(Point<int> screen);
    void commitVoiceDrag();
    void cancelVoiceDrag();
'''+s[b:]
s=s.replace('    std::unique_ptr<OpenGlToggleButton> add_filter_;\n','').replace('add_oscillator_','add_module_')
s=s.replace('Rectangle<int> patch_panel_; // end-of-list terminal geometry, in filter content coordinates','Rectangle<int> patch_panel_; // pinned terminal content bounds')
for a,b in [('generator_content_','rack_content_'),('filter_content_','dock_content_'),('generator_viewport_','rack_viewport_'),('filter_viewport_','dock_viewport_'),('generator_scroll_','rack_scroll_'),('filter_scroll_','dock_scroll_')]: s=s.replace(a,b)
write(p,s)
p="src/interface/editor_sections/synthesis_interface.cpp"
s=read(p)
# Reparent all processor cards and otherwise keep the old terminal viewport.
s=s.replace('filter_content_.addAndMakeVisible(filter_section_','generator_content_.addAndMakeVisible(filter_section_').replace('filter_content_.addAndMakeVisible(editor.get());','generator_content_.addAndMakeVisible(editor.get());').replace('filter_content_.addAndMakeVisible(filter_presence_[i].get());','generator_content_.addAndMakeVisible(filter_presence_[i].get());')
a=s.index('  oscillator_order_=',s.index('SynthesisInterface::SynthesisInterface')); b=s.index('  addAndMakeVisible(generator_viewport_);',a)
s=s[:a]+'  loadVoiceOrder();\n'+s[b:]
s=s.replace('addOpenGlComponent(&oscillator_backing_);\n  oscillator_backing_.lower();','addOpenGlComponent(&voice_backing_);\n  voice_backing_.lower();').replace('  addOpenGlComponent(&filter_backing_);\n  filter_backing_.lower();\n','')
s=s.replace('beginOscillatorDrag(i,screen)','beginVoiceDrag(i,screen)').replace('beginOscillatorDrag(vital::kNumOscillators,screen)','beginVoiceDrag(vital::kNumOscillators,screen)').replace('dragOscillator(screen)','if(drag_held_) drag_pointer_=screen').replace('dropOscillator(screen)','dropVoiceDrag(screen)')
s=s.replace('beginFilterDrag(i,screen)','beginVoiceDrag(kGenerators+i,screen)').replace('dragFilter(screen)','if(drag_held_) drag_pointer_=screen').replace('dropFilter(screen)','dropVoiceDrag(screen)')
a=s.index('  add_oscillator_ ='); b=s.index('  for (int i = 0; i < vital::kNumFilters;',a)
s=s[:a]+'''  add_module_=std::make_unique<OpenGlToggleButton>("Add voice module");
  add_module_->setLookAndFeel(TextLookAndFeel::instance());
  add_module_->setText("+ ADD MODULE");
  add_module_->setClickingTogglesState(false);
  generator_content_.addAndMakeVisible(add_module_.get());
  addOpenGlComponent(add_module_->getGlComponent());
  add_module_->onClick=[this]{showVoiceAdd(add_module_.get(),-1,false);};
'''+s[b:]
a=s.index('  add_filter_='); b=s.index('  for(int i=0;i<2;++i) {\n    terminal_env_',a)
s=s[:a]+'''  for(int i=0;i<vital::kNumFilters;++i) {
    auto& button=half_add_[i];
    button=std::make_unique<OpenGlToggleButton>("Add half-width module "+String(i));
    button->setText("+"); button->setLookAndFeel(TextLookAndFeel::instance());
    button->setClickingTogglesState(false);
    button->setTooltip("Add a half-width module here");
    generator_content_.addAndMakeVisible(button.get()); addOpenGlComponent(button->getGlComponent());
    button->onClick=[this,i]{showVoiceAdd(half_add_[i].get(),half_after_[i],true);};
    button->setVisible(false); button->getGlComponent()->setVisible(false);
  }
  enable_patching_=std::make_unique<OpenGlToggleButton>("Enable patch routing");
  enable_patching_->setText("ENABLE PATCH MODE");
  enable_patching_->setLookAndFeel(TextLookAndFeel::instance());
  enable_patching_->setClickingTogglesState(false);
  filter_content_.addAndMakeVisible(enable_patching_.get()); addOpenGlComponent(enable_patching_->getGlComponent());
  enable_patching_->onClick=[this]{activatePatchMode();};
'''+s[b:]
s=s.replace('  oscillator_drag_.cancel([this](int i){return generatorAt(i);},oscillator_backing_);\n  filter_drag_.cancel([this](int i){return filterAt(i);},filter_backing_);','  if(drag_slot_>=0) voiceCard(drag_slot_)->setAlwaysOnTop(false);\n  voice_backing_.lower();')
a=s.index('  cancelOscillatorDrag();',s.index('void SynthesisInterface::setAllValues')); b=s.index('  setting_patch_values_ = true;',a)
s=s[:a]+'  cancelVoiceDrag();\n  loadVoiceOrder();\n'+s[b:]
s=s.replace('if(oscillator_drag_.active() || filter_drag_.active()) startTimerHz(60);','if(drag_slot_>=0) startTimerHz(60);')
s=s.replace('  if(!isShowing() && oscillator_drag_.active()) { commitOscillatorOrder(); cancelOscillatorDrag(); resized(); }\n  if(!isShowing() && filter_drag_.active()) { commitFilterOrder(); cancelFilterDrag(); resized(); }','  if(!isShowing() && drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); resized(); }')
s=s.replace('  if(oscillator_drag_.active()) { tickOscillatorDrag(); return; }\n  if(filter_drag_.active()) { tickFilterDrag(); return; }','  if(drag_slot_>=0) { tickVoiceDrag(); return; }')
a=s.index('void SynthesisInterface::beginOscillatorDrag('); b=s.index('void SynthesisInterface::showRemoveModule(',a)
s=s[:a]+(Path(__file__).parent/"modular"/"voice_rack_ui.inc").read_text()+'\n'+s[b:]
# Replace original layout and painting, keeping existing control and graph functions.
write(p,s)
body(p,"void SynthesisInterface::restoreModule(SynthSection* section)",'''
  generator_content_.addAndMakeVisible(section);
  section->setParent(this);
  resized();
''')
body(p,"void SynthesisInterface::paintBackground(Graphics& g)",'''
  g.fillAll(findColour(Skin::kBackground,true));
  g.saveState();
  g.reduceClipRegion(generator_viewport_.getBounds());
  for(int id:voice_order_) {
    auto* card=voiceCard(id);
    if(id!=drag_slot_ && card->isVisible() && generator_content_.isParentOf(card)) {
      paintChildShadow(g,card); paintChildBackground(g,card);
    }
  }
  if(drag_slot_>=0) {
    auto* card=voiceCard(drag_slot_);
    paintChildShadow(g,card); paintChildBackground(g,card);
  } else if(freeVoiceSlot(true)>=0) {
    auto layout=vita_mod::layoutVoiceRack(visibleVoiceOrder(),voiceHeights(),kGenerators,
        generator_viewport_.getWidth(),std::max(1,(int)getPadding()));
    g.setColour(oscillators_[0]->findColour(Skin::kBody,true).withAlpha(.36f));
    for(const auto& vacancy:layout.vacancies) {
      const auto& r=vacancy.rect;
      auto bounds=getLocalArea(&generator_content_,Rectangle<int>(r.x,r.y,r.w,r.h));
      g.fillRoundedRectangle(bounds.toFloat(),findValue(Skin::kBodyRounding));
    }
  }
  g.restoreState();
  if(patch_mode_) {
    g.saveState();
    g.reduceClipRegion(filter_viewport_.getBounds());
    for(int i=0;i<2;++i) {
      auto card=getLocalArea(&filter_content_,terminalCard(i));
      g.setColour(oscillators_[0]->findColour(Skin::kBody,true));
      g.fillRoundedRectangle(card.toFloat(),findValue(Skin::kBodyRounding));
      setLabelFont(g);
      g.setColour(findColour(Skin::kBodyText,true));
      g.drawText(i==0?"OUT":"FX 1",card.withTrimmedLeft(23).withTrimmedBottom(card.getHeight()/2),Justification::centred,false);
    }
    g.restoreState();
  }
  paintOpenGlChildrenBackgrounds(g);
''')
body(p,"void SynthesisInterface::resized()",'''
  if(getWidth()<=0 || getHeight()<=0 || !add_module_ || !enable_patching_) return;
  if(drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); }
  laying_out_=true;
  int gap=std::max(1,(int)getPadding());
  int knob=std::max(1,(int)getKnobSectionHeight());
  heading_=std::max(16,(int)findValue(Skin::kTextButtonHeight));
  int scroll=std::max(8,(int)findValue(Skin::kLargePadding));
  int width=std::max(1,getWidth()-scroll);
  sampler_height_=knob;
  osc_height_=std::max(1,2*knob-(int)oscillators_[0]->findValue(Skin::kWidgetMargin));
  // Keep the former filter rack's card height at the same window/zoom size.
  int lower=std::max(2*knob+heading_+scroll+gap,getHeight()*32/100);
  int old_filter_y=std::max(knob+gap,getHeight()-lower);
  filter_height_=std::max(1,getHeight()-old_filter_y-scroll);
  dock_height_=std::max(heading_*2+gap,knob/2+heading_);
  dock_height_=std::min(dock_height_,std::max(1,getHeight()/3));
  int dock_y=std::max(1,getHeight()-dock_height_-scroll);
  int rack_height=std::max(1,dock_y-gap);
  int old_y=generator_viewport_.getViewPositionY(),old_x=filter_viewport_.getViewPositionX();
  generator_viewport_.setBounds(0,0,width,rack_height);
  filter_viewport_.setBounds(0,dock_y,getWidth(),dock_height_);
  generator_scroll_->setBounds(width+1,0,scroll-2,rack_height);
  filter_scroll_->setBounds(0,dock_y+dock_height_+1,getWidth(),scroll-2);
  if(patch_overlay_) patch_overlay_->setBounds(getLocalBounds());
  for(int i=0;i<vital::kNumOscillators;++i) {
    oscillator_presence_[i]->setVisible(false); oscillator_presence_[i]->getGlComponent()->setVisible(false);
  }
  for(int i=0;i<vital::kNumFilters;++i) {
    filter_presence_[i]->setVisible(false); filter_presence_[i]->getGlComponent()->setVisible(false);
  }
  layoutVoiceCards(visibleVoiceOrder(),false);
  int total_dock=std::max(getWidth(),terminalCard(1).getRight());
  patch_panel_=patch_mode_?Rectangle<int>(0,0,total_dock,dock_height_):Rectangle<int>();
  enable_patching_->setVisible(!patch_mode_); enable_patching_->getGlComponent()->setVisible(!patch_mode_);
  enable_patching_->setBounds(0,0,std::min(getWidth(),heading_*9),dock_height_);
  for(int i=0;i<2;++i) {
    auto* b=terminal_env_[i].get();
    b->setVisible(patch_mode_); b->getGlComponent()->setVisible(patch_mode_);
    auto card=terminalCard(i);
    b->setBounds(card.removeFromBottom(std::max(heading_,dock_height_/2)).reduced(6,3));
  }
  updateTerminalEnvelopes();
  filter_content_.setSize(patch_mode_?total_dock:getWidth(),dock_height_);
  generator_scroll_->setColor(findColour(Skin::kLightenScreen,true));
  filter_scroll_->setColor(findColour(Skin::kLightenScreen,true));
  filter_scroll_->setRangeLimits(0,filter_content_.getWidth(),dontSendNotification);
  generator_viewport_.setViewPosition(0,old_y);
  filter_viewport_.setViewPosition(old_x,0);
  generator_scroll_->setCurrentRange(generator_viewport_.getViewPositionY(),rack_height,dontSendNotification);
  filter_scroll_->setCurrentRange(filter_viewport_.getViewPositionX(),getWidth(),dontSendNotification);
  bool dock_overflow=patch_mode_ && total_dock>getWidth();
  filter_scroll_->setVisible(dock_overflow); filter_scroll_->getGlComponent()->setVisible(dock_overflow);
  laying_out_=false;
  SynthSection::resized();
  refreshPatchOverlay();
''')
s=read(p)
a=s.index('  if(lifted) {',s.index('void SynthesisInterface::refreshPatchOverlay')); b=s.index('  auto add=',a)
s=s[:a]+'''  if(lifted) {
    lifted_bounds=getLocalArea(lifted,lifted->getLocalBounds()).getIntersection(generator_viewport_.getBounds());
    if(drag_slot_>=0) {
      auto spec=drag_slot_>=kGenerators?audioModule(Kind::Filter,drag_slot_-kGenerators):
        drag_slot_==vital::kNumOscillators?audioModule(Kind::Sampler):audioModule(Kind::Oscillator,drag_slot_);
      lifted_id=boundModule(visible_patch_,spec);
    }
  }
'''+s[b:]
a=s.index('  for(int i=0;i<vital::kNumFilters;++i) {',s.index('void SynthesisInterface::refreshPatchOverlay')); b=s.index('  auto terminals=',a)
s=s[:a]+s[a:b].replace('filter_content_','generator_content_').replace('filter_viewport_','generator_viewport_')+s[b:]
a=s.index('  auto terminals=',a); b=s.index('  patch_overlay_->update',a)
s=s[:a]+'''  auto terminals=filter_viewport_.getBounds();
  if(!patch_panel_.isEmpty()) {
    for(int i=0;i<2;++i) {
      auto card=getLocalArea(&filter_content_,terminalCard(i));
      add(boundModule(visible_patch_,audioModule(i==0?Kind::Master:Kind::FxLane)),true,
          {card.getX()+10,card.getY()+std::max(10,card.getHeight()/4)},filter_viewport_.getBounds(),
          neutral,String(),0.f,"",{},card,1);
    }
  }
'''+s[b:]
# Graph/UI mode changes rebuild the terminal dock immediately, including while reloading presets.
s=s.replace('  patch_mode_=active;','  bool mode_changed=patch_mode_!=active;\n  patch_mode_=active;')
s=s.replace('  for(int i=0;i<vital::kNumFilters;++i) if(filterAt(i)) filterAt(i)->setCableRoutingMode(active);','  for(int i=0;i<vital::kNumFilters;++i) if(filterAt(i)) filterAt(i)->setCableRoutingMode(active);\n  if(mode_changed && !setting_patch_values_) updateRackVisibility();')
# A native presence automation edit during drag cannot invalidate the active layout.
s=s.replace('  if (button->getName().endsWith("_rack_present") && !setting_patch_values_) {','  if (button->getName().endsWith("_rack_present") && !setting_patch_values_) {\n    if(drag_slot_>=0) { commitVoiceDrag(); cancelVoiceDrag(); }')
# Change old field names now that all voice modules share one viewport.
for a,b in [('generator_content_','rack_content_'),('filter_content_','dock_content_'),('generator_viewport_','rack_viewport_'),('filter_viewport_','dock_viewport_'),('generator_scroll_','rack_scroll_'),('filter_scroll_','dock_scroll_')]: s=s.replace(a,b)
write(p,s)
p="src/standalone/main.cpp"
replace(p,'#include "rack_drag_test.h"','#include "rack_drag_test.h"\n#include "voice_rack_test.h"')
replace(p,'        bool drag_ok=vita_mod::rackDragTest();','        bool drag_ok=vita_mod::rackDragTest() && vita_mod::voiceRackTest();')
replace(p,'        auto ordered_state=synth.saveToJson();','        synth.setVoiceRackOrder("A193B824C567D");\n        auto ordered_state=synth.saveToJson();')
replace(p,'synth.getFilterRackOrder()=="3142";','synth.getFilterRackOrder()=="3142" && synth.getVoiceRackOrder()=="A193B824C567D";')
replace(p,'        ordered_state.erase("vitamod_filter_order");','''        drag_ok=drag_ok && !synth.getVoiceRackOrder().isEmpty();
        synth.loadInitPreset();
        drag_ok=drag_ok && synth.getVoiceRackOrder().isEmpty();
        ordered_state.erase("vitamod_filter_order");
        ordered_state.erase("vitamod_voice_order");''')
replace(p,'synth.getFilterRackOrder()=="1234";','synth.getFilterRackOrder()=="1234" && synth.getVoiceRackOrder().isEmpty();')
replace(p,'Animated rack ordering and oscillator order state: ','Animated unified voice rack ordering and preset state: ')

# Whole-row movement and persistent inline add module picker.
p="src/interface/editor_sections/synthesis_interface.h"
replace(p,'class SynthBase;', '''class SynthBase;

// Native GL chevrons sit on the button and pass clicks through to it.
class VoicePickerChevron : public OpenGlImageComponent {
 public:
  VoicePickerChevron() : OpenGlImageComponent("Voice picker chevron") {
    setInterceptsMouseClicks(false,false);
    setUseAlpha(true); setScissor(true);
  }
  void setExpanded(bool expanded) {
    if(expanded_==expanded) return;
    expanded_=expanded; redrawImage(true);
  }
  void paint(Graphics& g) override {
    float x=getWidth()*.5f,y=getHeight()*.5f,w=std::max(2.f,getHeight()*.22f);
    float sign=expanded_?-1.f:1.f;
    Path chevron;
    chevron.startNewSubPath(x-w,y-sign*w*.5f);
    chevron.lineTo(x,y+sign*w*.5f);
    chevron.lineTo(x+w,y-sign*w*.5f);
    g.setColour(Colour(0xffc1c5ca));
    g.strokePath(chevron,PathStrokeType(std::max(1.5f,getHeight()*.08f),PathStrokeType::curved,PathStrokeType::rounded));
  }
 private:
  bool expanded_=false;
};''')
replace(p,'    void showVoiceAdd(Component* anchor,int after,bool half_only);','''    void toggleVoicePicker();
    void addVoiceModule(bool filter,int after=-1,bool from_picker=false);
    bool picker_open_=false;
    int picker_extra_=0;
    std::unique_ptr<OpenGlToggleButton> picker_types_[2];
    std::unique_ptr<VoicePickerChevron> picker_arrows_[2];''')
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,'  add_module_->onClick=[this]{showVoiceAdd(add_module_.get(),-1,false);};','''  add_module_->onClick=[this]{toggleVoicePicker();};
  for(int i=0;i<2;++i) {
    auto& arrow=picker_arrows_[i];
    arrow=std::make_unique<VoicePickerChevron>();
    addOpenGlComponent(arrow.get());
    add_module_->addAndMakeVisible(arrow.get());
    auto& type=picker_types_[i];
    type=std::make_unique<OpenGlToggleButton>(i==0?"Add oscillator from picker":"Add filter from picker");
    type->setText(i==0?"OSCILLATOR":"FILTER");
    type->setLookAndFeel(TextLookAndFeel::instance());
    type->setClickingTogglesState(false);
    rack_content_.addAndMakeVisible(type.get()); addOpenGlComponent(type->getGlComponent());
    type->onClick=[this,i]{addVoiceModule(i==1,-1,true);};
    type->setVisible(false); type->getGlComponent()->setVisible(false);
  }''')
replace(p,'    button->onClick=[this,i]{showVoiceAdd(half_add_[i].get(),half_after_[i],true);};',
          '    button->onClick=[this,i]{addVoiceModule(true,half_after_[i],false);};')
replace(p,'  for(int id:voice_order_) {\n    auto* card=voiceCard(id);','  for(int id:voice_order_) {\n    if(id==vita_mod::kVoiceRowBreak) continue;\n    auto* card=voiceCard(id);')
# Discard temporary scroll padding when a different preset is loaded; the
# open/closed picker itself remains a UI preference.
replace(p,'  cancelVoiceDrag();\n  loadVoiceOrder();','  cancelVoiceDrag();\n  picker_extra_=0;\n  loadVoiceOrder();')
# New rows may trigger an early layout while constructing the picker.
replace(p,'  if(getWidth()<=0 || getHeight()<=0 || !add_module_ || !enable_patching_) return;',
          '  if(getWidth()<=0 || getHeight()<=0 || !add_module_ || !enable_patching_ || !picker_types_[1]) return;')
# The modulation glance list should not draw a frame shadow for an empty
# viewport. Instead it is limited to actual visible source rows.
p="src/interface/editor_sections/modulation_interface.cpp"
replace(p,'  paintTabShadow(g, source_viewport_.getBounds());','''  if(!source_order_.empty()) {
    auto occupied=getLocalArea(&source_content_,Rectangle<int>(0,0,source_content_.getWidth(),
        int(source_order_.size())*source_tab_height_)).getIntersection(source_viewport_.getBounds());
    if(!occupied.isEmpty()) paintTabShadow(g,occupied);
  }''')
replace(p,'  source_scroll_->setRangeLimits(0, source_content_.getHeight(), dontSendNotification);','''  bool source_overflow=y>source_viewport_.getHeight();
  source_scroll_->setVisible(source_overflow);
  source_scroll_->getGlComponent()->setVisible(source_overflow);
  source_scroll_->setRangeLimits(0, source_content_.getHeight(), dontSendNotification);''')

# First explicit feedback edge: OSC out -> its own PHASE. Core state is local
# to each cloned oscillator and history advances once per internal sample.
p="src/synthesis/producers/synth_oscillator.h"
replace(p,'''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        patch_pitch_=pitch; patch_pitch_amount_=semitones;
        patch_phase_=phase; patch_phase_amount_=cycles;
      }''','''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles,
                              float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {
        patch_pitch_=pitch; patch_pitch_amount_=semitones;
        patch_phase_=phase; patch_phase_amount_=cycles;
        if(self_phase_cycles_==0.f || self_cycles==0.f) clearSelfFeedback();
        self_phase_cycles_=self_cycles;
        feedback_level_=feedback_level; feedback_level_depth_=feedback_level_depth;
      }
      void clearSelfFeedback() { self_phase_history_=0.f; }''')
replace(p,'        phase_inc_buffer_->ensureBufferSize(oversample * kMaxBufferSize);','        phase_inc_buffer_->ensureBufferSize(oversample * kMaxBufferSize);\n        clearSelfFeedback();')
replace(p,'      float patch_pitch_amount_=0.f, patch_phase_amount_=0.f;','''      float patch_pitch_amount_=0.f, patch_phase_amount_=0.f;
      float self_phase_cycles_=0.f,feedback_level_depth_=0.f;
      const poly_float* feedback_level_=nullptr;
      poly_float self_phase_history_=0.f; // physical stereo voice lanes, never shared scratch''')
p="src/synthesis/producers/synth_oscillator.cpp"
replace(p,'#include <climits>','#include <climits>\n#include <cmath>')
replace(p,'  void SynthOscillator::reset(poly_mask reset_mask) {','''  void SynthOscillator::reset(poly_mask reset_mask) {
    self_phase_history_=self_phase_history_ & ~reset_mask;''')
replace(p,'      if(patch_phase_ && patch_phase_amount_!=0.f) {','      if(self_phase_cycles_==0.f && patch_phase_ && patch_phase_amount_!=0.f) {')
replace(p,'''    voice_block_.current_buffer_sample &= active_voice_mask;
    while (voice_block_.start_sample < num_samples) {''','''    voice_block_.current_buffer_sample &= active_voice_mask;
    const bool feedback=self_phase_cycles_!=0.f;
    // Retain the original block-rate smoothing targets and exact post-level
    // signal, but advance their ramps in sample order for the feedback path.
    poly_float stereo_current=0.f,center_current=0.f,pan_current=0.f;
    poly_float stereo_delta=0.f,center_delta=0.f,pan_delta=0.f;
    bool blend_needed=false;
    if(feedback) {
      self_phase_history_=self_phase_history_ & active_voice_mask;
      poly_float spread=utils::clamp(input(kStereoSpread)->at(0),0.f,1.f);
      stereo_current=blend_stereo_multiply_;
      center_current=blend_center_multiply_;
      blend_stereo_multiply_=futils::equalPowerFade(spread*.5f+.5f);
      blend_center_multiply_=futils::equalPowerFadeInverse(spread*.5f+.5f);
      stereo_current=utils::maskLoad(stereo_current,blend_stereo_multiply_,reset_mask);
      center_current=utils::maskLoad(center_current,blend_center_multiply_,reset_mask);
      stereo_delta=(blend_stereo_multiply_-stereo_current)*(1.f/num_samples);
      center_delta=(blend_center_multiply_-center_current)*(1.f/num_samples);
      blend_needed=!(stereo_delta.sum()+center_delta.sum()==0.f && utils::equal(spread,1.f));
      pan_current=pan_amplitude_;
      pan_amplitude_=futils::panAmplitude(utils::clamp(input(kPan)->at(0),-1.f,1.f));
      pan_current=utils::maskLoad(pan_current,pan_amplitude_,reset_mask);
      pan_delta=(pan_amplitude_-pan_current)*(1.f/num_samples);
    }
    while (voice_block_.start_sample < num_samples) {''')
replace(p,'''      voice_block_.end_sample = voice_block_.start_sample + samples;
      processChunk<phaseDistort, window>(current_center_amplitude, current_detuned_amplitude);

      voice_block_.current_buffer_sample += samples;''','''      if(feedback) samples=1;
      voice_block_.end_sample = voice_block_.start_sample + samples;
      if(feedback) {
        int n=voice_block_.start_sample;
        // Combine delayed, bounded jack output with the normal signed phase
        // bank, then clamp the total phase deviation to half a cycle.
        poly_float external=patch_phase_?patch_phase_[n]*patch_phase_amount_:poly_float(0.f);
        poly_float deviation=utils::clamp(external+self_phase_history_*self_phase_cycles_,-.5f,.5f);
        poly_float phase_control=input(kPhase)->source->buffer[n]+deviation;
        phase_control=utils::maskLoad(phase_control,phase_control+1.f,poly_float::lessThan(phase_control,0.f));
        poly_int phase=utils::toInt((utils::mod(phase_control)-.5f)*kPhaseMult);
        phase_buffer_->buffer[n]=utils::maskLoad(utils::swapVoices(phase),phase,active_voice_mask);
        // processChunk compacts its temporary distortion and fade fields in
        // single-voice batches. Restore physical-lane values before advancing
        // the next sample, while keeping the updated per-unison phases.
        auto physical_fade=voice_block_.current_buffer_sample;
        auto physical_dist=voice_block_.distortion_phase;
        auto physical_last_dist=voice_block_.last_distortion_phase;
        output(kRaw)->buffer[n]=0.f;
        processChunk<phaseDistort,window>(current_center_amplitude,current_detuned_amplitude);
        voice_block_.current_buffer_sample=physical_fade;
        voice_block_.distortion_phase=physical_dist;
        voice_block_.last_distortion_phase=physical_last_dist;
        auto before_trigger=poly_int::lessThan(n,trigger_offset)&reset_mask;
        poly_float raw=output(kRaw)->buffer[n]&~before_trigger;
        if(blend_needed) {
          stereo_current+=stereo_delta; center_current+=center_delta;
          raw=raw*stereo_current+utils::swapStereo(raw)*center_current;
        }
        pan_current+=pan_delta;
        poly_float amp=utils::max(input(kAmplitude)->source->buffer[n],poly_float(0.f));
        poly_float levelled=pan_current*raw*amp*amp;
        output(kRaw)->buffer[n]=raw;
        output(kLevelled)->buffer[n]=levelled;
        // The router applies the same ordinary level cable after this call.
        // Include it in the jack history, not in the output twice.
        if(feedback_level_)
          levelled*=poly_float(1.f)+utils::clamp(feedback_level_[n],-1.f,1.f)*feedback_level_depth_;
        if(!utils::isFinite(levelled))
          for(int lane=0;lane<poly_float::kSize;++lane) if(!std::isfinite(levelled[lane])) levelled.set(lane,0.f);
        self_phase_history_=utils::clamp(levelled,-1.f,1.f)&active_voice_mask&~before_trigger;
      } else processChunk<phaseDistort, window>(current_center_amplitude, current_detuned_amplitude);

      voice_block_.current_buffer_sample += samples;''')
replace(p,'''    if (reset_mask.anyMask())
      clearOutputBufferForReset(reset_mask, kReset, kRaw);

    processBlend(num_samples, reset_mask);''','''    if(!feedback) {
      if (reset_mask.anyMask())
        clearOutputBufferForReset(reset_mask, kReset, kRaw);
      processBlend(num_samples, reset_mask);
    }''')
p="src/synthesis/modules/dynamic_oscillator_processor.h"
replace(p,'''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        core()->setPatchModulation(pitch,semitones,phase,cycles);
      }''','''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles,
                              float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {
        core()->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,feedback_level,feedback_level_depth);
      }
      void clearSelfFeedback() { core()->clearSelfFeedback(); }''')
p="src/synthesis/modules/oscillator_module.h"
replace(p,'''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles) {
        static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->setPatchModulation(pitch,semitones,phase,cycles);
      }''','''      void setPatchModulation(const poly_float* pitch,float semitones,const poly_float* phase,float cycles,
                             float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {
        static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->setPatchModulation(
          pitch,semitones,phase,cycles,self_cycles,feedback_level,feedback_level_depth);
      }''')
p="src/synthesis/modules/oscillator_module.cpp"
replace(p,'  void OscillatorModule::silence() {','''  void OscillatorModule::silence() {
    static_cast<DynamicOscillatorProcessor*>(getLocalProcessor(oscillator_))->clearSelfFeedback();''')
p="src/synthesis/modules/producers_module.h"
replace(p,'const poly_float* phase,float cycles,const poly_float* level,float depth);',
          'const poly_float* phase,float cycles,const poly_float* level,float depth,float self_cycles=0.f);')
p="src/synthesis/modules/producers_module.cpp"
replace(p,'const poly_float* phase,float cycles,const poly_float* level,float depth) {',
          'const poly_float* phase,float cycles,const poly_float* level,float depth,float self_cycles) {')
replace(p,'    module->setPatchModulation(pitch,semitones,phase,cycles);',
          '    module->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,level,depth);')
# Temporary picker tail shrinks with upward user scrolling; suppress absorption
# during insertion/relayout so the anchored menu remains stable.
p="src/interface/editor_sections/synthesis_interface.h"
replace(p,'    int picker_extra_=0;','''    int picker_extra_=0,picker_natural_height_=0,picker_last_scroll_=0;
    bool picker_adding_=false;''')
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,'  rack_scroll_->setCurrentRange(rack_viewport_.getViewPositionY(), rack_viewport_.getHeight(), dontSendNotification);','''  int position=rack_viewport_.getViewPositionY();
  if(picker_open_ && !picker_adding_ && picker_extra_>0 && position<picker_last_scroll_) {
    int needed=std::max(0,position+rack_viewport_.getHeight()-picker_natural_height_);
    if(needed<picker_extra_) {
      laying_out_=true;
      picker_extra_=needed;
      int height=picker_natural_height_+picker_extra_;
      rack_content_.setSize(rack_content_.getWidth(),height);
      rack_scroll_->setRangeLimits(0,height,dontSendNotification);
      rack_viewport_.setViewPosition(0,position);
      laying_out_=false;
    }
  }
  picker_last_scroll_=rack_viewport_.getViewPositionY();
  rack_scroll_->setCurrentRange(picker_last_scroll_, rack_viewport_.getHeight(), dontSendNotification);''',1)
replace(p,'  rack_viewport_.setViewPosition(0,old_y);','  rack_viewport_.setViewPosition(0,old_y);\n  picker_last_scroll_=rack_viewport_.getViewPositionY();')
replace(p,'  int old_header=add_module_->getY(),old_scroll=rack_viewport_.getViewPositionY();','  picker_adding_=from_picker && picker_open_;\n  int old_header=add_module_->getY(),old_scroll=rack_viewport_.getViewPositionY();')
replace(p,'  rackScrolled();\n}\nRectangle<int> SynthesisInterface::terminalCard','  picker_adding_=false;\n  picker_last_scroll_=rack_viewport_.getViewPositionY();\n  rackScrolled();\n}\nRectangle<int> SynthesisInterface::terminalCard')
replace(p,'  int total=std::max(rack_viewport_.getHeight(),layout.end+heading_+gap+(picker_open_?2*(heading_+gap)+picker_extra_:0));','''  picker_natural_height_=std::max(rack_viewport_.getHeight(),layout.end+heading_+gap+(picker_open_?2*(heading_+gap):0));
  int total=picker_natural_height_+(picker_open_?picker_extra_:0);''')
replace(p,'  patch_depth_dial_->setTooltip(source_name+String(target.cable.to.port)+": "+String(int(std::round(target.cable.amount*100.f)))+"%");','''  String feedback_label=target.cable.from.module==target.cable.to.module?" (1-sample feedback)":"";
  patch_depth_dial_->setTooltip(source_name+String(target.cable.to.port)+feedback_label+": "+String(int(std::round(target.cable.amount*100.f)))+"%");''')

# Native DSP regression: self phase at both signed depths, silent/zero and
# disconnected equivalence, persisted edge, mixed external source, held notes,
# stereo, unison and oversampling.
p="src/standalone/main.cpp"
replace(p,'          ok=ok&&unified_ok;','''
          ok=ok&&unified_ok;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_1_level"]->set(1.f);
          controls["osc_1_unison_voices"]->set(1.f);
          controls["oversampling"]->set(0.f);
          PatchGraph self_graph;
          auto self_osc=self_graph.add(audioModule(Kind::Oscillator,0));
          auto self_out=self_graph.add(audioModule(Kind::Master));
          Cable self_cable{{self_osc,"out"},{self_osc,"phase"},0.f};
          bool self_ok=audioConnect(self_graph,self_osc,self_out)&&synth.setModularAudioGraph(self_graph.state());
          double self_baseline=motion();
          self_ok=self_ok&&self_graph.connect(self_cable)&&synth.setModularAudioGraph(self_graph.state());
          double self_zero=motion();
          self_ok=self_ok&&self_graph.setDepth(self_cable.from,self_cable.to,.8f)&&synth.setModularAudioGraph(self_graph.state());
          double self_positive=motion();
          self_ok=self_ok&&self_graph.setDepth(self_cable.from,self_cable.to,-.8f)&&synth.setModularAudioGraph(self_graph.state());
          double self_negative=motion();
          self_ok=self_ok&&self_baseline>0&&self_zero>0&&self_positive>0&&self_negative>0&&
              std::abs(self_zero-self_baseline)<self_baseline*.05&&
              std::max(std::abs(self_positive-self_baseline),std::abs(self_negative-self_baseline))>self_baseline*.05;
          auto feedback_state=synth.saveToJson();
          self_ok=self_ok&&synth.loadFromJson(feedback_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==feedback_state["vitamod_audio_graph"];
          auto self_macro=self_graph.add(controlSourceModule(0));
          self_ok=self_ok&&self_graph.connect({{self_macro,"out"},{self_osc,"phase"},.3f})&&
              synth.setModularAudioGraph(self_graph.state());
          controls["macro_control_1"]->set(.7f);
          controls["osc_1_unison_voices"]->set(3.f);
          controls["oversampling"]->set(1.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0);
          float feedback_mono=livePeak();
          engine->noteOn(67,.6f,0,0);
          float feedback_poly=livePeak();
          // Change depth while both notes are held and test both output channels.
          self_ok=self_ok&&self_graph.setDepth(self_cable.from,self_cable.to,1.f)&&synth.setModularAudioGraph(self_graph.state());
          bool stereo_finite=true;
          for(int block=0;block<24;++block) {
            engine->process(64);
            const auto* audio=engine->output(0)->buffer;
            for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
              stereo_finite=stereo_finite&&std::isfinite(audio[n][lane]);
          }
          self_ok=self_ok&&stereo_finite&&feedback_mono>.001f&&feedback_poly>.001f&&
              self_graph.disconnect({{self_osc,"out"},{self_osc,"phase"},1.f})&&synth.setModularAudioGraph(self_graph.state())&&livePeak()>.001f;
          engine->allSoundsOff();
          std::cout<<"Self phase baseline/zero/positive/negative: "<<self_baseline<<", "<<self_zero<<", "<<self_positive<<", "<<self_negative<<newLine;
          std::cout<<"Self phase unison mono/poly: "<<feedback_mono<<", "<<feedback_poly<<newLine;
          std::cout<<"One-sample self phase feedback and state: "<<(self_ok?"passed":"failed")<<newLine;
          ok=ok&&self_ok;''')

# Full-height glance panel, no empty tab or scrollbar artifacts.
p="src/interface/editor_sections/modulation_interface.cpp"
replace(p,'''  g.saveState();
  g.reduceClipRegion(source_viewport_.getBounds());
  for (auto* button : source_order_)''','''  auto source_panel=source_viewport_.getBounds();
  g.setColour(findColour(Skin::kBody,true).darker(.35f));
  g.fillRoundedRectangle(source_panel.toFloat(),findValue(Skin::kBodyRounding));
  paintBorder(g,source_panel);
  g.saveState();
  g.reduceClipRegion(source_panel);
  for (auto* button : source_order_)''')
replace(p,'''  if(!source_order_.empty()) {
    auto occupied=getLocalArea(&source_content_,Rectangle<int>(0,0,source_content_.getWidth(),
        int(source_order_.size())*source_tab_height_)).getIntersection(source_viewport_.getBounds());
    if(!occupied.isEmpty()) paintTabShadow(g,occupied);
  }''','  // The glance panel has its own single recessed border, even with no rows.')
# Expand the existing feedback core to the other two oscillator parameters.
p="src/synthesis/producers/synth_oscillator.h"
replace(p,'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {',
          'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f,\n                              float self_pitch=0.f,float self_level=0.f) {')
replace(p,'''        if(self_phase_cycles_==0.f || self_cycles==0.f) clearSelfFeedback();
        self_phase_cycles_=self_cycles;''','''        bool was_active=selfFeedbackActive();
        self_phase_cycles_=self_cycles; self_pitch_semitones_=self_pitch; self_level_depth_=self_level;
        if(!was_active || !selfFeedbackActive()) clearSelfFeedback();''')
replace(p,'      void clearSelfFeedback() { self_phase_history_=0.f; }','''      bool selfFeedbackActive() const {
        return self_phase_cycles_!=0.f || self_pitch_semitones_!=0.f || self_level_depth_!=0.f;
      }
      void clearSelfFeedback() { self_phase_history_=0.f; }''')
replace(p,'      float self_phase_cycles_=0.f,feedback_level_depth_=0.f;',
          '      float self_phase_cycles_=0.f,self_pitch_semitones_=0.f,self_level_depth_=0.f,feedback_level_depth_=0.f;')
p="src/synthesis/producers/synth_oscillator.cpp"
replace(p,'if(self_phase_cycles_==0.f && patch_phase_ && patch_phase_amount_!=0.f)', 'if(!selfFeedbackActive() && patch_phase_ && patch_phase_amount_!=0.f)')
replace(p,'if(patch_pitch_ && patch_pitch_amount_!=0.f)\n        midi', 'if(self_pitch_semitones_==0.f && patch_pitch_ && patch_pitch_amount_!=0.f)\n        midi')
replace(p,'''    if(patch_pitch_ && patch_pitch_amount_!=0.f)
      for(int i=0;i<num_samples-1;++i) buffer_phase_inc=utils::max(buffer_phase_inc,phase_inc_buffer_->buffer[i]);
    buffer_phase_inc *= (1.0f / kPhaseMult);''','''    if((patch_pitch_ && patch_pitch_amount_!=0.f) || self_pitch_semitones_!=0.f)
      for(int i=0;i<num_samples-1;++i) buffer_phase_inc=utils::max(buffer_phase_inc,phase_inc_buffer_->buffer[i]);
    // With pitch feedback the summed modulation can reach +12 semitones.
    // Choose a conservative wavetable band for that maximum, never a stale pitch.
    if(self_pitch_semitones_!=0.f) buffer_phase_inc*=2.f;
    buffer_phase_inc *= (1.0f / kPhaseMult);''')
replace(p,'const bool feedback=self_phase_cycles_!=0.f;', 'const bool feedback=selfFeedbackActive();')
replace(p,'''        poly_float external=patch_phase_?patch_phase_[n]*patch_phase_amount_:poly_float(0.f);
        poly_float deviation=utils::clamp(external+self_phase_history_*self_phase_cycles_,-.5f,.5f);''','''        poly_float external=patch_phase_?(self_phase_cycles_!=0.f?patch_phase_[n]:
            utils::clamp(patch_phase_[n],-1.f,1.f))*patch_phase_amount_:poly_float(0.f);
        poly_float deviation=utils::clamp(external+self_phase_history_*self_phase_cycles_,-.5f,.5f);
        if(self_pitch_semitones_!=0.f) {
          poly_float pitch_external=patch_pitch_?patch_pitch_[n]*patch_pitch_amount_:poly_float(0.f);
          poly_float semitones=utils::clamp(pitch_external+self_phase_history_*self_pitch_semitones_,-12.f,12.f);
          poly_float inc=phase_inc_buffer_->buffer[n]*futils::midiOffsetToRatio(semitones);
          phase_inc_buffer_->buffer[n]=utils::maskLoad(utils::swapVoices(inc),inc,active_voice_mask);
        }''')
replace(p,'''        output(kLevelled)->buffer[n]=levelled;
        // The router applies the same ordinary level cable after this call.
        // Include it in the jack history, not in the output twice.
        if(feedback_level_)
          levelled*=poly_float(1.f)+utils::clamp(feedback_level_[n],-1.f,1.f)*feedback_level_depth_;''','''        // All level inputs are summed before the bounded 0..2 gain. If
        // self-level is active we own the final gain; otherwise the producer
        // applies ordinary level after rendering, and history mirrors it.
        if(self_level_depth_!=0.f) {
          poly_float ext=feedback_level_?feedback_level_[n]*feedback_level_depth_:poly_float(0.f);
          poly_float gain=poly_float(1.f)+utils::clamp(ext+self_phase_history_*self_level_depth_,-1.f,1.f);
          levelled*=gain;
          output(kLevelled)->buffer[n]=levelled;
        } else {
          output(kLevelled)->buffer[n]=levelled;
          if(feedback_level_)
            levelled*=poly_float(1.f)+utils::clamp(feedback_level_[n],-1.f,1.f)*feedback_level_depth_;
        }''')
p="src/synthesis/modules/dynamic_oscillator_processor.h"
replace(p,'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {',
          'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f,\n                              float self_pitch=0.f,float self_level=0.f) {')
replace(p,'self_cycles,feedback_level,feedback_level_depth);','self_cycles,feedback_level,feedback_level_depth,self_pitch,self_level);')
p="src/synthesis/modules/oscillator_module.h"
replace(p,'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f) {',
          'float self_cycles=0.f,const poly_float* feedback_level=nullptr,float feedback_level_depth=0.f,\n                             float self_pitch=0.f,float self_level=0.f) {')
replace(p,'self_cycles,feedback_level,feedback_level_depth);','self_cycles,feedback_level,feedback_level_depth,self_pitch,self_level);')
p="src/synthesis/modules/producers_module.h"
replace(p,'float depth,float self_cycles=0.f);','float depth,float self_cycles=0.f,float self_pitch=0.f,float self_level=0.f);')
p="src/synthesis/modules/producers_module.cpp"
replace(p,'float depth,float self_cycles) {','float depth,float self_cycles,float self_pitch,float self_level) {')
replace(p,'module->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,level,depth);','module->setPatchModulation(pitch,semitones,phase,cycles,self_cycles,level,depth,self_pitch,self_level);')
replace(p,'    if(level) {\n      auto* signal=oscillators_[slot]', '    if(level && self_level==0.f) {\n      auto* signal=oscillators_[slot]')
# Add new independent/combined native checks to the established feedback test.
p="src/standalone/main.cpp"
replace(p,'          ok=ok&&self_ok;','''
          ok=ok&&self_ok;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i==1?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i==1?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_1_level"]->set(1.f);
          controls["osc_1_unison_voices"]->set(1.f);
          controls["oversampling"]->set(0.f);
          PatchGraph feedback_graph;
          auto feedback_osc=feedback_graph.add(audioModule(Kind::Oscillator,0));
          auto feedback_out=feedback_graph.add(audioModule(Kind::Master));
          Cable fp{{feedback_osc,"out"},{feedback_osc,"pitch"},0.f};
          Cable fl{{feedback_osc,"out"},{feedback_osc,"level"},0.f};
          bool more_feedback=audioConnect(feedback_graph,feedback_osc,feedback_out)&&synth.setModularAudioGraph(feedback_graph.state());
          double dry_motion=motion();
          more_feedback=more_feedback&&feedback_graph.connect(fp)&&feedback_graph.connect(fl)&&synth.setModularAudioGraph(feedback_graph.state());
          double zero_motion=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double pitch_positive=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,-.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double pitch_negative=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,0.f)&&feedback_graph.setDepth(fl.from,fl.to,.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double level_positive=motion();
          more_feedback=more_feedback&&feedback_graph.setDepth(fl.from,fl.to,-.85f)&&synth.setModularAudioGraph(feedback_graph.state());
          double level_negative=motion();
          more_feedback=more_feedback&&dry_motion>0&&zero_motion>0&&pitch_positive>0&&pitch_negative>0&&level_positive>0&&level_negative>0&&
              std::abs(dry_motion-zero_motion)<dry_motion*.05&&
              std::max(std::abs(pitch_positive-dry_motion),std::abs(pitch_negative-dry_motion))>dry_motion*.03&&
              std::max(std::abs(level_positive-dry_motion),std::abs(level_negative-dry_motion))>dry_motion*.03;
          more_feedback=more_feedback&&feedback_graph.setDepth(fp.from,fp.to,.8f)&&feedback_graph.connect({{feedback_osc,"out"},{feedback_osc,"phase"},.7f})&&
              synth.setModularAudioGraph(feedback_graph.state());
          auto expanded_macro=feedback_graph.add(controlSourceModule(0));
          more_feedback=more_feedback&&feedback_graph.connect({{expanded_macro,"out"},{feedback_osc,"pitch"},.2f})&&
              feedback_graph.connect({{expanded_macro,"out"},{feedback_osc,"level"},-.2f})&&synth.setModularAudioGraph(feedback_graph.state());
          controls["macro_control_1"]->set(.4f);
          auto more_state=synth.saveToJson();
          more_feedback=more_feedback&&synth.loadFromJson(more_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==more_state["vitamod_audio_graph"];
          controls["osc_1_unison_voices"]->set(3.f);
          controls["oversampling"]->set(1.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);
          float combined_peak=livePeak();
          bool combined_finite=true;
          for(int block=0;block<24;++block) {
            engine->process(64);
            for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
              combined_finite=combined_finite&&std::isfinite(engine->output(0)->buffer[n][lane]);
          }
          more_feedback=more_feedback&&combined_peak>.001f&&combined_finite&&feedback_graph.disconnect({fp.from,fp.to,.8f})&&feedback_graph.disconnect({fl.from,fl.to,-.85f})&&
              feedback_graph.disconnect({{feedback_osc,"out"},{feedback_osc,"phase"},.7f})&&
              synth.setModularAudioGraph(feedback_graph.state());
          engine->allSoundsOff();
          std::cout<<"Expanded self feedback dry/zero/pitch +/-/level +/-: "<<dry_motion<<", "<<zero_motion<<", "<<pitch_positive<<", "<<pitch_negative<<", "<<level_positive<<", "<<level_negative<<newLine;
          std::cout<<"Combined self feedback peak: "<<combined_peak<<newLine;
          std::cout<<"Expanded one-sample oscillator feedback: "<<(more_feedback?"passed":"failed")<<newLine;
          ok=ok&&more_feedback;''')


# Outline only, no solid grey fill in the glance list.
p="src/interface/editor_sections/modulation_interface.cpp"
replace(p,'''  g.setColour(findColour(Skin::kBody,true).darker(.35f));
  g.fillRoundedRectangle(source_panel.toFloat(),findValue(Skin::kBodyRounding));
  paintBorder(g,source_panel);''','''  g.setColour(Colours::black.withAlpha(.7f));
  g.drawRoundedRectangle(source_panel.toFloat().reduced(.5f),findValue(Skin::kBodyRounding),1.f);''')
# New destinations are rotary rings, not their full labels/hit rectangles.
p="src/interface/editor_sections/oscillator_section.h"
replace(p,'    Rectangle<int> audioPhaseBounds() const;','''    Rectangle<int> audioPhaseBounds() const;
    Rectangle<int> audioWarpBounds(bool spectral) const;''')
p="src/interface/editor_sections/oscillator_section.cpp"
replace(p,'Rectangle<int> OscillatorSection::audioPhaseBounds() const { return phase_->getBounds(); }','''Rectangle<int> OscillatorSection::audioPhaseBounds() const { return phase_->getBounds(); }
Rectangle<int> OscillatorSection::audioWarpBounds(bool spectral) const {
  auto* slider=spectral?spectral_morph_amount_.get():distortion_amount_.get();
  auto ring=vita_mod::knobRing(float(slider->getX()),float(slider->getY()),float(slider->getWidth()),float(slider->getHeight()),
      slider->findValue(Skin::kKnobOffset),slider->findValue(Skin::kKnobArcSize),
      slider->getKnobSizeScale(),slider->findValue(Skin::kKnobArcThickness));
  return Rectangle<float>(ring.center.x-ring.radius,ring.center.y-ring.radius,ring.radius*2.f,ring.radius*2.f).getSmallestIntegerContainer();
}''')
p="src/interface/editor_sections/synthesis_interface.cpp"
replace(p,'for(const auto* key:{"level","pitch","phase"})','for(const auto* key:{"level","pitch","phase","wave_warp","spectral_warp"})')
replace(p,'''    if(radius>0.f) add(id,true,getLocalPoint(editor,level.getCentre()),clip,purple,String(),radius,"level");''','''    if(radius>0.f) add(id,true,getLocalPoint(editor,level.getCentre()),clip,purple,String(),radius,"level");
    for(bool spectral:{true,false}) {
      auto warp=editor->audioWarpBounds(spectral);
      float r=.5f*std::min(warp.getWidth(),warp.getHeight());
      if(r>0.f) add(id,true,getLocalPoint(editor,warp.getCentre()),clip,purple,String(),r,
                   spectral?"spectral_warp":"wave_warp");
    }''')

# Thread the two independently summed oscillator warp banks down to the core.
for p in ["src/synthesis/producers/synth_oscillator.h","src/synthesis/modules/dynamic_oscillator_processor.h","src/synthesis/modules/oscillator_module.h"]:
    replace(p,'float self_pitch=0.f,float self_level=0.f) {','''float self_pitch=0.f,float self_level=0.f,
                              const poly_float* wave=nullptr,float wave_depth=0.f,
                              const poly_float* spectral=nullptr,float spectral_depth=0.f) {''')
    if p.endswith("synth_oscillator.h"):
        replace(p,'        feedback_level_=feedback_level; feedback_level_depth_=feedback_level_depth;','''        feedback_level_=feedback_level; feedback_level_depth_=feedback_level_depth;
        patch_wave_=wave; patch_wave_depth_=wave_depth;
        patch_spectral_=spectral; patch_spectral_depth_=spectral_depth;''')
        replace(p,'      const poly_float* feedback_level_=nullptr;','''      const poly_float* feedback_level_=nullptr;
      const poly_float* patch_wave_=nullptr;
      const poly_float* patch_spectral_=nullptr;
      float patch_wave_depth_=0.f,patch_spectral_depth_=0.f;''')
        replace(p,'      void setDistortionValues(DistortionType distortion_type);','      void setDistortionValues(DistortionType distortion_type,int patch_sample=-1);')
    else:
        replace(p,'feedback_level_depth,self_pitch,self_level);','feedback_level_depth,self_pitch,self_level,wave,wave_depth,spectral,spectral_depth);')
p="src/synthesis/modules/producers_module.h"
replace(p,'float self_pitch=0.f,float self_level=0.f);','''float self_pitch=0.f,float self_level=0.f,
                                  const poly_float* wave=nullptr,float wave_depth=0.f,
                                  const poly_float* spectral=nullptr,float spectral_depth=0.f);''')
p="src/synthesis/modules/producers_module.cpp"
replace(p,'float self_pitch,float self_level) {','''float self_pitch,float self_level,
                                               const poly_float* wave,float wave_depth,
                                               const poly_float* spectral,float spectral_depth) {''')
replace(p,'self_cycles,level,depth,self_pitch,self_level);','self_cycles,level,depth,self_pitch,self_level,wave,wave_depth,spectral,spectral_depth);')
p="src/synthesis/producers/synth_oscillator.cpp"
# Spectral warp requires FFT/table updates, not per-sample FFTs. Sample the
# patch source at the same existing block-rate control update and preserve fade.
replace(p,'    poly_float spectral_morph_amount = input(kSpectralMorphAmount)->at(0);','''    poly_float spectral_morph_amount = input(kSpectralMorphAmount)->at(0);
    if(patch_spectral_ && patch_spectral_depth_!=0.f)
      spectral_morph_amount=utils::clamp(spectral_morph_amount+
        utils::clamp(patch_spectral_[0],-1.f,1.f)*patch_spectral_depth_,0.f,1.f);''')
replace(p,'void SynthOscillator::setDistortionValues(DistortionType distortion_type) {','void SynthOscillator::setDistortionValues(DistortionType distortion_type,int patch_sample) {')
replace(p,'    poly_float distortion_amount = input(kDistortionAmount)->at(0);','''    poly_float distortion_amount = input(kDistortionAmount)->at(0);
    if(patch_sample>=0 && patch_wave_ && patch_wave_depth_!=0.f)
      distortion_amount=utils::clamp(distortion_amount+
        utils::clamp(patch_wave_[patch_sample],-1.f,1.f)*patch_wave_depth_,0.f,1.f);''')
replace(p,'    setDistortionValues(distortion_type, distortion_values_, kNumPolyPhase, is_spread);','''    setDistortionValues(distortion_type, distortion_values_, kNumPolyPhase, is_spread);
    // The native chunk interpolates between block endpoints. A patched
    // per-sample value is already the target at this exact sample.
    if(patch_sample>=0)
      for(int v=0;v<kNumPolyPhase;++v) last_distortion_values_[v]=distortion_values_[v];''')
replace(p,'    const bool feedback=selfFeedbackActive();','''    const bool wave_modulated=patch_wave_ && patch_wave_depth_!=0.f && distortion_type!=kNone;
    const bool feedback=selfFeedbackActive() || wave_modulated;''')
replace(p,'        int n=voice_block_.start_sample;\n        // Combine delayed','''        int n=voice_block_.start_sample;
        if(wave_modulated) setDistortionValues(distortion_type,n);
        // Combine delayed''')
# Conservative wavetable selection in sync/formant when warp modulation is
# active; retain the original frequency compensation for other modes.
for idx in ['v','0']:
    replace(p,f'poly_float frequency_mult = distortion_values_[{idx}] * distortion_mult;',f'''poly_float frequency_mult = distortion_values_[{idx}] * distortion_mult;
      if(patch_wave_ && patch_wave_depth_!=0.f && (distortion_type==kSync || distortion_type==kFormant)) {{
        poly_float spread=input(kUnisonDistortionSpread)->at(0);
        poly_float upper=utils::clamp(input(kDistortionAmount)->at(0)+std::abs(patch_wave_depth_)+
            spread*({idx}*2.f/(utils::imax(2,num_phase_updates)-1.f)),0.f,1.f);
        setDistortionValues(distortion_type,&upper,1,true);
        frequency_mult=upper*distortion_mult;
      }}''')
# DSP regression: external audio-rate wave amount, control spectral amount,
# no-warp behaviour at zero depth, graph persistence and combined self phase.
p="src/standalone/main.cpp"
replace(p,'          ok=ok&&more_feedback;','''
          ok=ok&&more_feedback;
          synth.loadInitPreset();
          controls["sample_on"]->set(0.f);
          for(int i=1;i<=vital::kNumOscillators;++i) {
            std::string prefix="osc_"+std::to_string(i);
            controls[prefix+"_on"]->set(i<=2?1.f:0.f);
            controls[prefix+"_rack_present"]->set(i<=2?1.f:0.f);
            controls[prefix+"_random_phase"]->set(0.f);
          }
          controls["osc_1_level"]->set(1.f); controls["osc_2_level"]->set(1.f);
          controls["osc_2_transpose"]->set(24.f);
          controls["osc_1_distortion_type"]->set((float)vital::SynthOscillator::kBend);
          controls["osc_1_distortion_amount"]->set(.5f);
          controls["osc_1_spectral_morph_type"]->set((float)vital::SynthOscillator::kLowPass);
          controls["osc_1_spectral_morph_amount"]->set(.2f);
          controls["oversampling"]->set(0.f);
          PatchGraph warp_graph;
          auto warp_carrier=warp_graph.add(audioModule(Kind::Oscillator,0));
          auto warp_modulator=warp_graph.add(audioModule(Kind::Oscillator,1));
          auto warp_macro=warp_graph.add(controlSourceModule(0));
          auto warp_master=warp_graph.add(audioModule(Kind::Master));
          Cable wave_patch{{warp_modulator,"out"},{warp_carrier,"wave_warp"},0.f};
          Cable spectral_patch{{warp_macro,"out"},{warp_carrier,"spectral_warp"},0.f};
          bool warp_ok=audioConnect(warp_graph,warp_carrier,warp_master)&&synth.setModularAudioGraph(warp_graph.state());
          double warp_dry=motion();
          warp_ok=warp_ok&&warp_graph.connect(wave_patch)&&warp_graph.connect(spectral_patch)&&
              synth.setModularAudioGraph(warp_graph.state());
          double warp_zero=motion();
          warp_ok=warp_ok&&warp_graph.setDepth(wave_patch.from,wave_patch.to,.85f)&&synth.setModularAudioGraph(warp_graph.state());
          double wave_motion=motion();
          warp_ok=warp_ok&&warp_graph.setDepth(wave_patch.from,wave_patch.to,0.f)&&
              warp_graph.setDepth(spectral_patch.from,spectral_patch.to,.8f)&&synth.setModularAudioGraph(warp_graph.state());
          controls["macro_control_1"]->set(.8f);
          double spectral_motion=motion();
          warp_ok=warp_ok&&warp_dry>0&&warp_zero>0&&wave_motion>0&&spectral_motion>0&&
              std::abs(warp_zero-warp_dry)<warp_dry*.05&&std::abs(wave_motion-warp_dry)>warp_dry*.03&&
              std::abs(spectral_motion-warp_dry)>warp_dry*.03;
          warp_ok=warp_ok&&warp_graph.setDepth(wave_patch.from,wave_patch.to,-.8f)&&
              warp_graph.connect({{warp_carrier,"out"},{warp_carrier,"phase"},.4f})&&synth.setModularAudioGraph(warp_graph.state());
          auto warp_state=synth.saveToJson();
          warp_ok=warp_ok&&synth.loadFromJson(warp_state)&&synth.getModularAudioGraph(saved_graph)&&
              encodePatchGraph<json>(saved_graph)==warp_state["vitamod_audio_graph"];
          controls["osc_1_unison_voices"]->set(3.f);
          controls["oversampling"]->set(1.f);
          engine->allSoundsOff(); engine->noteOn(60,.7f,0,0); engine->noteOn(67,.6f,0,0);
          float warped_peak=livePeak();
          bool warped_finite=true;
          // Change algorithms on sustained voices without resubmitting the graph.
          // Both amounts stay normalized, even when their neutral points change.
          const float wave_base=controls["osc_1_distortion_amount"]->value();
          const float spectral_base=controls["osc_1_spectral_morph_amount"]->value();
          for(int block=0;block<24;++block) {
            if(block==6 || block==16) {
              bool alternate=block==6;
              controls["osc_1_distortion_type"]->set(float(alternate?vital::SynthOscillator::kQuantize:vital::SynthOscillator::kBend));
              controls["osc_1_spectral_morph_type"]->set(float(alternate?vital::SynthOscillator::kVocode:vital::SynthOscillator::kLowPass));
            }
            engine->process(64);
            if(block==12 || block==23)
              warp_ok=warp_ok && controls["osc_1_distortion_amount"]->value()==wave_base &&
                  controls["osc_1_spectral_morph_amount"]->value()==spectral_base &&
                  synth.getModularAudioGraph(saved_graph) &&
                  encodePatchGraph<json>(saved_graph)==warp_state["vitamod_audio_graph"];
            for(int n=0;n<64;++n) for(int lane=0;lane<2;++lane)
              warped_finite=warped_finite&&std::isfinite(engine->output(0)->buffer[n][lane]);
          }
          warp_ok=warp_ok&&warped_peak>.001f&&warped_finite;
          engine->allSoundsOff();
          std::cout<<"Warp modulation dry/zero/wave/spectral: "<<warp_dry<<", "<<warp_zero<<", "<<wave_motion<<", "<<spectral_motion<<newLine;
          std::cout<<"Modulatable oscillator warp amounts and persistence: "<<(warp_ok?"passed":"failed")<<newLine;
          ok=ok&&warp_ok;''')


# Distinct preset feature version: older three-oscillator builds must reject
# newer four-wavetable states rather than indexing beyond their old arrays.
for p in ["standalone/JuceLibraryCode/JuceHeader.h", "plugin/JuceLibraryCode/JuceHeader.h",
          "plugin/JuceLibraryCode/JucePluginDefines.h", "standalone/builds/vs19/resources.rc",
          "plugin/builds/vs17/resources.rc", "standalone/builds/vs19/Vial_App.vcxproj",
          "plugin/builds/vs17/Vial_SharedCode.vcxproj", "plugin/builds/vs17/Vial_VST3.vcxproj"]:
    s = read(p)
    assert "1.0.6" in s, p
    write(p, s.replace("1.0.6", "1.18.1").replace("0x10006", "0x11201").replace("1,0,6,0", "1,18,1,0"))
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
