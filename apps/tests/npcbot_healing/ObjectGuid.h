#ifndef NPCBOT_TEST_OBJECT_GUID_H
#define NPCBOT_TEST_OBJECT_GUID_H
#include <cstdint>
#include <functional>
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
using int32 = std::int32_t;
using int64 = std::int64_t;
constexpr uint32 IN_MILLISECONDS = 1000;
struct ObjectGuid
{
    uint64 value = 0;
    bool operator==(ObjectGuid const&) const = default;
    bool operator<(ObjectGuid const& other) const { return value < other.value; }
};
template<> struct std::hash<ObjectGuid>
{
    std::size_t operator()(ObjectGuid guid) const { return std::hash<uint64>{}(guid.value); }
};
#endif
