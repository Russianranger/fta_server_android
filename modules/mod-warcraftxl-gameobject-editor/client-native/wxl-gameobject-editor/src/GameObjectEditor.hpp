// wxl-gameobject-editor: server-authorized mouse transform gizmo for existing GameObjects.
// Copyright (C) 2026 WarcraftXL
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.

#pragma once

#include "events/Event.hpp"
#include "events/EventScript.hpp"
#include "GameObjectPreview.hpp"

#include <cstdint>
#include <optional>
#include <string>

struct ImGuiContext;

namespace wxl::scripts::gameobjecteditor
{
    struct Transform
    {
        float x = 0.0f;
        float y = 0.0f;
        float z = 0.0f;
        float yaw = 0.0f;
        float pitch = 0.0f;
        float roll = 0.0f;
    };

    struct Selection
    {
        std::string identity;
        std::string nonce;
        uint64_t runtimeGuid = 0;
        Transform transform;
    };

    class GameObjectEditor final : public wxl::events::EventScript
    {
    public:
        GameObjectEditor();

        void OnInput(const wxl::events::InputArgs& args);
        void OnEndScene(const wxl::events::EndSceneArgs& args);
        void OnDeviceLost(const wxl::events::DeviceResetArgs& args);
        void OnDeviceReset(const wxl::events::DeviceResetArgs& args);
        void OnWorldLeave(const wxl::events::WorldLeaveArgs& args);

        int LuaSync(void* state);
        int LuaClear(void* state);
        int LuaSetTool(void* state);
        int LuaSetSpace(void* state);
        int LuaSetAxis(void* state);
        int LuaSetSnap(void* state);
        int LuaTransform(void* state);
        int LuaPoll(void* state);

    private:
        enum class Tool : uint8_t
        {
            Translate,
            Rotate,
        };

        enum class Space : uint8_t
        {
            World,
            Local,
        };

        enum class Axis : uint8_t
        {
            All,
            X,
            Y,
            Z,
        };

        struct PendingPoll
        {
            bool valid = false;
            std::string phase;
            uint32_t sequence = 0;
            Selection selection;
        };

        void EnsureInit(void* device);
        void DrawGizmo();
        void ApplySelection(const Selection& selection, bool preservePending);
        void ApplyDeferredSync();
        void ClearSelection();
        void ResetCapture();
        void ReleaseMouseButtons();
        void Publish(const char* phase);
        void RebuildMatrix();
        void ReadManipulatedMatrix();

        bool initialized_ = false;
        bool warnedInit_ = false;
        void* window_ = nullptr;
        ImGuiContext* context_ = nullptr;
        void* backendDevice_ = nullptr;

        bool selected_ = false;
        Selection selection_;
        GameObjectPreview preview_;
        std::optional<Selection> deferredSync_;
        PendingPoll pending_;
        uint32_t nextSequence_ = 0;

        Tool tool_ = Tool::Translate;
        Space space_ = Space::World;
        Axis axis_ = Axis::All;
        float matrix_[16] = {};
        float positionSnap_ = 0.0f;
        float rotationSnap_ = 0.0f;

        // These values bridge ImGuizmo's frame result to the core-owned OnInput hook.
        bool gizmoHovered_ = false;
        bool gizmoUsing_ = false;
        bool clickCaptured_ = false;
        bool dragging_ = false;
        bool mouseUpPending_ = false;
    };
}
