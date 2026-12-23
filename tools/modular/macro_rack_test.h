// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include "macro_rack_order.h"
namespace vita_mod {
inline bool macroRackTest() {
  auto order = decodeMacroOrder("8133x09");
  return order == std::vector<int>({7,0,2}) && encodeMacroOrder(order) == "813" &&
         nextMacroSlot(order) == 1 && nextMacroSlot(decodeMacroOrder("12345678")) == -1 &&
         decodeMacroOrder("").empty() && macroRows(0)==1 && macroRows(3)==1 &&
         macroRows(4)==2 && macroRows(7)==3;
}
}
