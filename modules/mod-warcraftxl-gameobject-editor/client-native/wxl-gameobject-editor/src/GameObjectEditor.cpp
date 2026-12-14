// wxl-gameobject-editor: server-authorized mouse transform gizmo for existing GameObjects.
// Copyright (C) 2026 WarcraftXL
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.

#include "GameObjectEditor.hpp"

#include "common/Config.hpp"
#include "core/Logger.hpp"
#include "game/camera/Camera.hpp"
#include "runtime/LuaBindings.hpp"

#include <windows.h>
#include <d3d9.h>

#include "imgui.h"
#include "imgui_impl_dx9.h"
#include "imgui_impl_win32.h"
#include "ImGuizmo.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstring>
#include <iterator>
#include <limits>

extern IMGUI_IMPL_API LRESULT ImGui_ImplWin32_WndProcHandler(HWND, UINT, WPARAM, LPARAM);

namespace wxl::scripts::gameobjecteditor
{
    namespace ev = wxl::events;
    namespace lua = wxl::runtime::lua;

    namespace
    {
        constexpr const char* kVersion = "1.4.0";
        constexpr uint32_t kMaxTokenLength = 128;
        constexpr float kGizmoReferenceHeight = 1080.0f;
        constexpr float kMaxGizmoPixelScale = 2.0f;

        GameObjectEditor* g_editor = nullptr;

        BOOL CALLBACK PickWindow(HWND window, LPARAM output)
        {
            DWORD processId = 0;
            GetWindowThreadProcessId(window, &processId);
            if (processId == GetCurrentProcessId() && GetWindow(window, GW_OWNER) == nullptr &&
                IsWindowVisible(window))
            {
                *reinterpret_cast<HWND*>(output) = window;
                return FALSE;
            }
            return TRUE;
        }

        HWND FindGameWindow()
        {
            HWND window = nullptr;
            EnumWindows(&PickWindow, reinterpret_cast<LPARAM>(&window));
            if (!window)
                window = FindWindowA("GxWindowClass", nullptr);
            return window;
        }

        bool IsFinite(float value)
        {
            return std::isfinite(value) != 0;
        }

        bool IsValidPosition(float x, float y, float z)
        {
            // Match the server's map coordinate extent before touching native spatial bounds.
            constexpr float kMapCoordinateLimit = 533.33333f * 32.0f - 0.5f;
            return IsFinite(x) && IsFinite(y) && IsFinite(z) &&
                std::abs(x) <= kMapCoordinateLimit && std::abs(y) <= kMapCoordinateLimit &&
                std::abs(z) <= kMapCoordinateLimit;
        }

        float NormalizeDegrees(float value)
        {
            if (!IsFinite(value))
                return 0.0f;
            value = std::remainder(value, 360.0f);
            return value == -0.0f ? 0.0f : value;
        }

        bool ReadString(void* state, int index, std::string& output)
        {
            if (!lua::IsString(state, index))
                return false;

            uint32_t length = 0;
            const char* value = lua::ToString(state, index, &length);
            if (!value || length == 0 || length > kMaxTokenLength ||
                std::memchr(value, '\0', length) != nullptr)
                return false;

            output.assign(value, length);
            return true;
        }

        bool ReadNumber(void* state, int index, float& output)
        {
            if (!lua::IsNumber(state, index))
                return false;
            const double value = lua::ToNumber(state, index);
            if (!std::isfinite(value) || value < -static_cast<double>((std::numeric_limits<float>::max)()) ||
                value > static_cast<double>((std::numeric_limits<float>::max)()))
                return false;
            output = static_cast<float>(value);
            return true;
        }

        bool ReadRuntimeGuid(void* state, int index, uint64_t& output)
        {
            std::string value;
            if (!ReadString(state, index, value) || value.size() != 16)
                return false;
            const auto parsed = std::from_chars(value.data(), value.data() + value.size(), output, 16);
            return parsed.ec == std::errc{} && parsed.ptr == value.data() + value.size() && output != 0;
        }

