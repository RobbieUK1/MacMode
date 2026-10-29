-- Native decorations for floating cards. No binary compositor plugin.
local titlebars = {}
macmode_titlebars = titlebars
local TAG = "macmode-titlebar"
local OWNED = "macmode-titlebar-owned"
local dragging = false

local function has_tag(window, wanted)
  for _, tag in ipairs(window.tags or {}) do
    if tag == wanted then return true end
  end
  return false
end

local function tag(window, value)
  hl.dispatch(hl.dsp.window.tag({ window = window, tag = value }))
end

local function lock_active(window)
  if window and window.group and window.group.size == 1 and has_tag(window, OWNED)
      and window == hl.get_active_window() and not window.group.locked then
    hl.dispatch(hl.dsp.group.lock_active({ action = "on" }))
  end
end

function titlebars.ensure(address)
  local window = hl.get_window("address:" .. address)
  if not window or not window.mapped then return end
  if not window.group then
    hl.dispatch(hl.dsp.group.toggle({ window = window }))
    if window.group then tag(window, "+" .. OWNED) end
  end
  if window.group then
    tag(window, "+" .. TAG)
    lock_active(window)
  end
end

function titlebars.remove(address)
  local window = hl.get_window("address:" .. address)
  if not window then return end
  if has_tag(window, OWNED) and window.group and window.group.size == 1 then
    hl.dispatch(hl.dsp.group.toggle({ window = window }))
  end
  tag(window, "-" .. TAG)
  tag(window, "-" .. OWNED)
end

function titlebars.apply_theme()
  local colors = { background = "101114", foreground = "d6d8de", accent = "b5bdc9", muted = "666c77" }
  local path = (os.getenv("XDG_STATE_HOME") or (os.getenv("HOME") .. "/.local/state")) .. "/omarchy/current/theme/colors.toml"
  local file = io.open(path, "r")
  if file then
    for line in file:lines() do
      local key, value = line:match('^%s*([%w_]+)%s*=%s*"#(%x%x%x%x%x%x)"')
      if key and colors[key] then colors[key] = value end
    end
    file:close()
  end
  hl.config({ group = {
    col = {
      border_active = "rgb(" .. colors.accent .. ")",
      border_inactive = "rgba(" .. colors.muted .. "99)",
      border_locked_active = "rgb(" .. colors.accent .. ")",
      border_locked_inactive = "rgba(" .. colors.muted .. "99)",
    },
    groupbar = {
    enabled = true, disable_when_only = false, render_titles = true,
    height = 56, indicator_height = 0, indicator_gap = 0,
    gaps_in = 0, gaps_out = 0, keep_upper_gap = false,
    gradients = true, gradient_rounding = 4, blur = true,
    text_color = "rgb(" .. colors.foreground .. ")",
    text_color_inactive = "rgb(" .. colors.foreground .. ")",
    text_color_locked_active = "rgb(" .. colors.foreground .. ")",
    text_color_locked_inactive = "rgb(" .. colors.foreground .. ")",
    col = {
      active = "rgba(" .. colors.background .. "dd)",
      inactive = "rgba(" .. colors.background .. "bb)",
      locked_active = "rgba(" .. colors.background .. "dd)",
      locked_inactive = "rgba(" .. colors.background .. "bb)",
    },
  } } })
end

titlebars.apply_theme()
hl.on("window.active", lock_active)
hl.on("config.reloaded", titlebars.apply_theme)

-- Ordinary application clicks remain unconsumed. Start a native move only
-- when the pointer is over an attached card title strip, outside its content.
hl.bind("mouse:272", function()
  if dragging then
    dragging = false
    hl.dispatch(hl.dsp.window.drag())
    return
  end
  local window = hl.get_active_window()
  if not window or not window.floating or window.fullscreen >= 2
      or not window.group or not has_tag(window, TAG) then return end
  local cursor = hl.get_cursor_pos()
  local at, size = window.at, window.size
  if cursor.x < at.x or cursor.x >= at.x + size.x
      or cursor.y < at.y - 60 or cursor.y >= at.y then return end
  -- Do not start a background-window move through the dock, launcher or bar.
  for _, layer in ipairs(hl.get_layers()) do
    if layer.mapped and layer.layer >= 2 and cursor.x >= layer.x and cursor.x < layer.x + layer.w
        and cursor.y >= layer.y and cursor.y < layer.y + layer.h then return end
  end
  lock_active(window)
  dragging = true
  hl.dispatch(hl.dsp.window.drag())
end, { mouse = true, non_consuming = true, description = "Drag floating card by title bar" })
