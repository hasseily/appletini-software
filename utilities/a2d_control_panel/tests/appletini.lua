-- Boot the external DeskTop test harness, which loads this file again
-- after DeskTop starts. Windows MAME uses %VAR% instead of $VAR.
if not test then
  local basedir = assert(os.getenv("BASEDIR"), "Run tests/run_mame.py")
  if emu.subst_env("$BASEDIR") ~= basedir then
    local expand = emu.subst_env
    emu.subst_env = function(s)
      local key = s:match("^%$([%w_]+)$")
      if key then return os.getenv(key) or "" end
      return expand(s)
    end
  end
  dofile(basedir .. "/tests/lib/autoboot.lua")
  return
end

local path = "/A2.DESKTOP/APPLE.MENU/CONTROL.PANELS/APPLETINI"

-- Exercise the installed DA, including the inline SmartPort command and
-- parameter list. MAME has no Appletini card, so answer at the ROM entry.
local function InstallCard(prior_id)
  local cpu = machine.devices[":maincpu"]
  local mem = cpu.spaces["program"]
  local card = { reads = 0, selections = 0, edits = 0, preview = 0, saved = "1200x800",
                 version = "F1.4.0", size = "1", speed = "4", cpu = "65C02", turbo = "OFF",
                 ram = "8", gs_speed = "3", live = 6, mirror = "ON" }
  local id, state, offset = prior_id or 0, prior_id and 2 or 0, 0
  local candidate

  -- The first 384-byte boundary falls inside video.size_multiplier.
  local function Snapshot()
    local mode = card.early_keep and card.saved or candidate or card.saved
    return [[boot.menu.seconds=3
boot.device=SMARTPORT
video.scanlines=OFF
video.pixel_mask=OFF
video.brightness=0
video.black_level=0
video.contrast=100
video.gamma=100
video.output=COLOR
video.mono.color=WHITE
video.color.mode=RGB
video.dhgr.col140m=ON
video.video7.monochrome=ON
video.ghosting=OFF
video.blur=OFF
video.dot.bleed=OFF
video.format.badge=ON
video.border.enabled=ON
]] .. "video.size_multiplier=" .. card.size .. "\n" ..
      "video.resolution=" .. mode .. "\n" ..
      "video.border.color=0\nvideo.border.outside=BEZEL\nvideo.bezel.visible=ON\n" ..
      "video.debug.overlay=OFF\nvideo.glow=OFF\nvtw.cpu=" .. card.cpu .. "\n" ..
      "vtw.speed=" .. card.speed .. "\nvtw.enabled=ON\nvtw.turbo.enabled=" .. card.turbo .. "\n"
  end

  local function Status()
    local ready = state == 2
    local text = ready and not card.gs_only and Snapshot() or ""
    local speed, slots, valid = 0xFF, 0, 0
    if ready and card.gs then
      text = "video.resolution=1200x800\nvideo.blur=OFF\nvtw.enabled=ON\n" ..
             "video.brightness=0\nvideo.black_level=0\nvideo.contrast=100\nvideo.gamma=100\n" ..
             "vtw.iigs.local_ram=" .. card.ram .. "\n" ..
             "vtw.iigs.speed=" .. card.gs_speed .. "\nvtw.iigs.video_mirror=" .. card.mirror .. "\n"
      if card.blend then text = text .. "video.iigs.640_blend=" .. card.blend .. "\n" end
      speed, slots, valid = card.live, 0xD6, 1
    end
    local part = text:sub(offset + 1, offset + 384)
    local preview = ready and card.preview or 0
    local result, message = 0, ""
    if card.gs_only and ready then
      result, message = 3, "Requires an Apple IIgs."
    elseif preview ~= 0 then
      if card.early_keep then
        result, message = 3, "Resolution preview expired or changed."
      elseif card.expire then
        candidate, card.preview, preview = nil, 0, 0
        result, message = 6, "Resolution reverted."
      else
        result, message = 7, "Click Keep within 15 seconds to use this resolution."
      end
    end
    local header = string.pack("<c4BBI2I2I2I2BBc16c64I2BBBxI2",
                               "ACFG", 2, result, 126,
                               #text, offset, #part, #message, state,
                               card.gs_only and "F1.4.0dev78" or card.version,
                               message, id, speed, slots, valid, preview)
    if state == 1 then state = 2 end -- one busy reply per queued request
    return header .. string.rep("\0", 128 - #header) .. part
  end

  local function Control(buf)
    local len = mem:read_u16(buf)
    local op = mem:read_u8(buf+3)
    local next_id = mem:read_u16(buf+4)
    assert(mem:read_u8(buf+2) == 2 and next_id ~= 0 and state ~= 1)
    if op == 3 then -- SELECT
      assert(state == 2 and next_id == id and len == 6)
      offset = mem:read_u16(buf+6)
      assert(offset == 384)
      card.selections = card.selections + 1
      return
    end
    assert(next_id ~= id)
    id, state, offset = next_id, 1, 0
    if op == 1 then -- READ
      assert(len == 4)
      card.reads = card.reads + 1
    elseif op == 2 then -- SET
      assert(not candidate and len >= 7 and len <= 99)
      card.edits = card.edits + 1
      local edit = ""
      for i = 6,len+1 do edit = edit .. string.char(mem:read_u8(buf+i)) end
      if edit == "video.size_multiplier=2" then
        card.size = "2"
      elseif not card.gs and edit:match("^vtw%.speed=[0-8]$") then
        card.speed = edit:sub(-1)
        assert(card.speed ~= "7" or card.turbo == "ON", "TURBO without opt-in")
        assert(card.speed ~= "8" or card.cpu == "65816", "66.67 MHz on a 65C02")
      elseif card.gs and edit:match("^vtw%.iigs%.speed=%d$") then
        card.gs_speed = edit:sub(-1)
        card.live = tonumber(card.gs_speed)
      elseif card.gs and edit:match("^vtw%.iigs%.video_mirror=") then
        assert(card.ram ~= "motherboard", "mirror edit with motherboard RAM")
        card.mirror = edit:match("=(.+)$")
        assert(card.mirror == "OFF" or card.mirror == "ON")
      elseif card.gs and card.blend and edit:match("^video%.iigs%.640_blend=") then
        card.blend = edit:match("=(.+)$")
        assert(card.blend == "OFF" or card.blend == "ON")
      else
        candidate = assert(edit:match("^video%.resolution=(%d+x%d+)$"), edit)
        card.preview = id
      end
    else -- KEEP or REVERT must reference the active preview, not the new ID
      assert((op == 4 or op == 5) and candidate and len == 6)
      assert(mem:read_u16(buf+6) == card.preview)
      if op == 4 then
        if not card.early_keep then
          card.early_keep = true -- mode switch has not yet finished
          return
        end
        card.saved = candidate
      end
      candidate, card.preview, card.early_keep = nil, 0, false
    end
  end

  local function Dispatch()
    local stack = cpu.state.SP.value + 1
    local ret = mem:read_u16(stack)
    local cmd, params = mem:read_u8(ret+1), mem:read_u16(ret+2)
    mem:write_u16(stack, ret+3)
    assert(mem:read_u8(params) == 3 and mem:read_u8(params+1) == 0)
    local buf, code = mem:read_u16(params+2), mem:read_u8(params+4)
    local data
    if cmd == 0 and code == 3 then -- controller DIB
      data = string.pack("c8Bc16xxBB", "", 12, card.controller or "Appletini SP    ", 1, 0)
      card.identified = not card.controller
    elseif code == 0x89 and card.identified then
      if cmd == 4 then
        Control(buf)
        return 0
      end
      assert(cmd == 0)
      data = Status()
      if card.short and offset > 0 then data = data:sub(1,-2) end
    else
      error("unexpected SmartPort command or missing controller check")
    end
    for i = 1,#data do mem:write_u8(buf+i-1, data:byte(i)) end
    return #data
  end

  local signature = { [0xC701]=0x20, [0xC703]=0, [0xC705]=3, [0xC707]=0,
                      [0xC70D]=0x4C, [0xC70E]=0x26, [0xC70F]=0xC7, [0xC7FF]=0x0A }
  local reply
  card.tap = mem:install_read_tap(0xC700, 0xC7FF, "appletini", function(addr)
      if addr == 0xC726 and cpu.state.PC.value == addr then
        local ok, n = pcall(Dispatch)
        if not ok then test.Failure(n) end
        -- LDX #lo / LDY #hi / LDA #0 / CLC / RTS
        reply = string.char(0xA2, n & 255, 0xA0, n >> 8, 0xA9, 0, 0x18, 0x60)
      end
      if reply and addr >= 0xC726 and addr < 0xC726 + #reply then
        return reply:byte(addr - 0xC726 + 1)
      end
      return signature[addr]
  end)
  return card
end

local function Press(key, count)
  for _ = 1, count or 1 do
    if type(key) == "string" then apple2.Type(key) else key() end
    a2dtest.WaitForSystemTask()
  end
end

local function ClosePanel(card)
  Press(apple2.EscapeKey)
  card.tap:remove()
  a2dtest.ExpectNotHanging()
end

test.Step(
  "Appletini missing from slot 7",
  function()
    desktop.InvokePath(path)
    test.Snap("Appletini missing")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "No Appletini in slot 7", "missing card")
    apple2.EscapeKey()
    a2dtest.WaitForSystemTask()
    a2dtest.ExpectNotHanging()
end)