        bool IsMouseButtonMessage(uint32_t message)
        {
            switch (message)
            {
                case WM_LBUTTONDOWN:
                case WM_LBUTTONUP:
                case WM_LBUTTONDBLCLK:
                case WM_RBUTTONDOWN:
                case WM_RBUTTONUP:
                case WM_RBUTTONDBLCLK:
                case WM_MBUTTONDOWN:
                case WM_MBUTTONUP:
                case WM_MBUTTONDBLCLK:
                case WM_XBUTTONDOWN:
                case WM_XBUTTONUP:
                case WM_XBUTTONDBLCLK:
                    return true;
                default:
                    return false;
            }
        }

        int __cdecl LuaVersionCallback(void* state)
        {
            lua::PushString(state, kVersion);
            return 1;
        }

        int __cdecl LuaSyncCallback(void* state)
        {
            return g_editor ? g_editor->LuaSync(state) : 0;
        }

        int __cdecl LuaClearCallback(void* state)
        {
            return g_editor ? g_editor->LuaClear(state) : 0;
        }

        int __cdecl LuaSetToolCallback(void* state)
        {
            return g_editor ? g_editor->LuaSetTool(state) : 0;
        }

        int __cdecl LuaSetSpaceCallback(void* state)
        {
            return g_editor ? g_editor->LuaSetSpace(state) : 0;
        }

        int __cdecl LuaSetAxisCallback(void* state)
        {
            return g_editor ? g_editor->LuaSetAxis(state) : 0;
        }

        int __cdecl LuaPollCallback(void* state)
        {
            return g_editor ? g_editor->LuaPoll(state) : 0;
        }

        int __cdecl LuaSnapCallback(void* state) { return g_editor ? g_editor->LuaSetSnap(state) : 0; }
        int __cdecl LuaTransformCallback(void* state) { return g_editor ? g_editor->LuaTransform(state) : 0; }

        class ScopedImGuiContext
        {
        public:
            explicit ScopedImGuiContext(ImGuiContext* context)
                : previous_(ImGui::GetCurrentContext())
            {
                ImGui::SetCurrentContext(context);
            }

            ~ScopedImGuiContext()
            {
                ImGui::SetCurrentContext(previous_);
            }

        private:
            ImGuiContext* previous_ = nullptr;
        };
    }

