import QtQuick

// The doorway's darkness closing over the screen at the end of the zoom.
Rectangle {
    property real departure: 0
    opacity: Math.max(0, Math.min(1, (departure - 0.55) / 0.4))
    visible: opacity > 0
}
