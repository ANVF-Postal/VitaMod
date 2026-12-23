// VitaMod contributors. GPL-3.0-or-later.
#pragma once
#include <algorithm>
#include <string>
#include <vector>

namespace vita_mod {
constexpr int kMacroRackCapacity = 8;
inline std::vector<int> decodeMacroOrder(const std::string& text) {
  std::vector<int> order;
  for (char c : text) {
    int slot = c - '1';
    if (slot >= 0 && slot < kMacroRackCapacity &&
        std::find(order.begin(), order.end(), slot) == order.end()) order.push_back(slot);
  }
  return order;
}
inline std::string encodeMacroOrder(const std::vector<int>& order) {
  std::string text;
  for (int slot : order)
    if (slot >= 0 && slot < kMacroRackCapacity &&
        text.find(char('1' + slot)) == std::string::npos) text += char('1' + slot);
  return text;
}
inline int nextMacroSlot(const std::vector<int>& order) {
  for (int slot = 0; slot < kMacroRackCapacity; ++slot)
    if (std::find(order.begin(), order.end(), slot) == order.end()) return slot;
  return -1;
}
inline int macroRows(int connections) { return std::max(1, (connections + 2) / 3); }
}
