"""Check readability of actual terminal palette tokens on the theme background."""
from pathlib import Path
import hashlib
import tomllib
import tempfile
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "omarchy"))
import desktop
import transaction

ROOT = Path(__file__).resolve().parents[1]


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(first, second):
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


class ThemeContrastTests(unittest.TestCase):
    def test_about_logo_uses_brand_foreground(self):
        # Omarchy 4.5.0-3 fastfetch uses ANSI green for its About wordmark.
        theme = tomllib.loads((ROOT / 'desktop/theme/colors.toml').read_text())
        self.assertEqual(theme['green'].lower(), theme['foreground'].lower())

    def test_theme_does_not_supply_keyboard_rgb_color(self):
        # Omarchy 4.5.0-3 preserves a supplied keyboard.rgb and its native
        # supported-keyboard backends ignore an empty, invalid color value.
        self.assertEqual((ROOT / 'desktop/theme/keyboard.rgb').read_text().strip(), '')

    def test_terminal_ansi_text_on_background(self):
        # The stock Omarchy kitty template maps these tokens to ANSI colors.
        theme = tomllib.loads((ROOT / 'desktop/theme/colors.toml').read_text())
        tokens = ('foreground', 'muted', 'red', 'green', 'yellow', 'blue', 'magenta',
                  'cyan', 'bright_red', 'bright_green', 'bright_yellow', 'bright_blue',
                  'bright_magenta', 'bright_cyan', 'bright_foreground')
        for token in tokens:
            with self.subTest(token=token):
                self.assertGreaterEqual(contrast(theme[token], theme['background']), 4.5)

    def test_managed_theme_updates_and_preserves_custom_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target, baseline = root / 'source', root / 'theme', root / 'baseline'
            source.write_bytes(b'version-1')
            with patch.object(transaction, 'STATE', root / 'state'):
                first = transaction.FilePlan()
                desktop.add_managed_theme_asset(first, source, target, baseline)
                first.apply()
                source.write_bytes(b'version-2')
                upgrade = transaction.FilePlan()
                desktop.add_managed_theme_asset(upgrade, source, target, baseline)
                upgrade.apply()
                self.assertEqual(target.read_bytes(), b'version-2')
                self.assertEqual(baseline.read_bytes(), b'version-2')
                transaction.rollback()
                self.assertEqual(target.read_bytes(), b'version-1')
                self.assertEqual(baseline.read_bytes(), b'version-1')
                target.write_bytes(b'user-custom')
                preserved = transaction.FilePlan()
                desktop.add_managed_theme_asset(preserved, source, target, baseline)
                self.assertEqual(len(preserved.changes), 0)
                self.assertEqual(target.read_bytes(), b'user-custom')

    def test_untracked_preexisting_theme_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target, baseline = root / 'source', root / 'theme', root / 'baseline'
            source.write_bytes(b'new-version')
            target.write_bytes(b'unknown-preexisting-version')
            plan = transaction.FilePlan()
            desktop.add_managed_theme_asset(plan, source, target, baseline)
            self.assertFalse(plan.changes)
            self.assertFalse(baseline.exists())

    def test_stock_branding_is_replaced_and_custom_branding_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target, baseline, stock = (root / name for name in ('source', 'target', 'baseline', 'stock'))
            source.write_bytes(b'pwn-logo')
            stock.write_bytes(b'omarchy-default')
            target.write_bytes(stock.read_bytes())
            with patch.object(transaction, 'STATE', root / 'state'):
                plan = transaction.FilePlan()
                desktop.add_managed_branding_asset(plan, source, target, baseline, stock)
                plan.apply()
                self.assertEqual(target.read_bytes(), b'pwn-logo')
                transaction.rollback()
                self.assertEqual(target.read_bytes(), b'omarchy-default')
                target.write_bytes(b'personal-logo')
                plan = transaction.FilePlan()
                desktop.add_managed_branding_asset(plan, source, target, baseline, stock)
                self.assertFalse(plan.changes)
                self.assertEqual(target.read_bytes(), b'personal-logo')

    def test_exact_legacy_asset_migrates_but_modified_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target, baseline = root / 'source', root / 'target', root / 'baseline'
            legacy = b'old-shipped-content'
            legacy_hash = hashlib.sha256(legacy).hexdigest()
            source.write_bytes(b'new-logo')
            target.write_bytes(legacy)
            with patch.object(transaction, 'STATE', root / 'state'):
                plan = transaction.FilePlan()
                desktop.add_managed_theme_asset(plan, source, target, baseline, legacy_hash=legacy_hash)
                plan.apply()
                self.assertEqual(target.read_bytes(), b'new-logo')
                transaction.rollback()
                self.assertEqual(target.read_bytes(), legacy)
                target.write_bytes(legacy + b' user edit')
                plan = transaction.FilePlan()
                desktop.add_managed_theme_asset(plan, source, target, baseline, legacy_hash=legacy_hash)
                self.assertFalse(plan.changes)
                self.assertEqual(target.read_bytes(), legacy + b' user edit')

    def test_app_grid_labels_and_placeholder_on_opaque_card(self):
        # Omarchy 4.5.0-3 AppGrid.qml uses the menu roles. The header uses
        # foreground at 6% over the card, then placeholder text at 58%.
        menu = tomllib.loads((ROOT / 'desktop/theme/shell.toml').read_text())['menu']
        self.assertEqual(menu['background-alpha'], 1.0)
        self.assertEqual(menu['selected-background-alpha'], 1.0)

        def blend(foreground, background, alpha):
            channels = (round(int(foreground[i:i + 2], 16) * alpha +
                              int(background[i:i + 2], 16) * (1 - alpha))
                        for i in (1, 3, 5))
            return '#' + ''.join(f'{channel:02x}' for channel in channels)

        background, text = menu['background'], menu['text']
        header = blend(text, background, 0.06)
        cases = ((text, background), (menu['selected-text'], menu['selected-background']),
                 (blend(text, header, 0.58), header),
                 (blend(text, background, 0.7), background))
        for foreground, surface in cases:
            with self.subTest(foreground=foreground, surface=surface):
                self.assertGreaterEqual(contrast(foreground, surface), 4.5)

    def test_selected_menu_text_on_selection_background(self):
        theme = tomllib.loads((ROOT / 'desktop/theme/shell.toml').read_text())
        self.assertGreaterEqual(contrast(theme['menu']['selected-text'],
                                         theme['menu']['selected-background']), 4.5)


if __name__ == '__main__':
    unittest.main()
