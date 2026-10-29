-- Native title bars with controls, guarded to this tested compositor build.
-- If an update changes the build, retain the original Lua/group-bar fallback.
local source = debug.getinfo(1, "S").source:sub(2)
local base = source:match("^(.*[/])")
local function quote(value) return "'" .. value:gsub("'", "'\\''") .. "'" end
local build = dofile(base .. "hyprbars-build.lua")
local plugin_path = base .. "hyprbars.so"
local signature = os.getenv("HYPRLAND_INSTANCE_SIGNATURE") or ""
local disabled = io.open(base .. "buttons-disabled", "r")
local compatible = signature:sub(1, 40) == build.commit and hl.version() == build.version
local blob = io.open(plugin_path, "rb")
local can_load = compatible and not disabled and blob ~= nil
if disabled then disabled:close() end
if blob then blob:close() end
if can_load then hl.plugin.load(plugin_path) end
if not can_load or not hl.plugin.hyprbars then
  dofile(base .. "titlebars-fallback.lua")
  -- Handles a live switch back from button bars without losing grab strips.
  for _, window in ipairs(hl.get_windows()) do
    for _, tag in ipairs(window.tags or {}) do
      if tag == "macmode-titlebar" then macmode_titlebars.ensure(window.address); break end
    end
  end
  return
end

local titlebars = {}
macmode_titlebars = titlebars
local TAG, OWNED = "macmode-titlebar", "macmode-titlebar-owned"
local function has_tag(window, wanted)
  for _, tag in ipairs(window.tags or {}) do if tag == wanted then return true end end
  return false
end
local function tag(window, value)
  hl.dispatch(hl.dsp.window.tag({ window = window, tag = value }))
end
function titlebars.ensure(address)
  local window = hl.get_window("address:" .. address)
  if not window or not window.mapped then return end
  -- Migrate only the solo groups made by the previous title-strip implementation.
  if has_tag(window, OWNED) and window.group and window.group.size == 1 then
    hl.dispatch(hl.dsp.group.toggle({ window = window }))
  end
  tag(window, "-" .. OWNED)
  tag(window, "+" .. TAG)
end
function titlebars.remove(address)
  local window = hl.get_window("address:" .. address)
  if not window then return end
  tag(window, "-" .. TAG)
  tag(window, "-" .. OWNED)
end
local function palette()
  local colors = { background="101114", foreground="d6d8de", accent="b5bdc9", muted="666c77", red="bb7c85", green="93a18c", yellow="b9ab88" }
  local file = io.open((os.getenv("XDG_STATE_HOME") or (os.getenv("HOME") .. "/.local/state")) .. "/omarchy/current/theme/colors.toml", "r")
  if file then
    for line in file:lines() do
      local key, value = line:match('^%s*([%w_]+)%s*=%s*"#(%x%x%x%x%x%x)"')
      if key and colors[key] then colors[key] = value end
    end
    file:close()
  end
  return colors
end
function titlebars.apply_theme()
  local colors = palette()
  hl.config({ plugin = { hyprbars = {
    enabled=true, bar_height=56, bar_padding=7, bar_button_padding=5,
    bar_buttons_alignment="right", bar_text_align="center", bar_text_size=14,
    bar_color="rgba("..colors.background.."ee)",
    col={text="rgb("..colors.foreground..")"},
    inactive_button_color="rgb("..colors.muted..")",
    bar_blur=false, bar_part_of_window=true, icon_on_hover=false,
  } } })
end
-- Plugin effects exist only after its first successful load/reload.
hl.window_rule({name="macmode-titlebars-hidden-default",match={class=".*"},["hyprbars:no_bar"]=true})
hl.window_rule({name="macmode-titlebars-floating-cards",match={tag=TAG},["hyprbars:no_bar"]=false,rounding=0})
titlebars.apply_theme()
local colors = palette()
for _, button in ipairs({ {"×", "close", colors.red}, {"□", "maximize", colors.green}, {"−", "minimize", colors.yellow} }) do
  hl.plugin.hyprbars.add_button({
    bg_color="rgb("..button[3]..")", fg_color="rgb("..colors.background..")",
    size=28, icon=button[1],
    action="python3 "..quote(base.."controller.py").." "..button[2].." {window_address}",
  })
end
hl.on("config.reloaded", titlebars.apply_theme)
for _, window in ipairs(hl.get_windows()) do
  if has_tag(window, TAG) then titlebars.ensure(window.address) end
end