    GameObjectEditor::GameObjectEditor()
    {
        if (!wxl::config::Flag("WXL_GAMEOBJECT_EDITOR", "WarcraftXL_gameobject_editor.disable"))
        {
            WLOG_INFO("gameobject-editor: disabled");
            return;
        }

        g_editor = this;

        constexpr int kGizmoPriority = 200;
        on<&GameObjectEditor::OnInput>(ev::Event::OnInput, kGizmoPriority);
        on<&GameObjectEditor::OnEndScene>(ev::Event::OnEndScene, kGizmoPriority);
        on<&GameObjectEditor::OnDeviceLost>(ev::Event::OnDeviceLost, kGizmoPriority);
        on<&GameObjectEditor::OnDeviceReset>(ev::Event::OnDeviceReset, kGizmoPriority);
        on<&GameObjectEditor::OnWorldLeave>(ev::Event::OnWorldLeave, kGizmoPriority);

        const bool registered =
            lua::RegisterFunction("WarcraftXL_GOEditorVersion", &LuaVersionCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorSync", &LuaSyncCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorClear", &LuaClearCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorSetTool", &LuaSetToolCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorSetSpace", &LuaSetSpaceCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorSetAxis", &LuaSetAxisCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorSetSnap", &LuaSnapCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorTransform", &LuaTransformCallback) &&
            lua::RegisterFunction("WarcraftXL_GOEditorPoll", &LuaPollCallback);

        WLOG_INFO("gameobject-editor: registered native mouse gizmo v%s (lua=%s, translate+rotate, no scale)",
                  kVersion, registered ? "ready" : "failed");
    }

    void GameObjectEditor::EnsureInit(void* device)
    {
        if (initialized_ && backendDevice_ == device)
            return;

        // A full D3D9 device replacement is distinct from Reset on the same interface pointer.
        // Keep the Win32 backend/context, but release the old DX9 backend reference and bind the new
        // device before issuing another frame.
        if (context_ && window_)
        {
            const void* oldDevice = backendDevice_;
            ScopedImGuiContext context(context_);
            if (backendDevice_)
                ImGui_ImplDX9_Shutdown();
            backendDevice_ = nullptr;
            initialized_ = false;

            if (device && ImGui_ImplDX9_Init(reinterpret_cast<IDirect3DDevice9*>(device)))
            {
                backendDevice_ = device;
                initialized_ = true;
                warnedInit_ = false;
                WLOG_INFO("gameobject-editor: DX9 backend rebound (old=%p new=%p)", oldDevice, device);
            }
            else if (!warnedInit_)
            {
                warnedInit_ = true;
                WLOG_WARN("gameobject-editor: DX9 backend rebind deferred (old=%p new=%p)",
                          oldDevice, device);
            }
            return;
        }

        if (!window_)
            window_ = FindGameWindow();
        if (!window_ || !device)
        {
            if (!warnedInit_)
            {
                warnedInit_ = true;
                WLOG_WARN("gameobject-editor: renderer init deferred (hwnd=%p device=%p)", window_, device);
            }
            return;
        }

        ImGuiContext* previous = ImGui::GetCurrentContext();
        context_ = ImGui::CreateContext();
        ImGui::SetCurrentContext(context_);

        ImGuiIO& io = ImGui::GetIO();
        io.IniFilename = nullptr;
        io.ConfigFlags |= ImGuiConfigFlags_NoMouseCursorChange;
        ImGui::StyleColorsDark();

        const bool win32Ready = ImGui_ImplWin32_Init(reinterpret_cast<HWND>(window_));
        const bool dx9Ready = win32Ready &&
            ImGui_ImplDX9_Init(reinterpret_cast<IDirect3DDevice9*>(device));
        if (!dx9Ready)
        {
            if (win32Ready)
                ImGui_ImplWin32_Shutdown();
            ImGui::DestroyContext(context_);
            context_ = nullptr;
            ImGui::SetCurrentContext(previous);
            WLOG_ERROR("gameobject-editor: ImGui backend initialization failed");
            return;
        }

        ImGuizmo::SetImGuiContext(context_);
        backendDevice_ = device;
        initialized_ = true;
        warnedInit_ = false;
        ImGui::SetCurrentContext(previous);
        WLOG_INFO("gameobject-editor: mouse gizmo renderer ready (hwnd=%p)", window_);
    }

    void GameObjectEditor::OnInput(const ev::InputArgs& args)
    {
        // Do not feed the private ImGui context while the editor is inactive. Apart from avoiding
        // unnecessary message processing, this prevents an idle editor from ever claiming WoW's
        // mouse state.
        if (!selected_ || !initialized_ || !context_ || !window_)
            return;

        ScopedImGuiContext context(context_);
        ImGui_ImplWin32_WndProcHandler(reinterpret_cast<HWND>(window_), args.message,
                                       static_cast<WPARAM>(args.wparam), static_cast<LPARAM>(args.lparam));

        // A mouse move is deliberately never consumed. WoW remains responsible for its native cursor,
        // while ImGui still received the message above and can drag the 3D handle.
        if (args.message == WM_MOUSEMOVE)
            return;

        const bool captureActive = clickCaptured_ || dragging_ || gizmoUsing_;
        if (args.message == WM_LBUTTONDOWN && gizmoHovered_)
        {
            clickCaptured_ = true;
            mouseUpPending_ = false;
            if (args.handled)
                *args.handled = true;
            return;
        }

        if (args.message == WM_LBUTTONUP && captureActive)
        {
            clickCaptured_ = false;
            mouseUpPending_ = true;
            if (args.handled)
                *args.handled = true;
            return;
        }

        if ((captureActive || gizmoHovered_) && IsMouseButtonMessage(args.message) && args.handled)
            *args.handled = true;

        if (args.message == WM_CANCELMODE || args.message == WM_CAPTURECHANGED || args.message == WM_KILLFOCUS)
        {
            // The Win32 backend queues input events for the next ImGui frame. Queue matching releases
            // now as well as clearing the local capture flags, otherwise a lost mouse-up can leave the
            // gizmo's button held indefinitely.
            ReleaseMouseButtons();
            clickCaptured_ = false;
            mouseUpPending_ = true;
        }
    }

    void GameObjectEditor::OnEndScene(const ev::EndSceneArgs& args)
    {
        // ImGui's DX9 backend captures a full D3D state block and submits dynamic vertex/index
        // buffers for every frame it renders. An editor with no selected object has nothing to
        // draw, so return before even creating the private context/backend.
        if (!selected_)
            return;

        EnsureInit(args.device);
        if (!initialized_ || !context_)
            return;

        ScopedImGuiContext context(context_);
        ImGui::GetIO().MouseDrawCursor = false;
        ImGui_ImplDX9_NewFrame();
        ImGui_ImplWin32_NewFrame();
        ImGui::NewFrame();
        ImGuizmo::BeginFrame();

        DrawGizmo();

        ImGui::Render();
        ImDrawData* drawData = ImGui::GetDrawData();
        if (drawData && drawData->CmdListsCount > 0 && drawData->TotalVtxCount > 0)
            ImGui_ImplDX9_RenderDrawData(drawData);
    }

    void GameObjectEditor::OnDeviceLost(const ev::DeviceResetArgs& args)
    {
        if (!initialized_ || !context_ || backendDevice_ != args.device)
            return;
        ScopedImGuiContext context(context_);
        ImGui_ImplDX9_InvalidateDeviceObjects();
    }

    void GameObjectEditor::OnDeviceReset(const ev::DeviceResetArgs& args)
    {
        if (backendDevice_ != args.device)
        {
            EnsureInit(args.device);
            return;
        }
        if (!initialized_ || !context_)
            return;
        ScopedImGuiContext context(context_);
        ImGui_ImplDX9_CreateDeviceObjects();
    }

    void GameObjectEditor::OnWorldLeave(const ev::WorldLeaveArgs&)
    {
        ClearSelection();
    }

    void GameObjectEditor::DrawGizmo()
    {
        gizmoHovered_ = false;
        gizmoUsing_ = false;
        if (!selected_)
            return;

        // Only the selected editor object is resolved. The helper skips unchanged transforms;
        // an asynchronously loading or removed model is never replaced with a nearby object.
        if (!preview_.Apply(selection_.runtimeGuid, matrix_))
        {
            if (dragging_)
                Publish("end");
            ResetCapture();
            return;
        }

        const ImGuiIO& io = ImGui::GetIO();
        if (io.DisplaySize.x <= 0.0f || io.DisplaySize.y <= 0.0f)
            return;

        const float* view = wxl::game::camera::View();
        const float* projection = wxl::game::camera::Projection();
        if (!view || !projection)
            return;

        ImGuizmo::SetOrthographic(false);
        ImGuizmo::SetDrawlist(ImGui::GetBackgroundDrawList());
        ImGuizmo::SetRect(0.0f, 0.0f, io.DisplaySize.x, io.DisplaySize.y);
        ImGuizmo::SetID(0x57474F45); // "WGOE"

        // The stock eight-pixel half-rings are hard to acquire in WoW's moving camera view.
        // Keep the visible stroke modest, but make the mouse target generous. A selected axis
        // gets its entire ring so it can be grabbed without hunting for a particular segment.
        ImGuizmo::Style& style = ImGuizmo::GetStyle();
        const ImGuizmo::Style savedStyle = style;
        const float pixelScale = std::clamp(io.DisplaySize.y / kGizmoReferenceHeight,
                                            1.0f, kMaxGizmoPixelScale);
        const bool isolatedRotation = tool_ == Tool::Rotate && axis_ != Axis::All;
        style.RotationLineThickness = 3.0f * pixelScale;
        style.RotationOuterLineThickness = 3.0f * pixelScale;
        style.RotationLineHitRadius = (isolatedRotation ? 18.0f : 12.0f) * pixelScale;
        style.RotationOuterLineHitRadius = 8.0f * pixelScale;
        style.RotationFullAxisRings = isolatedRotation;
        ImGuizmo::SetGizmoSizeClipSpace(0.13f);
        ImGuizmo::SetAxisMask(isolatedRotation && axis_ == Axis::X,
                             isolatedRotation && axis_ == Axis::Y,
                             isolatedRotation && axis_ == Axis::Z);

        const ImGuizmo::OPERATION operation = tool_ == Tool::Translate
            ? ImGuizmo::TRANSLATE
            : ImGuizmo::ROTATE;
        const ImGuizmo::MODE mode = space_ == Space::World ? ImGuizmo::WORLD : ImGuizmo::LOCAL;
        const float step = tool_ == Tool::Translate ? positionSnap_ : rotationSnap_;
        const float snap[3] = {step, step, step};
        const bool modified = ImGuizmo::Manipulate(view, projection, operation, mode, matrix_, nullptr,
                                                  step > 0.0f ? snap : nullptr);

        gizmoHovered_ = ImGuizmo::IsOver();
        gizmoUsing_ = ImGuizmo::IsUsing();
        style = savedStyle;

        if (gizmoUsing_)
        {
            if (modified)
            {
                ReadManipulatedMatrix();
                preview_.Apply(selection_.runtimeGuid, matrix_);
            }

            if (!dragging_)
            {
                deferredSync_.reset(); // A new gesture supersedes any older server echo.
                dragging_ = true;
                Publish("begin");
            }
            else if (modified)
            {
                Publish("update");
            }
            return;
        }

        if (dragging_)
        {
            // ImGuizmo observes the button-up in this frame. Capture the final matrix before applying
            // any server echo that Sync queued while the drag was in progress.
            ReadManipulatedMatrix();
            preview_.Apply(selection_.runtimeGuid, matrix_);
            Publish("end");
            dragging_ = false;
            clickCaptured_ = false;
            mouseUpPending_ = false;
            ApplyDeferredSync();
        }
        else if (mouseUpPending_)
        {
            // A down/up entirely between rendered frames did not manipulate anything.
            clickCaptured_ = false;
            mouseUpPending_ = false;
            ApplyDeferredSync();
        }
    }

    void GameObjectEditor::RebuildMatrix()
    {
        const float translation[3] = {
            selection_.transform.x,
            selection_.transform.y,
            selection_.transform.z,
        };
        // ImGuizmo's native Euler component order is X/Y/Z: roll, pitch, yaw.
        const float rotation[3] = {
            selection_.transform.roll,
            selection_.transform.pitch,
            selection_.transform.yaw,
        };
        const float scale[3] = { 1.0f, 1.0f, 1.0f };
        ImGuizmo::RecomposeMatrixFromComponents(translation, rotation, scale, matrix_);
    }

    void GameObjectEditor::ReadManipulatedMatrix()
    {
        float translation[3] = {};
        float rotation[3] = {};
        float scale[3] = {};
        ImGuizmo::DecomposeMatrixToComponents(matrix_, translation, rotation, scale);

        if (IsValidPosition(translation[0], translation[1], translation[2]))
        {
            selection_.transform.x = translation[0];
            selection_.transform.y = translation[1];
            selection_.transform.z = translation[2];
        }

        if (tool_ == Tool::Rotate && IsFinite(rotation[0]) && IsFinite(rotation[1]) && IsFinite(rotation[2]))
        {
            selection_.transform.roll = NormalizeDegrees(rotation[0]);
            selection_.transform.pitch = NormalizeDegrees(rotation[1]);
            selection_.transform.yaw = NormalizeDegrees(rotation[2]);
        }

        // Recompose with a unit scale. Scaling is intentionally not part of this editor contract.
        RebuildMatrix();
    }

    void GameObjectEditor::ApplySelection(const Selection& selection, bool preservePending)
    {
        const bool identityChanged = !selected_ || selection_.identity != selection.identity ||
            selection_.nonce != selection.nonce || selection_.runtimeGuid != selection.runtimeGuid;
        if (identityChanged)
            preview_.Restore();
        if (identityChanged && !preservePending)
            pending_.valid = false;

        selection_ = selection;
        selection_.transform.yaw = NormalizeDegrees(selection_.transform.yaw);
        selection_.transform.pitch = NormalizeDegrees(selection_.transform.pitch);
        selection_.transform.roll = NormalizeDegrees(selection_.transform.roll);
        selected_ = true;
        RebuildMatrix();
        preview_.Apply(selection_.runtimeGuid, matrix_);
    }

    void GameObjectEditor::ApplyDeferredSync()
    {
        if (!deferredSync_)
            return;
        Selection selection = std::move(*deferredSync_);
        deferredSync_.reset();
        ApplySelection(selection, true);
    }

    void GameObjectEditor::ResetCapture()
    {
        // Cancel ImGuizmo's internal gesture too. Clearing only MouseDown allows its next
        // Manipulate call to write one final stale matrix after Cancel or reselection.
        ImGuizmo::Enable(false);
        ImGuizmo::Enable(true);
        gizmoHovered_ = false;
        gizmoUsing_ = false;
        clickCaptured_ = false;
        dragging_ = false;
        mouseUpPending_ = false;

        ReleaseMouseButtons();
    }

    void GameObjectEditor::ReleaseMouseButtons()
    {
        if (!context_)
            return;

        ScopedImGuiContext context(context_);
        ImGuiIO& io = ImGui::GetIO();
        for (int button = 0; button < IM_ARRAYSIZE(io.MouseDown); ++button)
        {
            io.AddMouseButtonEvent(button, false);
            io.MouseDown[button] = false;
        }
    }

    void GameObjectEditor::ClearSelection()
    {
        preview_.Restore();
        ResetCapture();
        selected_ = false;
        selection_ = {};
        deferredSync_.reset();
        pending_ = {};
        std::fill(std::begin(matrix_), std::end(matrix_), 0.0f);
    }

    void GameObjectEditor::Publish(const char* phase)
    {
        if (!selected_ || !phase)
            return;

        ++nextSequence_;
        if (nextSequence_ == 0)
            ++nextSequence_;

        pending_.valid = true;
        pending_.phase = phase;
        pending_.sequence = nextSequence_;
        pending_.selection = selection_;
    }

    int GameObjectEditor::LuaSync(void* state)
    {
        Selection sync;
        const bool valid = state && lua::GetTop(state) >= 9 &&
            ReadString(state, 1, sync.identity) && ReadString(state, 2, sync.nonce) &&
            ReadNumber(state, 3, sync.transform.x) && ReadNumber(state, 4, sync.transform.y) &&
            ReadNumber(state, 5, sync.transform.z) && ReadNumber(state, 6, sync.transform.yaw) &&
            ReadNumber(state, 7, sync.transform.pitch) && ReadNumber(state, 8, sync.transform.roll) &&
            ReadRuntimeGuid(state, 9, sync.runtimeGuid) &&
            IsValidPosition(sync.transform.x, sync.transform.y, sync.transform.z);

        if (valid)
        {
            if (dragging_ || clickCaptured_ || gizmoUsing_)
            {
                // An acknowledgement can arrive between native input and Lua's next poll. Do not
                // let the preceding gesture's echo snap this live gesture back when it finishes.
                if (sync.identity != selection_.identity || sync.nonce != selection_.nonce)
                    deferredSync_ = std::move(sync);
                else if (sync.runtimeGuid != selection_.runtimeGuid)
                {
                    // Apply can finish as a new gesture begins. Rebind its replacement without
                    // replacing the newer local gesture with the preceding server coordinates.
                    sync.transform = selection_.transform;
                    ApplySelection(sync, true);
                }
            }
            else
                ApplySelection(sync, false);
        }

        lua::PushBoolean(state, valid ? 1 : 0);
        return 1;
    }

    int GameObjectEditor::LuaClear(void* state)
    {
        ClearSelection();
        lua::PushBoolean(state, 1);
        return 1;
    }

    int GameObjectEditor::LuaSetTool(void* state)
    {
        std::string value;
        bool valid = ReadString(state, 1, value) && !dragging_ && !clickCaptured_ && !gizmoUsing_;
        if (valid)
        {
            if (_stricmp(value.c_str(), "translate") == 0 || _stricmp(value.c_str(), "move") == 0 ||
                _stricmp(value.c_str(), "position") == 0)
                tool_ = Tool::Translate;
            else if (_stricmp(value.c_str(), "rotate") == 0 || _stricmp(value.c_str(), "rotation") == 0 ||
                     _stricmp(value.c_str(), "orientation") == 0)
                tool_ = Tool::Rotate;
            else
                valid = false;
        }
        lua::PushBoolean(state, valid ? 1 : 0);
        return 1;
    }

    int GameObjectEditor::LuaSetSpace(void* state)
    {
        std::string value;
        bool valid = ReadString(state, 1, value) && !dragging_ && !clickCaptured_ && !gizmoUsing_;
        if (valid)
        {
            if (_stricmp(value.c_str(), "world") == 0)
                space_ = Space::World;
            else if (_stricmp(value.c_str(), "local") == 0)
                space_ = Space::Local;
            else
                valid = false;
        }
        lua::PushBoolean(state, valid ? 1 : 0);
        return 1;
    }

    int GameObjectEditor::LuaSetSnap(void* state)
    {
        float position = 0, rotation = 0;
        const bool valid = !dragging_ && !clickCaptured_ && ReadNumber(state, 1, position) &&
            ReadNumber(state, 2, rotation) && position >= 0 && position <= 100 && rotation >= 0 && rotation <= 180;
        if (valid) { positionSnap_ = position; rotationSnap_ = rotation; }
        lua::PushBoolean(state, valid);
        return 1;
    }

    int GameObjectEditor::LuaTransform(void* state)
    {
        Transform value;
        const bool valid = selected_ && !dragging_ && !clickCaptured_ && !gizmoUsing_ &&
            ReadNumber(state, 1, value.x) && ReadNumber(state, 2, value.y) && ReadNumber(state, 3, value.z) &&
            ReadNumber(state, 4, value.yaw) && ReadNumber(state, 5, value.pitch) && ReadNumber(state, 6, value.roll) &&
            IsValidPosition(value.x, value.y, value.z);
        if (valid)
        {
            selection_.transform = value;
            selection_.transform.yaw = NormalizeDegrees(value.yaw);
            selection_.transform.pitch = NormalizeDegrees(value.pitch);
            selection_.transform.roll = NormalizeDegrees(value.roll);
            deferredSync_.reset();
            RebuildMatrix();
            Publish("end");
        }
        lua::PushBoolean(state, valid);
        return 1;
    }

    int GameObjectEditor::LuaSetAxis(void* state)
    {
        std::string value;
        bool valid = ReadString(state, 1, value) && !dragging_ && !clickCaptured_ && !gizmoUsing_;
        if (valid)
        {
            if (_stricmp(value.c_str(), "all") == 0)
                axis_ = Axis::All;
            else if (_stricmp(value.c_str(), "x") == 0)
                axis_ = Axis::X;
            else if (_stricmp(value.c_str(), "y") == 0)
                axis_ = Axis::Y;
            else if (_stricmp(value.c_str(), "z") == 0)
                axis_ = Axis::Z;
            else
                valid = false;
        }
        lua::PushBoolean(state, valid ? 1 : 0);
        return 1;
    }

    int GameObjectEditor::LuaPoll(void* state)
    {
        if (!state || !pending_.valid)
            return 0;

        PendingPoll poll = std::move(pending_);
        pending_ = {};

        lua::PushString(state, poll.phase.c_str());
        lua::PushNumber(state, static_cast<double>(poll.sequence));
        lua::PushNumber(state, poll.selection.transform.x);
        lua::PushNumber(state, poll.selection.transform.y);
        lua::PushNumber(state, poll.selection.transform.z);
        lua::PushNumber(state, poll.selection.transform.yaw);
        lua::PushNumber(state, poll.selection.transform.pitch);
        lua::PushNumber(state, poll.selection.transform.roll);
        lua::PushString(state, poll.selection.identity.c_str());
        lua::PushString(state, poll.selection.nonce.c_str());
        return 10;
    }

    GameObjectEditor g_gameObjectEditor;
}