test.Step(
  "Appletini rejects a different controller, GS-only firmware and a truncated reply",
  function()
    local card = InstallCard()
    card.controller = "Appletini HD    "
    desktop.InvokePath(path)
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "No Appletini in slot 7", "wrong controller")
    card.controller, card.gs_only = nil, true
    apple2.Type("R")
    a2dtest.WaitForSystemTask()
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "Host unavailable", "GS-only firmware")
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.preview, 0, "no edit when the card refuses READ")

    card.gs_only, card.short = false, true
    apple2.Type("R")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.selections, 1, "request the second chunk")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "Could not read settings", "truncated reply")
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.preview, 0, "no edit with incomplete settings")
    apple2.EscapeKey()
    a2dtest.WaitForSystemTask()
    card.tap:remove()
end)

test.Step(
  "Appletini refresh, edit, revert, keep, expiry and speed",
  function()
    local card = InstallCard(0x01FE) -- prior reply, then cross a request ID page boundary
    desktop.InvokePath(path)
    test.Snap("Appletini display settings")
    test.ExpectEquals(card.reads, 1, "request fresh settings on open")
    test.ExpectEquals(card.selections, 1, "read the second chunk")

    apple2.DownArrowKey()
    a2dtest.WaitForSystemTask()
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.size, "2", "change picture size")

    apple2.UpArrowKey()
    a2dtest.WaitForSystemTask()
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.Snap("Appletini resolution preview")
    test.ExpectNotEquals(card.preview, 0, "start a trial")
    apple2.EscapeKey()
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.preview, 0, "end the trial")
    test.ExpectEquals(card.saved, "1200x800", "revert the resolution")

    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    local ticket = card.preview
    apple2.ReturnKey()
    a2dtest.WaitForSystemTask()
    test.Expect(card.early_keep, "first Keep arrived before the switch finished")
    test.ExpectEquals(card.preview, ticket, "card still has the same trial")
    test.ExpectEquals(card.saved, "1200x800", "early Keep did not save")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "Keep", "offer a retry")
    apple2.ReturnKey()
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.saved, "1280x1024", "keep the new resolution")

    local reads = card.reads
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.ExpectNotEquals(card.preview, 0, "start another trial")
    card.expire = true -- firmware ends the trial without a keystroke
    util.WaitFor("fresh settings after expiry", function() return card.reads > reads end)
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.saved, "1280x1024", "expired trial did not change saved mode")

    reads = card.reads
    apple2.Type("R")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.reads, reads + 1, "refresh")
    apple2.TabKey()
    a2dtest.WaitForSystemTask()
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "Color decoder", "next settings page")

    local x, y = a2dtest.GetFrontWindowContentRect()
    a2d.InMouseKeysMode(function(m)
        m.MoveToApproximately(x + 40, y + 48) -- Speed
        m.Click()
        test.Snap("Appletini speed settings")
        test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "13 MHz", "saved 65C02 speed")
        m.MoveToApproximately(x + 420, y + 42) -- + on Saved speed
        m.Click()
    end)
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.speed, "5", "select the next speed with the mouse")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "26 MHz", "new saved speed")
    apple2.EscapeKey()
    a2dtest.WaitForSystemTask()
    card.tap:remove()
    a2dtest.ExpectNotHanging()
