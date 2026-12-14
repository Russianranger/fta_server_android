#ifndef CUSTOMIZATION_TEXTURE_KEY_H
#define CUSTOMIZATION_TEXTURE_KEY_H

#include <charconv>
#include <cstdint>
#include <string_view>
#include <system_error>

namespace CustomizationTextureKey
{
// Private body filenames carry logical tone/eye IDs; the DBC color
// is a separate byte-sized storage slot. Never infer new appearances from a stride.
inline bool ParseSkin(std::string_view path, std::string_view family, uint32_t& tone, uint32_t& eye)
{
    auto const slash = path.find_last_of("\\/");
    auto const name = path.substr(slash == std::string_view::npos ? 0 : slash + 1);
    if (family.empty() || name.substr(0, family.size()) != family)
        return false;

    auto const suffix = name.substr(family.size());
    constexpr std::string_view male = "maleskin_t";
    constexpr std::string_view female = "femaleskin_t";
    size_t const begin = suffix.substr(0, male.size()) == male ? family.size() + male.size() :
        suffix.substr(0, female.size()) == female ? family.size() + female.size() : 0;
    if (!begin || name.size() < begin + 8 || name.substr(name.size() - 4) != ".blp")
        return false;

    auto const separator = name.find("_e", begin);
    if (separator == std::string_view::npos)
        return false;

    auto parseByte = [](std::string_view digits, uint32_t& value)
    {
        if (digits.empty() || digits.size() > 3)
            return false;
        uint32_t parsed = 0;
        auto const result = std::from_chars(digits.data(), digits.data() + digits.size(), parsed);
        if (result.ec != std::errc{} || result.ptr != digits.data() + digits.size() || parsed > 255)
            return false;
        value = parsed;
        return true;
    };
    uint32_t parsedTone = 0;
    uint32_t parsedEye = 0;
    if (!parseByte(name.substr(begin, separator - begin), parsedTone) ||
        !parseByte(name.substr(separator + 2, name.size() - separator - 6), parsedEye))
        return false;
    tone = parsedTone;
    eye = parsedEye;
    return true;
}

inline bool ParseVoidSkin(std::string_view path, uint32_t& tone, uint32_t& eye)
{
    return ParseSkin(path, "voidelf", tone, eye);
}
}

#endif
