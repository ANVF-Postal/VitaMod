// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "synth_slider.h"

// Reuse the native modulation-knob shader and JUCE slider drag behavior,
// without registering a fake host parameter or a legacy modulation slot.
class PatchDepthDial : public OpenGlSlider {
 public:
  std::function<void()> onContext;
  std::function<void(float)> onDepthChanged;
  PatchDepthDial() : OpenGlSlider("Audio rate modulation depth") {
    setModulationKnob();
    setSliderStyle(Slider::RotaryHorizontalVerticalDrag);
    setTextBoxStyle(Slider::NoTextBox,true,0,0);
    setRange(-1.0,1.0,0.001);
    setMouseDragSensitivity(160);
    setDoubleClickReturnValue(true,0.0);
    setScrollWheelEnabled(false);
    setWantsKeyboardFocus(false);
    setAlwaysOnTop(true);
    getQuadComponent()->setAlwaysOnTop(true);
    getQuadComponent()->setInterceptsMouseClicks(false,false);
  }
  void setSourceColor(Colour color) {
    source_color_=color; setColors(); redoImage();
  }
  Colour getUnselectedColor() const override { return Colour(0xff202528); }
  Colour getSelectedColor() const override { return source_color_.interpolatedWith(getUnselectedColor(),0.5f); }
  Colour getThumbColor() const override { return source_color_; }
  void valueChanged() override {
    OpenGlSlider::valueChanged();
    if(onDepthChanged) onDepthChanged(float(getValue()));
  }
  void mouseDown(const MouseEvent& e) override {
    if(e.mods.isPopupMenu()) { if(onContext) onContext(); return; }
    OpenGlSlider::mouseDown(e);
  }
  void mouseUp(const MouseEvent& e) override {
    if(!e.mods.isPopupMenu()) OpenGlSlider::mouseUp(e);
  }
  void mouseEnter(const MouseEvent& e) override { OpenGlSlider::mouseEnter(e); redoImage(); }
  void mouseExit(const MouseEvent& e) override { OpenGlSlider::mouseExit(e); redoImage(); }
  void showDial(bool show) {
    setVisible(show); getQuadComponent()->setVisible(show);
    if(show) { setColors(); setSliderDisplayValues(); redoImage(); }
  }
 private:
  Colour source_color_=Colour(0xffaf8af4);
};
