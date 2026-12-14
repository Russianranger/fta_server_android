-- FTA_REQUIRED_VISUAL_SETTINGS_V1
-- Appended to the existing GlueXML and FrameXML video panels; independent of optional addons.
do
    local required = { specular = "0", projectedtextures = "1" };
    local nativeSetCVar = SetCVar;

    local function Enforce()
        for name, value in pairs(required) do
            if GetCVar(name) ~= value then
                nativeSetCVar(name, value);
            end
        end
    end

    -- Clamp before changing the CVar; preserve every unrelated CVar, extra argument and return value.
    SetCVar = function(name, value, ...)
        local forced = type(name) == "string" and required[string.lower(name)];
        if forced then
            value = forced;
        end
        return nativeSetCVar(name, value, ...);
    end

    local function After(name, callback)
        local original = _G[name];
        if type(original) ~= "function" then
            return;
        end
        if type(hooksecurefunc) == "function" then
            hooksecurefunc(name, callback);
        else
            -- GlueXML does not expose the secure-hook API on every supported client.
            local function Complete(...)
                callback();
                return ...;
            end
            _G[name] = function(...)
                return Complete(original(...));
            end
        end
    end

    -- These native paths can update CVars without going through the Lua SetCVar function.
    After("ConsoleExec", Enforce);
    After("RestoreVideoEffectsDefaults", Enforce);

    local setupControl = BlizzardOptionsPanel_SetupControl;
    BlizzardOptionsPanel_SetupControl = function(control)
        setupControl(control);
        local forced = control.cvar and required[string.lower(control.cvar)];
        if not forced then
            return;
        end

        local checked = forced == "1";
        local nativeChecked = getmetatable(control).__index.SetChecked;
        control.SetChecked = function(self)
            nativeChecked(self, checked);
        end
        control.Enable = function(self)
            self:Disable();
        end
        control.SetValue = function(self)
            self.value = forced;
            self.newValue = nil;
            SetCVar(self.cvar, forced, self.event);
        end
        control.value = forced;
        control.defaultValue = forced;
        control.newValue = nil;
        control.tooltipRequirement = "Required for this client.";
        control:SetChecked(checked);
        control:Disable();

        -- Presets must agree with the locked controls, including the lowest quality preset.
        for _, preset in ipairs(GraphicsQualityLevels or {}) do
            preset[control:GetName()] = checked;
        end
        Enforce();
    end

    Enforce();
end