end)

test.Step(
  "Appletini displays IIgs running and saved speeds separately",
  function()
    local card = InstallCard()
    -- Supply a IIgs snapshot to the same simulated SmartPort controller.
    card.gs = true
    desktop.InvokePath(path)
    apple2.TabKey()
    a2dtest.WaitForSystemTask()
    test.Snap("Appletini IIgs status")
    local text = a2dtest.OCRFrontWindowContent()
    test.ExpectMatch(text, "33 MHz", "running speed")
    test.ExpectMatch(text, "Your Card slots", "slot mask")
    Press(apple2.TabKey, 2)
    test.ExpectNotMatch(a2dtest.OCRFrontWindowContent(), "640 Blend", "old firmware has no blend key")
    Press(apple2.TabKey)
    test.Snap("Appletini IIgs speed settings")
    text = a2dtest.OCRFrontWindowContent()
    test.ExpectMatch(text, "7 MHz", "saved speed")
    test.ExpectMatch(text, "8 MB", "local RAM")
    for i = 1,2 do -- Acceleration and Fast RAM must stay read-only
      apple2.Type("+")
      a2dtest.WaitForSystemTask()
      apple2.DownArrowKey()
      a2dtest.WaitForSystemTask()
    end
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.gs_speed, "4", "set the IIgs speed")
    Press("-", 3)
    test.ExpectEquals(card.gs_speed, "1", "F1.4.0 steps directly from 2.8 to 1 MHz")
    Press("-", 2)
    test.ExpectEquals(card.gs_speed, "7", "F1.4.0 steps from TURBO to 44.4 MHz")
    apple2.DownArrowKey()
    a2dtest.WaitForSystemTask()
    apple2.Type("-")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.mirror, "OFF", "disable video mirroring")
    ClosePanel(card)
