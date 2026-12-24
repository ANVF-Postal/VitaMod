// VitaMod contributors. GPL-3.0-or-later.
#pragma once
namespace vita_mod {
// Host binding pools, independent of the number and order of live modules.
// Append new slots only. Saved module IDs never depend on these offsets.
constexpr int kOscillatorCapacity=12;
constexpr int kFilterCapacity=6;
}
