#ifndef TRANSMOG_EYE_HALO_POLICY_H
#define TRANSMOG_EYE_HALO_POLICY_H

#include <cstdint>

namespace TransmogEyeHalo
{
constexpr std::uint8_t ThemeCount = 5;
constexpr std::uint32_t FirstSpell = 978400;
constexpr std::uint32_t SpellCount = ThemeCount * 2;

constexpr bool Supports(std::uint32_t race, std::uint32_t gender)
{
    return (race == 10 || race == 23 || race == 25) && gender <= 1;
}

constexpr std::uint32_t ResolveSpell(
    std::uint32_t theme, std::uint32_t race, std::uint32_t gender, bool humanoid)
{
    return theme && theme <= ThemeCount && Supports(race, gender) && humanoid
        ? FirstSpell + (theme - 1) * 2 + gender : 0;
}
}

#endif