end)

test.Step(
  "Appletini IIgs dev7 keeps preset numbers separate from menu order",
  function()
    local card = InstallCard()
    card.gs, card.version, card.live, card.gs_speed = true, "F1.4.1dev7", 8, "9"
    desktop.InvokePath(path)
    Press(apple2.TabKey)
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "66%.67 MHz", "live preset 8")
    card.live = 9
    Press("R")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "2%.6 MHz %(Stock%)", "live preset 9")
    Press(apple2.TabKey, 2)
    test.ExpectNotMatch(a2dtest.OCRFrontWindowContent(), "640 Blend", "blend requires its own key")
    Press(apple2.TabKey)
    test.Snap("Appletini IIgs stock preset")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "2%.6 MHz %(Stock%)", "saved preset 9")
    Press(apple2.DownArrowKey, 2)
    Press("+")
    test.ExpectEquals(card.gs_speed, "2", "Stock to 2.8 MHz")
    Press("-", 2)
    test.ExpectEquals(card.gs_speed, "1", "2.8 MHz through Stock to 1 MHz")
    Press("-")
    test.ExpectEquals(card.gs_speed, "0", "wrap to TURBO")
    Press("-")
    test.ExpectEquals(card.gs_speed, "8", "TURBO to 66.67 MHz")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "66%.67 MHz", "saved preset 8")
    Press("-")
    test.ExpectEquals(card.gs_speed, "7", "66.67 to 44.4 MHz")
    ClosePanel(card)
