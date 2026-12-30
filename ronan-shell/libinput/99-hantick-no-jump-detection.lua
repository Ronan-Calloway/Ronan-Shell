-- Work around libinput false-positive "Touch jump detected and discarded"
-- warnings on the Hantick 0911:5288 (HTIX5288) touchpad.
-- niri loads plugins from $XDG_CONFIG_HOME/libinput/plugins.

libinput:register({1})

local function is_hantick_touchpad(device)
    local info = device:info()
    if not info or info.vid ~= 0x0911 or info.pid ~= 0x5288 then
        return false
    end
    local usages = device:usages()
    return usages and usages[evdev.ABS_MT_POSITION_X] == true
end

libinput:connect("new-evdev-device", function(device)
    if not is_hantick_touchpad(device) then
        return
    end
    device:disable_feature("touchpad-jump-detection")
    libinput:log_info("disabled touchpad-jump-detection for " ..
                      (device:name() or "Hantick 0911:5288"))
end)
