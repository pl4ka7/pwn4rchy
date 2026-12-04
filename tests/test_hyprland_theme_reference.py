"""Compare Pwn4rchy border roles with Omarchy's own generated template."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
OMARCHY = Path('/usr/share/omarchy')


@unittest.skipUnless(shutil.which('lua') and (OMARCHY / 'bin/omarchy-theme-set-templates').is_file(),
                     'installed Omarchy template generator and Lua are required')
class HyprlandThemeReferenceTests(unittest.TestCase):
    def test_missing_color_helper_uses_valid_brand_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, HOME=directory, OMARCHY_PATH=str(Path(directory) / 'missing'))
            lua = '''
hl = { config = function(value)
  assert(value.general.col.active_border == "#ff3b5c")
  assert(value.general.col.inactive_border == "rgba(595959aa)")
end, env = function() end }
dofile(arg[1])
'''
            subprocess.run(['lua', '-', str(ROOT / 'desktop/theme/hyprland.lua')], input=lua,
                           env=env, check=True, capture_output=True, text=True)

    def test_native_border_roles_for_standard_and_personal_palette(self):
        original = (ROOT / 'desktop/theme/colors.toml').read_text()
        cases = (
            original,
            original.replace('accent = "#ff3b5c"', 'accent = "#4a98d9"'),
            original + '\nhyprland_active_border = "red blue 45deg"\n'
                       'hyprland_inactive_border = "rgba(11223344) rgba(55667788) -30deg"\n',
        )
        for palette in cases:
            with self.subTest(palette=palette[-100:]), tempfile.TemporaryDirectory() as directory:
                home = Path(directory)
                current = home / '.local/state/omarchy/current'
                for directory_name in ('theme', 'next-theme'):
                    folder = current / directory_name
                    folder.mkdir(parents=True)
                    (folder / 'colors.toml').write_text(palette)
                env = dict(os.environ, HOME=str(home), OMARCHY_PATH=str(OMARCHY),
                           XDG_STATE_HOME=str(home / '.local/state'),
                           PATH=str(OMARCHY / 'bin') + ':' + os.environ.get('PATH', '/usr/bin'))
                subprocess.run([str(OMARCHY / 'bin/omarchy-theme-set-templates')], env=env,
                               check=True, capture_output=True, text=True)
                native = current / 'next-theme/hyprland.lua'
                lua = '''
local expected
hl = { config = function(value) expected = value end, env = function() end }
dofile(arg[1])
local function equal(a, b)
  if type(a) ~= type(b) then return false end
  if type(a) ~= "table" then return a == b end
  for key, value in pairs(a) do if not equal(value, b[key]) then return false end end
  for key in pairs(b) do if a[key] == nil then return false end end
  return true
end
hl.config = function(value) assert(equal(value, expected), "border differs from Omarchy template") end
dofile(arg[2])
'''
                subprocess.run(['lua', '-', str(native), str(ROOT / 'desktop/theme/hyprland.lua')],
                               input=lua, env=env, check=True, capture_output=True, text=True)


if __name__ == '__main__':
    unittest.main()