end)

test.Step(
  "Appletini IIgs dev10 blends 640 graphics and forces mirroring with motherboard RAM",
  function()
    local card = InstallCard()
    card.gs, card.version, card.blend = true, "F1.4.1dev10", "OFF"
    card.ram, card.mirror = "motherboard", "OFF"
    desktop.InvokePath(path)
    Press(apple2.TabKey, 3)
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "640 Blend", "blend on Levels")
    Press(apple2.DownArrowKey, 4)
    Press("+")
    test.ExpectEquals(card.blend, "ON", "enable blending while Blur is off")
    test.Snap("Appletini IIgs 640 blending")
    Press("-")
    test.ExpectEquals(card.blend, "OFF", "disable blending")
    card.blend = nil
    Press("R")
    test.ExpectNotMatch(a2dtest.OCRFrontWindowContent(), "640 Blend", "refresh removes an absent key")
    card.blend = "OFF"
    Press(apple2.TabKey)
    test.Snap("Appletini IIgs motherboard RAM")
    local text = a2dtest.OCRFrontWindowContent()
    test.ExpectMatch(text, "Motherboard", "read-only Fast RAM setting")
    test.ExpectMatch(text, "Mirror next boot%s+On", "effective mirroring despite saved Off")
    Press(apple2.DownArrowKey)
    local edits = card.edits
    Press("+")
    Press(apple2.DownArrowKey, 2)
    Press("-")
    test.ExpectEquals(card.edits, edits, "no RAM or mirror edit with motherboard RAM")
    card.ram = "14"
    Press("R")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "14 MB", "back to Appletini RAM")
    test.ExpectEquals(card.mirror, "OFF", "saved mirror preference survives RAM changes")
    Press("+")
    test.ExpectEquals(card.mirror, "ON", "mirror editable again")
    ClosePanel(card)
end)

test.Step(
  "Appletini //e speed choices follow firmware, processor and TURBO opt-in",
  function()
    local card = InstallCard()
    card.cpu, card.speed = "65816", "6"
    desktop.InvokePath(path)
    Press(apple2.TabKey, 3)
    test.ExpectNotMatch(a2dtest.OCRFrontWindowContent(), "640 Blend", "no IIgs controls on //e")
    Press(apple2.TabKey)
    Press(apple2.DownArrowKey, 2)
    Press("+")
    test.ExpectEquals(card.speed, "0", "F1.4.0 wraps at 44.4 MHz")
    card.version, card.speed = "F1.4.1dev10", "6"
    Press("R")
    Press("+")
    test.ExpectEquals(card.speed, "8", "66.67 MHz without TURBO opt-in")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "66%.67 MHz", "65816 preset 8")
    Press("+")
    test.ExpectEquals(card.speed, "0", "skip disabled TURBO")
    card.speed = "CUSTOM"
    Press("R")
    test.ExpectMatch(a2dtest.OCRFrontWindowContent(), "Custom", "custom divider")
    Press("-")
    test.ExpectEquals(card.speed, "8", "step back from a custom divider")
    Press("+")
    card.turbo = "ON"
    Press("R")
    Press("-")
    test.ExpectEquals(card.speed, "7", "wrap to TURBO with opt-in")
    Press("-")
    test.ExpectEquals(card.speed, "8", "TURBO to 66.67 MHz")
    card.cpu, card.speed = "65C02", "6"
    Press("R")
    Press("+")
    test.ExpectEquals(card.speed, "7", "65C02 steps directly from 33 MHz to TURBO")
    ClosePanel(card)
end)

print("PASS Appletini")
