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
  local card = { reads = 0, selections = 0, preview = 0, saved = "1200x800",
                 size = "1", speed = "4" }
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
      "video.debug.overlay=OFF\nvideo.glow=OFF\nvtw.cpu=65C02\n" ..
      "vtw.speed=" .. card.speed .. "\nvtw.enabled=ON\nvtw.turbo.enabled=OFF\n"
  end

  local function Status()
    local ready = state == 2
    local text = ready and not card.gs_only and Snapshot() or ""
    local speed, slots, valid = 0xFF, 0, 0
    if ready and card.gs then
      text = "video.resolution=1200x800\nvtw.enabled=ON\nvtw.iigs.local_ram=8\n" ..
             "vtw.iigs.speed=" .. card.gs_speed .. "\nvtw.iigs.video_mirror=" .. card.mirror .. "\n"
      speed, slots, valid = 6, 0xD6, 1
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
                               card.gs_only and "F1.4.0dev78" or "F1.4.0dev79",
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
      local edit = ""
      for i = 6,len+1 do edit = edit .. string.char(mem:read_u8(buf+i)) end
      if edit == "video.size_multiplier=2" then
        card.size = "2"
      elseif edit == "vtw.speed=5" then
        card.speed = "5"
      elseif card.gs and edit == "vtw.iigs.speed=4" then
        card.gs_speed = "4"
      elseif card.gs and edit == "vtw.iigs.video_mirror=OFF" then
        card.mirror = "OFF"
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
    card.gs, card.gs_speed, card.mirror = true, "3", "ON"
    desktop.InvokePath(path)
    apple2.TabKey()
    a2dtest.WaitForSystemTask()
    test.Snap("Appletini IIgs status")
    local text = a2dtest.OCRFrontWindowContent()
    test.ExpectMatch(text, "33 MHz", "running speed")
    test.ExpectMatch(text, "Your Card slots", "slot mask")
    for i = 1,3 do
      apple2.TabKey()
      a2dtest.WaitForSystemTask()
    end
    test.Snap("Appletini IIgs speed settings")
    text = a2dtest.OCRFrontWindowContent()
    test.ExpectMatch(text, "7 MHz", "saved speed")
    test.ExpectMatch(text, "8 MB", "local RAM")
    for i = 1,2 do -- Acceleration and Card RAM must stay read-only
      apple2.Type("+")
      a2dtest.WaitForSystemTask()
      apple2.DownArrowKey()
      a2dtest.WaitForSystemTask()
    end
    apple2.Type("+")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.gs_speed, "4", "set the IIgs speed")
    apple2.DownArrowKey()
    a2dtest.WaitForSystemTask()
    apple2.Type("-")
    a2dtest.WaitForSystemTask()
    test.ExpectEquals(card.mirror, "OFF", "disable video mirroring")
    apple2.EscapeKey()
    a2dtest.WaitForSystemTask()
    card.tap:remove()
    a2dtest.ExpectNotHanging()
end)

print("PASS Appletini")
