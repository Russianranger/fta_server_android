"""Run with Python and lupa.lua51; optional first argument is its module directory."""
from pathlib import Path
import sys

if len(sys.argv) > 1:
    sys.path.insert(0, sys.argv[1])
from lupa.lua51 import LuaRuntime

lua = LuaRuntime(unpack_returned_tuples=True)
lua.execute(r"""
now, queries, gcdEnd, writes = 10, 0, 0, 0
known = {[35395]=true, [12345]=true, [20271]=true, [301668]=true,
    [19434]=true, [49050]=true, [2643]=true, [49048]=true}
names = {[35395]='Crusader Strike', [12345]='Test Spell', [20271]='Judgement'}
BOOKTYPE_SPELL = 'spell'
hooks = {}
function GetTime() return now end
function IsSpellKnown(id) return known[id] end
function UnitName() return 'Tester' end
function GetRealmName() return 'Realm' end
function UnitHasVehicleUI() return false end
function SendAddonMessage() queries = queries + 1 end
function GetSpellInfo(id) return names[id] end
function GetSpellLink(id, book)
    if type(id) == 'string' then
        for spell,name in pairs(names) do if name==id then id=spell; break end end
    end
    if book then id = id==7 and 35395 or 20271 end
    return '|Hspell:' .. tostring(id) .. '|hSpell|h'
end
function GetSpellCooldown(id)
    if id == 301668 then return 0, 0, 1 end
    if suppressGcd then return 0, 0, 1 end
    if now < gcdEnd then return gcdEnd-1.5, 1.5, 1 end
    return 0, 0, 1
end
function GetActionInfo(slot)
    if slot==1 then return 'spell',7,'spell',35395 end
    if slot==2 then return 'macro',1 end
    if slot==3 then return 'spell',8,'spell',12345 end
    if slot==5 then return 'spell',10,'spell',301668 end
    if slot==6 then return 'spell',11,'spell',49050 end
    if slot==7 then return 'spell',12,'spell',49048 end
    if slot==8 then return 'spell',13,'spell',2643 end
    return 'spell',9,'spell',20271
end
function GetMacroSpell() return 'Crusader Strike' end
function GetActionCooldown(slot)
    return GetSpellCooldown(slot==1 and 35395 or slot==3 and 12345 or 20271)
end
function GetActionCount() return 0 end
function CreateFrame()
    frame={scripts={}}
    function frame:RegisterEvent() end
    function frame:SetScript(event,fn) self.scripts[event]=fn end
    return frame
end
function CooldownFrame_SetTimer(cd,start,duration,enabled)
    cd.start, cd.duration, cd.enabled = start, duration, enabled
    cd.history[#cd.history+1]={start,duration}
    writes=writes+1
end
function hooksecurefunc(name,fn) hooks[name]=fn end
function ActionButton_UpdateCount(button)
    button.count:SetText('native')
    if hooks.ActionButton_UpdateCount then hooks.ActionButton_UpdateCount(button) end
end
function ActionButton_UpdateCooldown(button)
    CooldownFrame_SetTimer(button.cooldown,GetActionCooldown(button.action))
    if hooks.ActionButton_UpdateCooldown then hooks.ActionButton_UpdateCooldown(button) end
end
function ActionButton_Update(button)
    ActionButton_UpdateCount(button)
    ActionButton_UpdateCooldown(button)
end
Generic={}
function Generic:GetName() return self.name end
function Generic:GetAttribute() return self.action end
function Generic:GetSpellId()
    if self._state_type~='action' then return nil end
    if self._state_action==2 then return 35395 end
    local _,_,_,spell=GetActionInfo(self._state_action)
    return spell
end
function Generic:UpdateAction()
    CooldownFrame_SetTimer(self.cooldown,self:GetCooldown())
    if self:IsConsumableOrStackable() then self.count:SetText(tostring(self:GetCount()))
    else self.count:SetText('native') end
end
Action=setmetatable({}, {__index=Generic})
function Action:GetCooldown() return GetActionCooldown(self._state_action) end
function Action:GetCount() return 0 end
function Action:IsConsumableOrStackable() return false end
Item=setmetatable({}, {__index=Generic})
function Item:GetCooldown() return 20, 30, 1 end
function Item:GetCount() return 5 end
function Item:IsConsumableOrStackable() return true end
function makeButton(name,slot,library)
    local b={name=name,action=slot,count={},cooldown={history={}}}
    function b.count:SetText(text) self.text=text end
    function b.count:Show() end
    if library then
        b._state_type,b._state_action='action',slot
        return setmetatable(b,{__index=Action})
    end
    return setmetatable(b,{__index=Generic})
end
ActionButton1=makeButton('ActionButton1',1)
ActionButton2=makeButton('ActionButton2',4)
ActionButton3=makeButton('ActionButton3',5)
ActionButton4=makeButton('ActionButton4',6)
ActionButton5=makeButton('ActionButton5',7)
ActionButton6=makeButton('ActionButton6',8)
ElvButton=makeButton('ElvButton',2,true)
SecondButton=makeButton('SecondButton',3,true)
HookButton=makeButton('HookButton',5,true)
AimedButton=makeButton('AimedButton',6,true)
MultiButton=makeButton('MultiButton',7,true)
lib={callbacks={}}
function lib:GetAllButtons()
    return {[ElvButton]=true,[SecondButton]=true,[HookButton]=true,[AimedButton]=true,[MultiButton]=true}
end
function lib.RegisterCallback(owner,event,fn) lib.callbacks[event]=fn end
function LibStub(name) if name=='LibActionButton-1.0' then return lib end end
function tick(t) now=t; frame.scripts.OnUpdate(frame,0.06) end
function event(name,...) frame.scripts.OnEvent(frame,name,...) end
function snapshot(message,sender,prefix)
    event('CHAT_MSG_ADDON',prefix or 'SCC1',message,'WHISPER',sender or 'Tester')
end
""")
addon = Path(__file__).resolve().parents[1] / 'SpellChargeCooldowns.lua'
lua.execute(addon.read_text(encoding='utf-8'))
lua.execute(r"""
event('PLAYER_ENTERING_WORLD'); tick(10)
assert(ElvButton.count.text==nil, 'No invented charge state without server')
snapshot('B')
snapshot('S\t35395\t2\t2\t0\t0')
snapshot('S\t12345\t3\t3\t0\t0')
snapshot('E'); tick(10)
assert(ElvButton.count.text=='2' and ActionButton1.count.text=='2')
assert(SecondButton.count.text=='3', 'Dynamically discover another spell')
snapshot('S\t35395\t2\t1\t6000\t6000')
gcdEnd=11.5; event('SPELL_UPDATE_COOLDOWN'); tick(10)
assert(ElvButton.cooldown.duration==1.5, 'Show native GCD when a charge is available')
ActionButton_UpdateCooldown(ActionButton2)
assert(ActionButton2.cooldown.duration==1.5, 'Other spell retains native GCD')
-- The native clear/restore packets can dispatch separate cooldown events.
-- Exercise LAB's direct read as well as our scheduled refresh during the gap.
suppressGcd=true
for i=1,5 do
    event('SPELL_UPDATE_COOLDOWN'); tick(10+i*0.1)
    local start,duration=ElvButton:GetCooldown()
    assert(start==10 and duration==1.5, 'Native clear must not replace GCD with recharge')
end
-- Stock bars may repaint, but LAB must not force a full button refresh for
-- unrelated cooldown events when its effective timer and count are unchanged.
local history=#ElvButton.cooldown.history
for i=6,9 do event('ACTIONBAR_UPDATE_COOLDOWN'); tick(10+i*0.1) end
assert(#ElvButton.cooldown.history==history, 'Unchanged LAB timer must not be restarted')
suppressGcd=false
tick(11.5)
assert(ElvButton.cooldown.start==10 and ElvButton.cooldown.duration==6)
snapshot('S\t35395\t2\t0\t4500\t6000,6000'); tick(11.5)
assert(ElvButton.count.text=='0' and ElvButton.cooldown.start==10)
local before=writes
for i=1,20 do tick(11.5+i*0.06) end
assert(writes==before, 'Idle updates must not restart the cooldown animation')
-- LAB can update frequently: it must always read the SAME recharge timer, never
-- draw native zero then have an addon post-callback replace it with six seconds.
for i=1,10 do
    ElvButton:UpdateAction()
    local last=ElvButton.cooldown.history[#ElvButton.cooldown.history]
    assert(last[1]==10 and last[2]==6, 'No native/charge timer alternation')
end
snapshot('S\t12345\t3\t0\t3000\t3000,4000,5000'); tick(13)
assert(SecondButton.count.text=='0' and ElvButton.count.text=='0')
tick(16)
assert(ElvButton.count.text=='1' and ElvButton.cooldown.start==16)
assert(SecondButton.count.text=='1', 'Separate queues advance independently')
tick(22)
assert(ElvButton.count.text=='2')
snapshot('S\t35395\t2\t0\t6000\t6000,6000','Other'); tick(22.1)
assert(ElvButton.count.text=='2', 'Reject another sender')
snapshot('S\t35395\t2\t0\t6000\t0,6000'); tick(22.2)
assert(ElvButton.count.text=='2', 'Reject invalid recovery interval')
-- Paging must dispatch through the new native metatable, not a saved spell method.
ElvButton._state_type='item'; setmetatable(ElvButton,{__index=Item})
event('ACTIONBAR_PAGE_CHANGED'); tick(22.3)
assert(ElvButton.cooldown.duration==30 and ElvButton.count.text=='5')
ElvButton._state_type='action'; setmetatable(ElvButton,{__index=Action})
event('ACTIONBAR_PAGE_CHANGED'); tick(22.4)
assert(ElvButton.count.text=='2')
snapshot('B'); snapshot('E'); tick(22.5)
assert(ElvButton.count.text=='native', 'Empty full snapshot removes stale definitions')
event('PLAYER_ENTERING_WORLD'); tick(23)
snapshot('S\t1\t4000\t4000\t0',nil,'CSCHG1'); tick(23.1)
assert(ElvButton.count.text=='1', 'Retain old-server compatibility during deployment')
gcdEnd=24.6; event('SPELL_UPDATE_COOLDOWN'); tick(23.1)
assert(ElvButton.cooldown.duration==1.5)
suppressGcd=true
event('UNIT_SPELLCAST_INTERRUPTED','player'); tick(23.15)
assert(ElvButton.cooldown.duration==4, 'Cancelled casts must release cached GCD')
suppressGcd=false; gcdEnd=0
known[35395]=false; event('SPELLS_CHANGED'); tick(23.2)
assert(ElvButton.count.text=='native', 'Unlearning restores native display')
""")
lua.execute(r"""
-- The new protocol carries each deadline independently. Keep the tests above
-- for old-server compatibility while the addon and core are deployed separately.
now=100; gcdEnd=0; known[35395]=true
event('PLAYER_ENTERING_WORLD')
snapshot('B')
snapshot('P\t301668\t3\t3\t0\t0')
snapshot('P\t35395\t2\t2\t1\t0')
snapshot('E'); tick(100)
assert(HookButton.count.text=='3' and ActionButton3.count.text=='3')
snapshot('P\t301668\t3\t2\t0\t30000:30000'); tick(100)
assert(HookButton.cooldown.start==100 and HookButton.cooldown.duration==30)
tick(103); snapshot('P\t301668\t3\t1\t0\t27000:30000,30000:30000'); tick(103)
assert(HookButton.count.text=='1' and HookButton.cooldown.start==100, 'Second cast preserves first timer')
tick(106); snapshot('P\t301668\t3\t0\t0\t24000:30000,27000:30000,30000:30000'); tick(106)
assert(HookButton.count.text=='0' and HookButton.cooldown.start==100, 'Third cast preserves first timer')
local history=#HookButton.cooldown.history
for i=1,10 do event('SPELL_UPDATE_COOLDOWN'); tick(106+i*0.1) end
assert(#HookButton.cooldown.history==history, 'Independent timer must not strobe on unrelated events')
tick(129.999); assert(HookButton.count.text=='0')
tick(130)
assert(HookButton.count.text=='1' and ActionButton3.count.text=='1', 'First charge returns at 30 seconds')
assert(HookButton.cooldown.start==103 and HookButton.cooldown.duration==30,
    'Display next deadline without restarting it')
gcdEnd=131.5; event('SPELL_UPDATE_COOLDOWN'); tick(130)
assert(HookButton.cooldown.start==103 and HookButton.cooldown.duration==30, 'Off-GCD hook keeps its recharge display')
snapshot('P\t35395\t2\t1\t1\t6000:6000'); tick(130)
assert(ElvButton.cooldown.duration==1.5, 'GCD spells retain the normal GCD overlay')
gcdEnd=0
tick(132.999); assert(HookButton.count.text=='1')
tick(133)
assert(HookButton.count.text=='2' and ActionButton3.count.text=='2', 'Second charge returns at 33 seconds')
assert(HookButton.cooldown.start==106, 'Display the last pending charge')
tick(135.999); assert(HookButton.count.text=='2')
tick(136)
assert(HookButton.count.text=='3' and HookButton.cooldown.duration==0, 'Third charge returns at 36 seconds')

-- Reusing the recovered charge must leave the other two deadlines alone.
tick(200); snapshot('P\t301668\t3\t0\t0\t30000:30000,33000:30000,36000:30000'); tick(200)
tick(230); assert(HookButton.count.text=='1')
tick(230.5); snapshot('P\t301668\t3\t0\t0\t2500:30000,5500:30000,30000:30000'); tick(230.5)
assert(HookButton.cooldown.start==203, 'Reused charge does not replace the earliest pending timer')
tick(233); assert(HookButton.count.text=='1' and HookButton.cooldown.start==206)
tick(236); assert(HookButton.count.text=='2' and HookButton.cooldown.start==230.5)
tick(260.5); assert(HookButton.count.text=='3')

-- A later cast with a shorter modified recharge can return before an older one.
tick(300); snapshot('P\t301668\t3\t0\t0\t30000:30000,10000:10000,10000:10000'); tick(300)
assert(HookButton.cooldown.duration==10, 'Choose earliest deadline even if packet order differs')
tick(310)
assert(HookButton.count.text=='2' and HookButton.cooldown.duration==30, 'Equal deadlines return together')
tick(320); event('PLAYER_ENTERING_WORLD')
snapshot('B'); snapshot('P\t301668\t3\t2\t0\t10000:30000'); snapshot('E'); tick(320)
assert(HookButton.count.text=='2' and HookButton.cooldown.start==300, 'Relog snapshot retains progress')
tick(330); assert(HookButton.count.text=='3')

for _, invalid in ipairs({
    'P\t301668\t3\t0\t0\t30000:30000',
    'P\t301668\t3\t2\t0\t0:30000',
    'P\t301668\t3\t2\t0\t30000:0',
    'P\t301668\t3\t2\t0\t30000:86400001',
    'P\t301668\t3\t2\t0\t691200001:30000',
    'P\t301668\t3\t2\t0\t30000:30000,',
    'P\t301668\t3\t2\t0\t,30000:30000',
    'P\t301668\t3\t1\t0\t30000:30000,,30000:30000',
    'P\t301668\t3\t2\t0\t30000:30000:30000',
    'P\t301668\t3\t2\t2\t30000:30000',
    'P\t301668\t3\t3\t0\t30000:30000',
    'P\t301668\t9\t9\t0\t0',
    'P\t301668\t3\t4\t0\t0',
}) do
    snapshot(invalid); tick(330)
    assert(HookButton.count.text=='3', 'Reject malformed independent snapshot: '..invalid)
end
snapshot('P\t301668\t3\t2\t0\t30000:30000','Other'); tick(330)
assert(HookButton.count.text=='3', 'Ignore another sender for new protocol')
tick(400)
snapshot('P\t12345\t8\t0\t1\t1000:3000,1000:3000,2000:3000,3000:3000,3000:3000,4000:4000,5000:5000,6000:6000')
tick(400); assert(SecondButton.count.text=='0', 'SQL capacity up to eight remains supported')
tick(401); assert(SecondButton.count.text=='2')
tick(403); assert(SecondButton.count.text=='5')
tick(406); assert(SecondButton.count.text=='8')
snapshot('B'); snapshot('E'); tick(407)
assert(HookButton.count.text=='native', 'Removing a definition restores the native button')

-- Both spells/ranks receive the same authoritative pool snapshot. Neither
-- button may predict a separate supply of charges or restart the other timer.
now=500; gcdEnd=0; event('PLAYER_ENTERING_WORLD')
local function shotPool(count, timers)
    for _, spell in ipairs({19434,49050,2643,49048}) do
        snapshot('P\t'..spell..'\t2\t'..count..'\t1\t'..timers)
    end
end
local function checkShots(count, start)
    for _, button in ipairs({AimedButton,MultiButton,ActionButton4,ActionButton5,ActionButton6}) do
        assert(button.count.text==tostring(count), 'Shared count on '..button.name)
        assert(button.cooldown.start==start, 'Shared next-return timer on '..button.name)
    end
end
snapshot('B'); shotPool(2,'0'); snapshot('E'); tick(500); checkShots(2,0)
shotPool(1,'10000:10000'); tick(500); checkShots(1,500)
tick(503); shotPool(0,'7000:10000,10000:10000'); tick(503); checkShots(0,500)
tick(509.999); checkShots(0,500)
tick(510); checkShots(1,503)
tick(513); checkShots(2,0)
-- A Multi-Shot cooldown modifier affects that cast's timer in the common pool.
tick(520); shotPool(0,'10000:10000,9000:9000'); tick(520)
assert(AimedButton.cooldown.duration==9 and MultiButton.cooldown.duration==9)
tick(529); checkShots(1,520)
-- Readiness/full reset snapshots refresh all members immediately.
shotPool(2,'0'); tick(529); checkShots(2,0)
-- A character can use and restore the pool without knowing the canonical spell.
known[19434]=false; known[49050]=false
now=540; event('PLAYER_ENTERING_WORLD'); snapshot('B')
snapshot('P\t2643\t2\t1\t1\t4000:10000')
snapshot('P\t49048\t2\t1\t1\t4000:10000')
snapshot('E'); tick(540)
assert(MultiButton.count.text=='1' and MultiButton.cooldown.start==534)
assert(ActionButton6.count.text=='1' and AimedButton.count.text=='native')
tick(544); assert(MultiButton.count.text=='2' and ActionButton6.count.text=='2')
""")
assert '## X-WarcraftXL-Required: 1' in addon.with_suffix('.toc').read_text()
print('PASS: Lua 5.1; dynamic spells; 2/3-charge queues; ElvUI no idle redraw or timer alternation; '
      'GCD clear/restore gaps; cancellation; redundant cooldown events; stock bars; macros; '
      'item paging; snapshots; validation; legacy bridge; required tag; independent 30/33/36 recovery; '
      'earliest timer; recasts; out-of-order and simultaneous returns; off-GCD; relog; 8 charges; '
      'shared Aimed Shot/Multi-Shot snapshots; downranks; reset; Multi-Shot-only character')
