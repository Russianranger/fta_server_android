#ifndef WORLD_INSPECTOR_RUNTIME_JSON_H
#define WORLD_INSPECTOR_RUNTIME_JSON_H

#include <cmath>
#include <cstdint>
#include <iomanip>
#include <map>
#include <ostream>
#include <string>
#include <type_traits>
#include <utility>
#include <variant>
#include <vector>

namespace WorldInspectorRuntime
{
    // Boost PropertyTree reads the bounded request. This small writer preserves
    // JSON numbers, booleans, null and empty arrays, unlike PropertyTree's writer.
    class Json
    {
    public:
        using Array = std::vector<Json>;
        using Object = std::map<std::string, Json>;

        Json() = default;
        Json(std::nullptr_t) { }
        Json(bool value) : _value(value) { }
        Json(int value) : _value(int64_t(value)) { }
        Json(unsigned int value) : _value(uint64_t(value)) { }
        Json(int64_t value) : _value(value) { }
        Json(uint64_t value) : _value(value) { }
        Json(double value) : _value(std::isfinite(value) ? Value(value) : Value()) { }
        Json(float value) : Json(double(value)) { }
        Json(char const* value) : _value(std::string(value)) { }
        Json(std::string value) : _value(std::move(value)) { }
        Json(Array value) : _value(std::move(value)) { }
        Json(Object value) : _value(std::move(value)) { }

        Json& operator[](std::string const& key) { return std::get<Object>(_value)[key]; }
        Array& AsArray() { return std::get<Array>(_value); }
        bool IsBool() const { return std::holds_alternative<bool>(_value); }
        bool AsBool() const { return std::get<bool>(_value); }

        void Write(std::ostream& out) const
        {
            std::visit([&out](auto const& value)
            {
                using T = std::decay_t<decltype(value)>;
                if constexpr (std::is_same_v<T, std::monostate>)
                    out << "null";
                else if constexpr (std::is_same_v<T, bool>)
                    out << (value ? "true" : "false");
                else if constexpr (std::is_same_v<T, std::string>)
                    WriteString(out, value);
                else if constexpr (std::is_same_v<T, Array>)
                {
                    out << '[';
                    bool first = true;
                    for (auto const& item : value)
                    {
                        if (!first)
                            out << ',';
                        first = false;
                        item.Write(out);
                    }
                    out << ']';
                }
                else if constexpr (std::is_same_v<T, Object>)
                {
                    out << '{';
                    bool first = true;
                    for (auto const& [key, item] : value)
                    {
                        if (!first)
                            out << ',';
                        first = false;
                        WriteString(out, key);
                        out << ':';
                        item.Write(out);
                    }
                    out << '}';
                }
                else
                    out << std::setprecision(12) << value;
            }, _value);
        }

    private:
        using Value = std::variant<std::monostate, bool, int64_t, uint64_t, double, std::string, Array, Object>;
        Value _value;

        static void WriteString(std::ostream& out, std::string const& value)
        {
            out << '"';
            char const* digits = "0123456789abcdef";
            for (unsigned char c : value)
            {
                if (c == '"' || c == '\\')
                    out << '\\' << c;
                else if (c < 0x20)
                    out << "\\u00" << digits[c >> 4] << digits[c & 15];
                else
                    out << c;
            }
            out << '"';
        }
    };
}

#endif
