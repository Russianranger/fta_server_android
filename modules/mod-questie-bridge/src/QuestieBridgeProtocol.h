#ifndef QUESTIE_BRIDGE_PROTOCOL_H
#define QUESTIE_BRIDGE_PROTOCOL_H

#include <charconv>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace QuestieBridge
{
    constexpr std::size_t ChunkSize = 180;
    constexpr std::size_t MaxPayload = 180 * 1024;
    constexpr std::string_view Prefix = "FTAQuest";

    struct Request
    {
        uint32_t Nonce = 0;
        uint32_t Sequence = 0;
        char Kind = 0;
        uint32_t Id = 0;
        uint32_t Page = 0;
    };

    inline bool ReadNumber(std::string_view value, uint32_t& number)
    {
        if (value.empty() || value.size() > 10)
            return false;

        auto result = std::from_chars(value.data(), value.data() + value.size(), number);
        return result.ec == std::errc() && result.ptr == value.data() + value.size();
    }

    inline bool ParseRequest(std::string_view text, Request& request)
    {
        if (text.size() > 80)
            return false;

        std::vector<std::string_view> fields;
        while (true)
        {
            auto end = text.find(':');
            fields.push_back(text.substr(0, end));
            if (end == std::string_view::npos)
                break;
            text.remove_prefix(end + 1);
        }

        if (fields.size() != 6 || fields[0] != "1" || fields[3].size() != 1)
            return false;

        request.Kind = fields[3][0];
        return std::string_view("HQNOICM").find(request.Kind) != std::string_view::npos
            && ReadNumber(fields[1], request.Nonce) && request.Nonce > 0
            && ReadNumber(fields[2], request.Sequence) && request.Sequence > 0
            && ReadNumber(fields[4], request.Id) && request.Id < 10000000
            && ReadNumber(fields[5], request.Page) && request.Page < 10000000;
    }

    // AceSerializer-3.0 data format. Never sends executable Lua.
    class Writer
    {
    public:
        void Table() { Append("^T"); }
        void End() { Append("^t"); }
        void Number(int64_t value) { Append("^N" + std::to_string(value)); }
        void Real(double value)
        {
            if (!std::isfinite(value))
                throw std::runtime_error("non-finite coordinate");
            Append("^N" + std::to_string(value));
        }
        void Boolean(bool value) { Append(value ? "^B" : "^b"); }
        void String(std::string_view value)
        {
            Append("^S");
            for (unsigned char byte : value)
            {
                if (byte == 30)
                    Append("~z");
                else if (byte <= 32)
                {
                    Append("~");
                    Append(std::string(1, static_cast<char>(byte + 64)));
                }
                else if (byte == '^')
                    Append("~}");
                else if (byte == '~')
                    Append("~|");
                else if (byte == 127)
                    Append("~{");
                else
                    Append(std::string(1, static_cast<char>(byte)));
            }
        }
        void Field(std::string_view key, int64_t value) { String(key); Number(value); }
        void Text(std::string_view key, std::string_view value) { String(key); String(value); }
        void Pair(std::string_view key, int64_t first, int64_t second)
        {
            String(key);
            Table();
            Number(1);
            Number(first);
            Number(2);
            Number(second);
            End();
        }
        void List(std::string_view key, std::vector<uint32_t> const& values)
        {
            String(key);
            Table();
            uint32_t index = 0;
            for (uint32_t value : values)
            {
                Number(++index);
                Number(value);
            }
            End();
        }
        std::string Finish() { return "^1" + _data + "^^"; }

    private:
        void Append(std::string const& text)
        {
            if (_data.size() + text.size() > MaxPayload - 4)
                throw std::length_error("Questie bridge response too large");
            _data += text;
        }
        std::string _data;
    };

    inline std::vector<std::string> Pack(Request const& request, std::string const& data)
    {
        if (data.size() > MaxPayload)
            throw std::length_error("Questie bridge response too large");

        std::vector<std::string> chunks;
        std::size_t count = (data.size() + ChunkSize - 1) / ChunkSize;
        for (std::size_t index = 0; index < count; ++index)
            chunks.push_back("1:" + std::to_string(request.Nonce) + ":" + std::to_string(request.Sequence)
                + ":" + std::to_string(index + 1) + ":" + std::to_string(count) + ":"
                + data.substr(index * ChunkSize, ChunkSize));
        return chunks;
    }
}

#endif
