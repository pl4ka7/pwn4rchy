-- Resolve the native template's palette roles from the staged theme. A fixed
-- border would silently override a user's preserved colors.toml customization.
local home = os.getenv("HOME")
local omarchy = os.getenv("OMARCHY_PATH") or "/usr/share/omarchy"
local colors = {}
local function shell_quote(value)
  return "'" .. value:gsub("'", "'\\''") .. "'"
end
if home then
  local file = home .. "/.local/state/omarchy/current/theme/colors.toml"
  local command = shell_quote(omarchy .. "/bin/omarchy-theme-color") .. " --file " .. shell_quote(file) .. " --all 2>/dev/null"
  local output = io.popen(command)
  if output then
    for line in output:lines() do
      local key, value = line:match("^([%w_%-]+)\t(.*)$")
      if key then colors[key] = value end
    end
    output:close()
  end
end
-- A missing color helper must not leave the window border set to the literal
-- word "accent" on an unsupported or temporarily incomplete installation.
colors.accent = colors.accent or "#ff3b5c"

local function gradient(key, fallback)
  local spec = colors[key] or colors[fallback] or fallback
  local stops, angle = {}, nil
  for part in spec:gmatch("%S+") do
    local degrees = part:match("^(-?%d+%.?%d*)deg$")
    if degrees then angle = tonumber(degrees) else table.insert(stops, colors[part] or part) end
  end
  if #stops == 0 then return spec end
  if #stops == 1 then return stops[1] end
  return { colors = stops, angle = angle }
end

local active = gradient("hyprland_active_border", "accent")
local inactive = gradient("hyprland_inactive_border", "rgba(595959aa)")
hl.config({
  general = { col = { active_border = active, inactive_border = inactive } },
  group = { col = { border_active = active, border_inactive = inactive } },
})

-- Omarchy launches ttfx by name. Insert only our screensaver adapter, leaving
-- every other executable and the Omarchy command directory in their order.
if home then
  local adapter = (os.getenv("XDG_DATA_HOME") or (home .. "/.local/share")) .. "/pwn4rchy/screensaver"
  local bins, seen = {omarchy .. "/bin", adapter}, {}
  seen[bins[1]], seen[adapter] = true, true
  for entry in (os.getenv("PATH") or "/usr/local/bin:/usr/bin"):gmatch("[^:]+") do
    if not seen[entry] then table.insert(bins, entry); seen[entry] = true end
  end
  hl.env("PATH", table.concat(bins, ":"))
end
