
-- FTA Questie server bridge: register current native DBC bounds without inventing map coordinates.
function QuestieCompat.RegisterServerMap(area, map)
    local function finite(value)
        return type(value) == "number" and value == value and math.abs(value) < 10000000
    end
    if not ZoneDB.private or not finite(area) or area <= 0 or not finite(map.id) or map.id <= 0
        or not finite(map.map) or not finite(map.x1) or not finite(map.x2)
        or not finite(map.y1) or not finite(map.y2) or map.x1 == map.x2 or map.y1 == map.y2 then return end
    local zones = ZoneDB.private
    local ui = zones.areaIdToUiMapId[area] or (1000000 + area)
    local old = QuestieCompat.UiMapData[ui]
    -- A dungeon's floors need their own DungeonMap definitions; do not flatten them into the entrance map.
    if old and (old.mapType == 4 or old.mapType == 5) then return end
    local data = {map.y1 - map.y2, map.x1 - map.x2, map.y1, map.x1,
        mapID=map.id, instance=map.map, name=map.name or (old and old.name) or tostring(area),
        mapType=old and old.mapType or 3, parentMapID=old and old.parentMapID or 0}
    zones.areaIdToUiMapId[area], zones.uiMapIdToAreaId[ui] = ui, area
    QuestieCompat.UiMapData[ui] = data
    mapIdToUiMapId[map.id], mapIdToUiMapId[NormalizeMapKey(map.id, 0)] = ui, ui
    zoneNameToUiMapId[data.name], zoneNameToAreaId[data.name], areaIdToZoneName[area] = ui, area, data.name
    local hbd = LibStub("HereBeDragonsQuestie-2.0", true)
    if hbd and hbd.mapData then
        hbd.mapData[ui] = {data[1], data[2], data[3], data[4], instance=data.instance,
            name=data.name, mapType=data.mapType, parent=data.parentMapID}
    end
end
