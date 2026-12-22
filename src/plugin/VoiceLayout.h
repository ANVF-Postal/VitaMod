// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>

namespace vitamod::ui {
struct Rect {
    int x=0,y=0,w=0,h=0;
    constexpr int right() const {return x+w;}
    constexpr int bottom() const {return y+h;}
};
struct VoiceLayout {
    Rect macros,generators,filters,navigator,modulators,performance,keyboard;
    Rect noteSources[8];
};
// Workspace below the header and above the status line. The keyboard and
// performance rows are outside every viewport; note tiles belong to the right
// column, not the entire instrument. These proportions follow the user's sketch.
constexpr VoiceLayout voiceLayout(Rect a) {
    VoiceLayout l{};constexpr int gap=6;
    const int macroW=std::max(88,a.w*5/100);
    const int centerW=(a.w-macroW-2*gap)*55/100;
    const int rightX=a.x+macroW+gap+centerW+gap;
    const int rightW=a.right()-rightX;
    const int keyboardH=std::clamp(a.h*6/100,40,64);
    const int deckH=a.h-keyboardH-gap;
    const int filterH=deckH*31/100;
    const int notesH=std::clamp(deckH*10/100,44,94);
    const int perfH=std::clamp(deckH*10/100,68,104);
    const int modH=deckH-notesH-perfH-2*gap;
    const int navW=std::clamp(rightW*12/100,68,112);
    const int centerX=a.x+macroW+gap;
    l.macros={a.x,a.y,macroW,a.h};
    l.generators={centerX,a.y,centerW,deckH-filterH-gap};
    l.filters={centerX,a.y+deckH-filterH,centerW,filterH};
    l.navigator={rightX,a.y,navW,modH};
    l.modulators={rightX+navW+gap,a.y,rightW-navW-gap,modH};
    const int noteY=a.y+modH+gap;
    for(int i=0;i<8;++i){const int start=rightX+rightW*i/8,end=rightX+rightW*(i+1)/8;l.noteSources[i]={start,noteY,end-start-2,notesH};}
    l.performance={rightX,noteY+notesH+gap,rightW,perfH};
    l.keyboard={centerX,a.y+deckH+gap,a.right()-centerX,keyboardH};
    return l;
}
}
