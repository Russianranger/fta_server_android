// Local visual preview for the single server-authorized, selected GameObject.
// Copyright (C) 2026 WarcraftXL; GPL-3.0-or-later.
#include "GameObjectPreview.hpp"

#include "game/world/World.hpp"

#include <algorithm>
#include <cstring>
#include <limits>
#include <windows.h>

namespace wxl::scripts::gameobjecteditor
{
    namespace
    {
        using namespace previewdetail;

        // Verified against the supported fixed-base 3.3.5a client. CGGameObject::UpdateTransform
        // (0x70CBE0) copies +0x1A8 to its CM2 at +0xB4, marks CM2+0x10 with 0x8000 and refreshes
        // the separate spatial entity. No renderer hook or object-manager enumeration is installed.
        constexpr uintptr_t GameObjectVtable = 0x00A34640;
        constexpr size_t ObjectMatrixOffset = 0x1A8;
        constexpr size_t M2MatrixOffset = 0xB4;
        constexpr unsigned GameObjectTypeMask = 0x20;

        bool Accessible(uintptr_t address, size_t size, bool write = false)
        {
            if (address < 0x10000 || size > (std::numeric_limits<uintptr_t>::max)() - address)
                return false;

            uintptr_t const end = address + size;
            DWORD const allowed = write ? PAGE_READWRITE | PAGE_WRITECOPY |
                PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY : PAGE_READONLY | PAGE_READWRITE |
                PAGE_WRITECOPY | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;
            while (address < end)
            {
                MEMORY_BASIC_INFORMATION region{};
                if (!VirtualQuery(reinterpret_cast<void const*>(address), &region, sizeof(region)) ||
                    region.State != MEM_COMMIT || (region.Protect & (PAGE_NOACCESS | PAGE_GUARD)) ||
                    !(region.Protect & allowed))
                    return false;
                uintptr_t const next = reinterpret_cast<uintptr_t>(region.BaseAddress) + region.RegionSize;
                if (next <= address)
                    return false;
                address = next;
            }
            return true;
        }

        template<class T>
        T Read(uintptr_t address)
        {
            T result;
            std::memcpy(&result, reinterpret_cast<void const*>(address), sizeof(result));
            return result;
        }

        bool NativeLayoutSupported()
        {
            static bool const supported = []
            {
                // Refuse to call native setters if this executable does not have the verified routines.
                uint8_t const scene[] = {0x55, 0x8B, 0xEC, 0x8B, 0x4D, 0x08, 0x0F, 0xB7, 0x41, 0x08};
                uint8_t const bounds[] = {0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x64, 0x53, 0x56};
                uint8_t const dirty[] = {0x81, 0x4B, 0x10, 0x00, 0x80, 0x00, 0x00};
                uint8_t const transformBounds[] = {0x55, 0x8B, 0xEC, 0x8B, 0x55, 0x08, 0x8B, 0x42, 0x30};
                return Accessible(0x77FDD0, sizeof(scene)) && Accessible(0x780240, sizeof(bounds)) &&
                    Accessible(0x70CDA6, sizeof(dirty)) && Accessible(0x7F9430, sizeof(transformBounds)) &&
                    !std::memcmp(reinterpret_cast<void const*>(0x77FDD0), scene, sizeof(scene)) &&
                    !std::memcmp(reinterpret_cast<void const*>(0x780240), bounds, sizeof(bounds)) &&
                    !std::memcmp(reinterpret_cast<void const*>(0x70CDA6), dirty, sizeof(dirty)) &&
                    !std::memcmp(reinterpret_cast<void const*>(0x7F9430), transformBounds, sizeof(transformBounds));
            }();
            return supported;
        }

        bool HasOwnedScene(uintptr_t handler)
        {
            // These exact GO type-handler vtables share loader 0x711A10 in slot +0xB0.
            // That loader stores the scene created for its owner in handler+0x10. CGGO+0xB8
            // is a different spatial entity and must never be interpreted as a WMO instance.
            switch (Read<uintptr_t>(handler))
            {
                case 0x00A33790:
                case 0x00A33E60:
                case 0x00A34750:
                case 0x00A34808:
                case 0x00A348C0:
                    return true;
                default:
                    return false;
            }
        }

        void* ResolveNative(uint64_t guid)
        {
            // The editor runs on the client's game/render thread. The resolver is additionally
            // guarded for logout/world teardown, before any object-derived pointers are read.
            __try
            {
                return game::world::ResolveObject(guid, GameObjectTypeMask);
            }
            __except (EXCEPTION_EXECUTE_HANDLER)
            {
                return nullptr;
            }
        }

