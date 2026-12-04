import QtQuick
import Quickshell
import qs.Ui

BarWidget {
  id: root
  moduleName: "pwn4rchy.menu"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰒃"
    onPressed: Quickshell.execDetached(["omarchy", "menu", "toggle", "pwn4rchy"])
  }
}
