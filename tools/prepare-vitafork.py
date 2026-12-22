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
# Keep eight real source selectors in a single horizontal row; the fixed-capacity
# upstream ENV/LFO/RAND tabs are retained for the baseline. Scroll conversion
# follows after real native build verification.
p = "src/interface/editor_sections/modulation_interface.cpp"
replace(p,"int active_height = getHeight() - 2 * padding;","int notes_height = std::max(32, getHeight() / 10);\n  int active_height = getHeight() - notes_height - 3 * padding;")
replace(p,"int envelope_height = (active_height * kMinEnvelopeModulationsToShow * 1.0f) / kMinTotalModulations;","int envelope_height = active_height * 34 / 100;")
replace(p,"int lfo_height = (active_height * kMinLfoModulationsToShow * 1.0f) / kMinTotalModulations;","int lfo_height = active_height * 43 / 100;")
begin="  int keyboard_width = mod_width * 4;"
end="  envelope_tab_selector_->setFontSize"
s=read(p);a=s.index(begin);b=s.index(end,a)
s=s[:a]+'''  int random_y = lfo_bounds.getBottom() + padding;
  int notes_y = getHeight() - notes_height;
  int random_height = std::max(1, notes_y - padding - random_y);
  random_tab_selector_->setBounds(0, random_y, mod_width, random_height);
  Rectangle<int> random_bounds(mod_width, random_y, active_width - mod_width, random_height);
  for (int i = 0; i < vital::kNumRandomLfos; ++i)
    random_lfos_[i]->setBounds(random_bounds);

  const int half = (active_width - padding) / 2;
  keyboard_modulations_top_->setBounds(0, notes_y, half, notes_height);
  keyboard_modulations_bottom_->setBounds(half + padding, notes_y,
      active_width - half - padding, notes_height);

''' +s[b:]
write(p,s)
replace(p,'keyboard_modulations_bottom_->getButton(0)->overrideText("PRESSURE");','keyboard_modulations_bottom_->getButton(0)->overrideText("PRESSURE");\n  keyboard_modulations_bottom_->getButton(3)->overrideText("RAND");')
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
