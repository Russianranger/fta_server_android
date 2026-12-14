"""Exercise the existing production addon with glyph-modified shared-pool snapshots."""
from pathlib import Path
import runpy

REPO = Path(__file__).resolve().parents[2]
suite = runpy.run_path(str(REPO / 'apps/SpellChargeCooldowns/tests/test_addon.py'))
suite['lua'].execute(r"""
known[19434], known[49050], known[16166], known[16188] = true, true, true, true
local originalActionInfo = GetActionInfo
function GetActionInfo(slot)
    if slot == 9 then return 'spell', 14, 'spell', 16166 end
    if slot == 10 then return 'spell', 15, 'spell', 16188 end
    return originalActionInfo(slot)
end
MasteryButton = makeButton('MasteryButton', 9, true)
SwiftnessButton = makeButton('SwiftnessButton', 10, true)
local originalButtons = lib.GetAllButtons
function lib:GetAllButtons()
    local buttons = originalButtons(self)
    buttons[MasteryButton], buttons[SwiftnessButton] = true, true
    return buttons
end
local function pool(members, maximum, count, pending)
    for _, spell in ipairs(members) do
        snapshot('P\t'..spell..'\t'..maximum..'\t'..count..'\t1\t'..pending)
    end
end
local function check(buttons, count, start, duration)
    for _, button in ipairs(buttons) do
        assert(button.count.text == tostring(count), 'Incorrect shared glyph charge count')
        assert(button.cooldown.start == start, 'Glyph timer was restarted or counted twice')
        assert(button.cooldown.duration == duration, 'Glyph duration differs from the server snapshot')
    end
end
gcdEnd = 0
now = 702; event('PLAYER_ENTERING_WORLD')
snapshot('B'); pool({19434, 49050, 2643, 49048}, 2, 0, '6000:8000,9000:9000'); snapshot('E')
tick(702); check({AimedButton, MultiButton, ActionButton4, ActionButton5, ActionButton6}, 0, 700, 8)
tick(708); check({AimedButton, MultiButton, ActionButton4, ActionButton5, ActionButton6}, 1, 702, 9)
tick(711); check({AimedButton, MultiButton}, 2, 0, 0)
now = 802; event('PLAYER_ENTERING_WORLD')
snapshot('B'); pool({16166, 16188}, 3, 1, '148000:150000,120000:120000'); snapshot('E')
tick(802); check({MasteryButton, SwiftnessButton}, 1, 802, 120)
tick(922); check({MasteryButton, SwiftnessButton}, 2, 800, 150)
tick(950); check({MasteryButton, SwiftnessButton}, 3, 0, 0)
""")
print('PASS: production addon displays glyph-modified 8/9 and 150/120 second shared recoveries '
      'without double reduction')
