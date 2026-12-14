-- File: cgps.lua
-- Place this in your Scripts/Eluna (or Lua/ScriptLoader) folder and restart the server.

local function OnCommand_CGPS(event, player, command, handler)
    if command:lower() == "cgps" then
        local mapId = player:GetMapId()
        local x, y, z = player:GetX(), player:GetY(), player:GetZ()
        -- Print to worldserver console
        print(string.format("%.2f, %.2f, %.2f", x, y, z))
        -- Optionally echo back to the player:
        handler:SendSysMessage(string.format("Coordinates logged to console: Map %d (%.2f, %.2f, %.2f)", mapId, x, y, z))
        return false  -- return false to prevent further handling
    end
end

RegisterPlayerEvent(42, OnCommand_CGPS)
