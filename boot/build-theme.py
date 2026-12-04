#!/usr/bin/env python3
"""Build the Pwn4rchy splash from the installed Omarchy Plymouth theme."""

import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path("/usr/share/omarchy/default/plymouth")
TARGET = "/usr/share/plymouth/themes/pwn4rchy"
FRAMES = 20


def replace_once(source, original, replacement):
    if source.count(original) != 1:
        raise ValueError(f"Tema Omarchy incompatibile. Frammento atteso: {original}")
    return source.replace(original, replacement)


def build_script():
    source = (SOURCE / "omarchy.script").read_text()
    source = replace_once(source, "Window.SetBackgroundTopColor(0.101, 0.105, 0.149);",
                          "Window.SetBackgroundTopColor(0.063, 0.063, 0.078);")
    source = replace_once(source, "Window.SetBackgroundBottomColor(0.101, 0.105, 0.149);",
                          "Window.SetBackgroundBottomColor(0.063, 0.063, 0.078);")
    source = replace_once(source, "logo.sprite.SetOpacity(1);", f'''logo.sprite.SetOpacity(1);

global.reveal_tick = 0;
global.reveal_frame = 0;
global.reveal_interrupted = 0;

if (Plymouth.GetMode() == "boot") {{
  for (i = 1; i < {FRAMES}; i++) {{
    logo.reveal[i] = Image("reveal-" + i + ".png");
  }}
  logo.sprite.SetOpacity(0);
}} else {{
  global.reveal_frame = {FRAMES};
}}

fun refresh_reveal() {{
  if (global.reveal_frame >= {FRAMES}) return;
  global.reveal_tick++;
  frame = Math.Int(global.reveal_tick / 4);
  if (frame <= global.reveal_frame) return;
  global.reveal_frame = frame;
  if (frame < {FRAMES}) logo.sprite.SetImage(logo.reveal[frame]);
  else logo.sprite.SetImage(logo.image);
  logo.sprite.SetOpacity(1);
}}

fun complete_reveal_for_password() {{
  if (global.reveal_frame < {FRAMES}) {{
    global.reveal_interrupted = 1;
    global.reveal_frame = {FRAMES};
    logo.sprite.SetImage(logo.image);
    logo.sprite.SetOpacity(1);
  }}
}}
''')
    source = replace_once(source, "fun refresh_callback() {", "fun refresh_callback() {\n  refresh_reveal();")
    source = replace_once(source, "fun display_password_callback(prompt, bullets) {",
                          "fun display_password_callback(prompt, bullets) {\n  complete_reveal_for_password();")
    source = replace_once(source, "  hide_password_dialog();", '''  hide_password_dialog();
  if (global.reveal_interrupted == 1) {
    global.reveal_interrupted = 0;
    global.reveal_tick = 0;
    global.reveal_frame = 0;
    logo.sprite.SetOpacity(0);
  }''')
    return source


def build_assets(output):
    # Keep Omarchy's native shapes and alpha masks while applying Pwn4rchy's
    # red, ivory and selection colors to the lock and progress controls.
    colors = {"bullet.png": "#ff3b5c", "entry.png": "#ff3b5c",
              "lock.png": "#e8e3da", "progress_bar.png": "#ff3b5c",
              "progress_box.png": "#3a2028"}
    for name, color in colors.items():
        png_format = "PNG64:" if name == "entry.png" else "PNG32:"
        subprocess.run(["magick", SOURCE / name, "-channel", "RGB", "-fill", color,
                        "-colorize", "100", "+channel", png_format + str(output / name)], check=True)
    logo = output / "logo.png"
    subprocess.run(
        ["magick", "-background", "none", ROOT / "wordmark.svg",
         "-trim", "+repage", "-resize", "800x", "PNG32:" + str(logo)],
        check=True,
    )
    width, height = map(int, subprocess.check_output(
        ["magick", "identify", "-format", "%w %h", logo], text=True
    ).split())
    for frame in range(1, FRAMES):
        # Keep a fixed PNG canvas, so the logo stays centered as it reveals.
        portion = round(width * (1 - (1 - frame / FRAMES) ** 2))
        subprocess.run(
            ["magick", logo, "-crop", f"{portion}x{height}+0+0", "+repage",
             "-background", "none", "-gravity", "NorthWest", "-extent", f"{width}x{height}",
             "PNG32:" + str(output / f"reveal-{frame}.png")],
            check=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Nuova directory di output, per esempio boot/pwn4rchy")
    output = parser.parse_args().destination.resolve()
    if output.exists():
        parser.error(f"La directory esiste già: {output}")
    script = build_script()
    config = (SOURCE / "omarchy.plymouth").read_text()
    config = replace_once(config, "Name=Omarchy", "Name=Pwn4rchy")
    config = replace_once(config, "Description=Omarchy splash screen.", "Description=Pwn4rchy animated splash screen.")
    config = replace_once(config, "ImageDir=/usr/share/plymouth/themes/omarchy", f"ImageDir={TARGET}")
    config = replace_once(config, "ScriptFile=/usr/share/plymouth/themes/omarchy/omarchy.script",
                          f"ScriptFile={TARGET}/pwn4rchy.script")
    config = replace_once(config, "ConsoleLogBackgroundColor=0x1a1b26", "ConsoleLogBackgroundColor=0x101014")
    with tempfile.TemporaryDirectory(prefix=".pwn4rchy-", dir=output.parent) as work:
        stage = Path(work) / "theme"
        stage.mkdir()
        build_assets(stage)
        (stage / "pwn4rchy.plymouth").write_text(config)
        (stage / "pwn4rchy.script").write_text(script)
        stage.rename(output)
    print(output)


if __name__ == "__main__":
    main()
