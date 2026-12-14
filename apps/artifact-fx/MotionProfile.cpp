// Compare the original and authored axe with the production decoder and Domino solver.
#include "wxl-item-physics/shared/PhysicsData.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

namespace ip = wxl::scripts::itemphysics;
namespace dm = ip::domino;
using Matrix = std::array<double, 16>;

template<class T> T Read(std::istream& stream)
{
    T value{};
    stream.read(reinterpret_cast<char*>(&value), sizeof(value));
    if (!stream)
        throw std::runtime_error("Truncated axe rig");
    return value;
}

std::vector<uint8_t> Bytes(char const* path)
{
    std::ifstream stream(path, std::ios::binary);
    if (!stream)
        throw std::runtime_error("Cannot open PHYS input");
    return {std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>()};
}

Matrix Placement(double time, bool back)
{
    // Two seconds standing, three seconds moving, then five seconds settling.
    double const t = std::clamp(time - 2., 0., 3.);
    double const phase = t * 12.;
    double const pitch = (back ? 1.1 : 0.) + (back ? .12 : 1.0) * std::sin(phase);
    double const yaw = (back ? .14 : .7) * std::sin(phase * .7);
    double const cp = std::cos(pitch), sp = std::sin(pitch);
    double const cy = std::cos(yaw), sy = std::sin(yaw);
    return {cy * cp, -sy, cy * sp, back ? t * 4 : .6 * std::sin(phase),
            sy * cp, cy, sy * sp, 0,
            -sp, 0, cp, 2 + .12 * std::sin(phase),
            0, 0, 0, 1};
}

dm::V3 Transform(Matrix const& matrix, dm::V3 p)
{
    return {float(matrix[0] * p.x + matrix[1] * p.y + matrix[2] * p.z + matrix[3]),
            float(matrix[4] * p.x + matrix[5] * p.y + matrix[6] * p.z + matrix[7]),
            float(matrix[8] * p.x + matrix[9] * p.y + matrix[10] * p.z + matrix[11])};
}

double Distance(dm::V3 a, dm::V3 b)
{
    double const x = a.x - b.x, y = a.y - b.y, z = a.z - b.z;
    return std::sqrt(x * x + y * y + z * z);
}

struct Metrics
{
    double gap = 0;
    double bend = 0;
    double tailVelocity = 0;
    size_t tailSamples = 0;
};

Metrics Run(dm::Model const& model, std::vector<dm::V3> const& pivots, bool back)
{
    dm::Instance solver(&model);
    std::vector<Matrix> native(pivots.size());
    std::vector<dm::V3> previous(model.bodies.size());
    Metrics metrics;
    double constexpr dt = 1. / 120.;
    Matrix const identity{1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1};
    for (size_t tick = 0; tick <= 1200; ++tick)
    {
        double const time = tick * dt;
        Matrix const placement = Placement(time, back);
        std::fill(native.begin(), native.end(), placement);
        dm::Frame frame;
        frame.boneWorld = reinterpret_cast<double const (*)[16]>(native.data());
        frame.pivots = pivots.data();
        frame.boneCount = pivots.size();
        std::copy(placement.begin(), placement.end(), frame.placement);
        frame.dt = float(dt);
        solver.Step(frame);
        std::vector<Matrix> outputs(model.bodies.size(), identity);
        for (size_t body = 0; body < model.bodies.size(); ++body)
        {
            if (!solver.Output(body, outputs[body].data()))
                continue;
            for (double value : outputs[body])
                if (!std::isfinite(value))
                    throw std::runtime_error("Non-finite axe pose");
            double const cosine = std::clamp((outputs[body][0] + outputs[body][5] + outputs[body][10] - 1) / 2,
                -1., 1.);
            if (time >= 2 && time <= 5)
                metrics.bend = std::max(metrics.bend, std::acos(cosine));
            dm::V3 const position = Transform(outputs[body], model.bodies[body].pos);
            if (time >= 8)
            {
                double const velocity = Distance(position, previous[body]) / dt;
                metrics.tailVelocity += velocity * velocity;
                ++metrics.tailSamples;
            }
            previous[body] = position;
        }
        if (time < 2)
            continue;
        for (auto const& joint : model.joints)
        {
            auto const& a = model.bodies[joint.a].pos;
            auto const& b = model.bodies[joint.b].pos;
            auto const pa = Transform(outputs[joint.a], {a.x + joint.pa.x, a.y + joint.pa.y, a.z + joint.pa.z});
            auto const pb = Transform(outputs[joint.b], {b.x + joint.pb.x, b.y + joint.pb.y, b.z + joint.pb.z});
            metrics.gap = std::max(metrics.gap, Distance(pa, pb));
        }
    }
    metrics.tailVelocity = std::sqrt(metrics.tailVelocity / std::max(size_t(1), metrics.tailSamples));
    return metrics;
}

int main(int argc, char** argv)
{
    try
    {
        if (argc != 4)
            throw std::runtime_error("Expected rig, original PHYS and tuned PHYS paths");
        std::ifstream rig(argv[1], std::ios::binary);
        if (Read<uint32_t>(rig) != 0x31525841)
            throw std::runtime_error("Wrong axe rig format");
        uint32_t const count = Read<uint32_t>(rig);
        if (!count || count > 256)
            throw std::runtime_error("Wrong axe bone count");
        std::vector<int16_t> parents;
        std::vector<dm::V3> pivots;
        for (size_t i = 0; i < count; ++i)
        {
            parents.push_back(Read<int16_t>(rig));
            pivots.push_back({Read<float>(rig), Read<float>(rig), Read<float>(rig)});
        }
        std::cout << "profile,scenario,max_joint_gap_yards,max_bend_radians,late_settling_velocity_rms\n";
        for (int profile = 0; profile < 2; ++profile)
        {
            dm::Model model;
            std::string error;
            if (!ip::Decode(Bytes(argv[profile + 2]), model, error) ||
                !ip::BindSkeleton(model, pivots, parents, error))
                throw std::runtime_error(error);
            for (bool back : {true, false})
            {
                auto const metrics = Run(model, pivots, back);
                std::cout << (profile ? "tuned" : "original") << ',' << (back ? "back_jog_stop" : "swings_stop")
                    << ',' << metrics.gap << ',' << metrics.bend << ',' << metrics.tailVelocity << '\n';
                if (profile && (metrics.gap > .02 || metrics.tailVelocity > .01 || metrics.bend < .0001))
                    throw std::runtime_error("Axe attachment, settling or retained secondary motion failed");
            }
        }
        return 0;
    }
    catch (std::exception const& error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