        class NativeBackend
        {
        public:
            std::optional<LiveTransform> Resolve(uint64_t guid) const
            {
                if (!guid || !NativeLayoutSupported())
                    return std::nullopt;

                uintptr_t const owner = reinterpret_cast<uintptr_t>(ResolveNative(guid));
                if (!Accessible(owner, 0x200, true) || Read<uintptr_t>(owner) != GameObjectVtable)
                    return std::nullopt;

                uintptr_t const fields = Read<uintptr_t>(owner + 8);
                if (!Accessible(fields, 16) || Read<uint64_t>(fields) != guid ||
                    !(Read<uint32_t>(fields + 8) & GameObjectTypeMask))
                    return std::nullopt;

                LiveTransform live{};
                Binding& binding = live.binding;
                binding.guid = guid;
                binding.owner = owner;
                binding.handler = Read<uintptr_t>(owner + 0x1A0);
                if (!Accessible(binding.handler, 0x14) || Read<uintptr_t>(binding.handler + 4) != owner)
                    return std::nullopt;

                binding.model = Read<uintptr_t>(owner + 0xB4);
                uintptr_t renderMatrix = 0;
                if (binding.model)
                {
                    binding.kind = ModelKind::M2;
                    if (!Accessible(binding.model, M2MatrixOffset + sizeof(Matrix), true))
                        return std::nullopt;
                    binding.resource = Read<uintptr_t>(binding.model + 0x2C);
                    if (!Accessible(binding.resource, 0x154) || !(Read<uint32_t>(binding.resource + 8) & 1))
                        return std::nullopt;
                    binding.payload = Read<uintptr_t>(binding.resource + 0x150);
                    if (!Accessible(binding.payload, 0xD4))
                        return std::nullopt;
                    binding.entity = Read<uintptr_t>(owner + 0xB8);
                    if (binding.entity && !Accessible(binding.entity, 0x80, true))
                        return std::nullopt;
                    renderMatrix = binding.model + M2MatrixOffset;
                }
                else
                {
                    if (!HasOwnedScene(binding.handler))
                        return std::nullopt;
                    binding.model = Read<uintptr_t>(binding.handler + 0x10);
                    if (!Accessible(binding.model, 0x154, true))
                        return std::nullopt;
                    uint16_t const flags = Read<uint16_t>(binding.model + 8);
                    if (flags & 0x08)
                    {
                        binding.kind = ModelKind::Wmo;
                        binding.resource = Read<uintptr_t>(binding.model + 0xF4);
                        renderMatrix = binding.model + 0x70;
                    }
                    else if (flags & 0x40)
                    {
                        binding.kind = ModelKind::SceneM2;
                        binding.resource = Read<uintptr_t>(binding.model + 0x34);
                        renderMatrix = binding.model + 0xD8;
                    }
                    else
                        return std::nullopt;

                    if (!Accessible(binding.resource, 16))
                        return std::nullopt;
                }

                live.objectMatrix = Read<Matrix>(owner + ObjectMatrixOffset);
                live.renderMatrix = Read<Matrix>(renderMatrix);
                if (!ValidMatrix(live.objectMatrix) || !ValidMatrix(live.renderMatrix))
                    return std::nullopt;
                return live;
            }

            bool Write(LiveTransform const& live, Matrix const& objectMatrix, Matrix const& renderMatrix) const
            {
                // Resolve again before the first write; saved addresses alone never authorize a mutation.
                auto current = Resolve(live.binding.guid);
                if (!current || !(current->binding == live.binding))
                    return false;

                Binding const& binding = current->binding;
                if (binding.kind == ModelKind::M2)
                {
                    auto const bounds = Read<std::array<float, 6>>(binding.payload + 0xA0);
                    auto const collision = Read<std::array<float, 6>>(binding.payload + 0xBC);
                    float const radius = Read<float>(binding.payload + 0xB8);
                    for (size_t index = 0; index < bounds.size(); ++index)
                        if (!std::isfinite(bounds[index]) || !std::isfinite(collision[index]))
                            return false;
                    if (!std::isfinite(radius) || radius < 0.0f)
                        return false;

                    std::memcpy(reinterpret_cast<void*>(binding.owner + ObjectMatrixOffset),
                        objectMatrix.data(), sizeof(Matrix));
                    std::memcpy(reinterpret_cast<void*>(binding.model + M2MatrixOffset),
                        renderMatrix.data(), sizeof(Matrix));
                    *reinterpret_cast<uint32_t*>(binding.model + 0x10) |= 0x8000;

                    // Mirror CGGameObject::UpdateTransform's bounds inputs without changing authoritative
                    // position/update fields. The bounds and radius are from the same loaded M2 header.
                    float sphere[4] = {};
                    float collisionCenter[3] = {};
                    for (size_t index = 0; index < 3; ++index)
                    {
                        sphere[index] = (bounds[index] + bounds[index + 3]) * 0.5f;
                        collisionCenter[index] = (collision[index] + collision[index + 3]) * 0.5f;
                    }
                    sphere[3] = radius;
                    using TransformBoundsFn = void(__cdecl*)(float const*, float const*, float*);
                    reinterpret_cast<TransformBoundsFn>(0x007F9430)(objectMatrix.data(), collision.data(),
                        reinterpret_cast<float*>(binding.owner + 0x1E8));
                    if (binding.entity)
                    {
                        using BoundsFn = void(__cdecl*)(void*, float const*, float const*, float const*,
                            float const*, int, int);
                        reinterpret_cast<BoundsFn>(0x00780240)(reinterpret_cast<void*>(binding.entity),
                            objectMatrix.data(), bounds.data(), sphere, collisionCenter, 1, -1);
                    }
                }
                else
                {
                    std::memcpy(reinterpret_cast<void*>(binding.owner + ObjectMatrixOffset),
                        objectMatrix.data(), sizeof(Matrix));
                    // Native dispatcher refreshes WMO render + inverse matrices, attached doodads,
                    // collision and spatial bounds. It also handles the owned scene-M2 variant.
                    using SetSceneMatrixFn = void(__cdecl*)(void*, float const*);
                    reinterpret_cast<SetSceneMatrixFn>(0x0077FDD0)(reinterpret_cast<void*>(binding.model),
                        renderMatrix.data());
                }
                return true;
            }
        };
    }

    bool GameObjectPreview::Apply(uint64_t runtimeGuid, float const matrix[16])
    {
        if (!matrix)
            return false;
        previewdetail::Matrix desired;
        std::copy_n(matrix, desired.size(), desired.begin());
        NativeBackend backend;
        return state_.Apply(runtimeGuid, desired, backend);
    }

    void GameObjectPreview::Restore()
    {
        NativeBackend backend;
        state_.Restore(backend);
    }

    void GameObjectPreview::Forget()
    {
        state_.Forget();
    }
}
