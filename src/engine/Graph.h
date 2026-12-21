// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 VitaMod contributors
#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <string>
#include <string_view>

namespace vitamod {
constexpr int maxNodes = 32, maxEdges = 96, maxVoices = 16;
using Id = uint32_t;
enum class Kind : uint8_t { oscillator, envelope, lfo, random, note, velocity, macro, filter, gain, output, count };
enum class Scope : uint8_t { voice, global };
enum class Port : uint8_t { audio, phase, pitch, position, level, cutoff, rate, count };
struct Param { const char* name; float min, max, initial; };
struct Node {
    Id id = 0;
    Kind kind = Kind::oscillator;
    Scope scope = Scope::voice;
    std::array<float, 4> p{};
};
struct Edge {
    Id source = 0, dest = 0;
    Port port = Port::audio;
    float depth = 1;
    bool delayed = false;
};
struct Patch {
    int nodeCount = 0, edgeCount = 0;
    Id nextId = 1;
    std::array<Node, maxNodes> nodes{};
    std::array<Edge, maxEdges> edges{};
    int find(Id id) const noexcept;
    Id add(Kind kind, Scope scope = Scope::voice) noexcept;
    bool remove(Id id) noexcept;
    bool connect(Edge edge) noexcept;
    bool disconnect(int index) noexcept;
    static Patch initial() noexcept;
};
const char* name(Kind k) noexcept;
const char* name(Port p) noexcept;
Param parameter(Kind k, int index) noexcept;
bool accepts(Kind k, Port p) noexcept;
bool allowsGlobal(Kind k) noexcept;
struct Compiled {
    Patch patch;
    std::array<int, maxNodes> order{};
    std::array<int, maxEdges> source{}, dest{};
    std::array<int, maxNodes + 1> begin{};
    std::array<int, maxEdges> incoming{};
};
enum class Error { none, capacity, id, kind, scope, parameter, port, edge, duplicate, cycle, output };
const char* message(Error e) noexcept;
Error compile(const Patch& patch, Compiled& into) noexcept;
std::string encode(const Patch& patch);
bool decode(std::string_view text, Patch& into, std::string& error);

// Single serialized producer, single audio consumer. Slots are never mutated
// while a reader owns them. Intermediate edits may be coalesced.
class Mailbox {
public:
    bool publish(const Compiled& graph) noexcept;
    bool consume(Compiled& graph) noexcept;
private:
    std::array<Compiled, 3> slots{};
    std::array<std::atomic<bool>, 3> used{};
    std::atomic<int> pending{-1};
};
}
