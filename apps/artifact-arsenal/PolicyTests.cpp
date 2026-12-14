#include "ArtifactArsenal.h"
#include <iostream>
#include <stdexcept>

namespace
{
    unsigned checks = 0;

    void Check(bool condition, char const* message)
    {
        ++checks;
        if (!condition)
            throw std::runtime_error(message);
    }
}

int main()
{
    using namespace ArtifactArsenal;
    try
    {
        Check(BrandThreshold(false) == 5 && BrandThreshold(true) == 3, "execute threshold");
        std::uint64_t pressure = 0;
        Check(!AddPressure(pressure, 999, 50000, false), "partial damage activated Bastion");
        Check(!AddPressure(pressure, 9000, 50000, false), "threshold rounded early");
        Check(AddPressure(pressure, 1, 50000, false), "exact threshold failed");
        pressure = 0;
        Check(!AddPressure(pressure, 0, 50000, true), "zero damage activated low-health Bastion");
        Check(AddPressure(pressure, 1, 50000, true), "low-health rescue failed");
        pressure = 0;
        auto maximumHealth = std::numeric_limits<std::uint32_t>::max();
        Check(AddPressure(pressure, maximumHealth, maximumHealth, false), "large health arithmetic overflowed");
        Check(pressure == std::uint64_t(maximumHealth) * 20 / 100, "pressure cap overflowed");
        Check(BoundedAmount(std::numeric_limits<double>::quiet_NaN()) == 0, "NaN damage accepted");
        Check(BoundedAmount(std::numeric_limits<double>::infinity()) == 0, "infinite damage accepted");
        Check(BoundedAmount(1e30) == std::numeric_limits<std::int32_t>::max(), "damage overflowed int32");
        Check(ScaledAmount(2400., .60, -1000.) == 2400, "negative AP reduced base damage");
        Check(BastionCapacity(50000, 5000.) == 12500, "Bastion capacity fixture");
        Check(ReprisalDamage(2000, 50000, 5000.) == 4000, "partial absorption was inflated");
        Check(ReprisalDamage(12500, 50000, 5000.) == 17500, "reprisal ignored its safety cap");
        for (std::uint32_t health : { 1u, 100u, 50000u, maximumHealth })
            for (double power : { 0., 5000., 1e9 })
            {
                auto capacity = BastionCapacity(health, power);
                std::int32_t previous = 0;
                for (unsigned part = 0; part <= 100; ++part)
                {
                    auto damage = ReprisalDamage(std::uint64_t(capacity) * part / 100, health, power);
                    Check(damage >= previous, "partial absorption caused non-monotone damage");
                    Check(damage <= BoundedAmount(health * .30 + power * .50), "damage exceeded health/AP cap");
                    previous = damage;
                }
            }
        std::cout << "PASS artifact arithmetic and pressure boundaries: " << checks << " checks\n";
        return 0;
    }
    catch (std::exception const& error)
    {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
