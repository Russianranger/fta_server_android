#include "common/Log.hpp"
#include "structure/m2/M2Format.hpp"
#include "wxl-modern-assets/shared/models/m2/Contract.hpp"
#include "wxl-modern-assets/shared/models/m2/Downport.hpp"
#include <fstream>
#include <iterator>
#include <vector>

namespace wxl::log
{
    bool Enabled(Level) { return false; }
    void Write(Level, const char*, ...) {}
}
namespace wxl::config
{
    bool Env(char const*, bool fallback) { return fallback; }
}

int main(int argc, char** argv)
{
    if (argc != 3) return 2;
    std::ifstream input(argv[1], std::ios::binary);
    if (!input) return 3;
    std::vector<char> bytes{std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
    namespace downport = wxl::modern::assets::m2::downport;
    uint32_t size = static_cast<uint32_t>(bytes.size());
    if (downport::IsConvertible(bytes.data(), size))
    {
        uint32_t work = downport::WorkSize(bytes.data(), size, argv[1]);
        if (!work) return 4;
        bytes.resize(work);
        if (!downport::ProcessInPlace(bytes.data(), size, work, argv[1])) return 5;
    }
    auto* header = reinterpret_cast<wxl::structure::m2::M2Header*>(bytes.data());
    if (header->version != (264u | wxl::modern::assets::m2::kStagedVersionBit) && header->version != 264u)
        return 6;
    // Keep WarcraftXL's staged marker: its live renderer must finish the modern material contract.
    std::ofstream output(argv[2], std::ios::binary | std::ios::trunc);
    output.write(bytes.data(), bytes.size());
    return output ? 0 : 7;
}
