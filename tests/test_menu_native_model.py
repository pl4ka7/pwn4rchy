"""Exercise the installed Omarchy menu merge when its reference is available."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import desktop

MODEL = Path('/usr/share/omarchy/shell/plugins/menu/MenuModel.js')
DEFAULT = Path('/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc')
NODE = Path('/usr/bin/node')


@unittest.skipUnless(NODE.is_file() and MODEL.is_file() and DEFAULT.is_file(),
                     'requires installed Omarchy menu reference and system Node.js')
class NativeMenuModelTests(unittest.TestCase):
    def test_native_actions_and_icons_survive_pwn_overlay(self):
        js = r'''
const fs = require('fs');
const model = require(process.argv[1]);
const stock = model.parseMenuJsonc(fs.readFileSync(process.argv[2], 'utf8'));
const custom = model.parseMenuJsonc(fs.readFileSync(0, 'utf8'));
const original = model.mergeMenuSources(stock, []).items;
const result = model.mergeMenuSources(stock, custom).items;
process.stdout.write(JSON.stringify({about: result.about, manual: result['learn.omarchy'],
  originalAbout: original.about, originalManual: original['learn.omarchy'],
  pwnAbout: result['pwn4rchy.about']}));
'''
        result = subprocess.run([str(NODE), '-e', js, str(MODEL), str(DEFAULT)],
                                input=desktop.merge_menu('{\n}\n'), text=True,
                                capture_output=True, check=True)
        rows = json.loads(result.stdout)
        self.assertEqual(rows['about']['kind'], 'action')
        self.assertEqual(rows['about']['action'], rows['originalAbout']['action'])
        self.assertEqual(rows['about']['icon'], rows['originalAbout']['icon'])
        self.assertEqual(rows['manual']['kind'], 'action')
        self.assertEqual(rows['manual']['action'], rows['originalManual']['action'])
        self.assertEqual(rows['manual']['icon'], rows['originalManual']['icon'])
        self.assertEqual(rows['pwnAbout']['action'], 'omarchy-launch-about')


if __name__ == '__main__':
    unittest.main()
