import QtQuick

// A secondary display: one palette-graded painting inside a gilt double rule.
// The painting follows the screen's shape. Shared by the greeter and the lock.
Item {
    id: pane

    property url landscape: ""
    property url portrait: ""
    property color base: "#101014"
    property color ink: "#f0e6da"
    property color accent: "#b08a5a"

    // Loads the painting before the first frame, for the unlock overlay.
    property bool immediate: false

    readonly property bool tall: height > width
    readonly property real u: Math.min(width, height) / 1080

    function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha); }

    Rectangle {
        anchors.fill: parent
        color: pane.base
    }

    Image {
        anchors.fill: parent
        source: pane.tall ? pane.portrait : pane.landscape
        fillMode: Image.PreserveAspectCrop
        asynchronous: !pane.immediate
        cache: false
        smooth: true
    }

    // A shallow shade on every side seats the painting in its frame.
    component Shade: Rectangle {
        property bool across: false
        property bool reverse: false
        gradient: Gradient {
            orientation: across ? Gradient.Horizontal : Gradient.Vertical
            GradientStop { position: 0; color: pane.tint(pane.base, reverse ? 0 : 0.85) }
            GradientStop { position: 1; color: pane.tint(pane.base, reverse ? 0.85 : 0) }
        }
    }
    Shade { width: parent.width; height: 170 * pane.u }
    Shade { width: parent.width; height: 170 * pane.u; anchors.bottom: parent.bottom; reverse: true }
    Shade { height: parent.height; width: 170 * pane.u; across: true }
    Shade { height: parent.height; width: 170 * pane.u; anchors.right: parent.right; across: true; reverse: true }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 26 * pane.u
        color: "transparent"
        border.width: Math.max(1, 2 * pane.u)
        border.color: pane.tint(pane.accent, 0.9)
    }
    Rectangle {
        id: inner
        anchors.fill: parent
        anchors.margins: 36 * pane.u
        color: "transparent"
        border.width: 1
        border.color: pane.tint(pane.ink, 0.45)
    }

    // Corner lozenges.
    Repeater {
        model: 4
        Rectangle {
            required property int index
            width: 22 * pane.u
            height: width
            x: (index % 2 === 0 ? 31 * pane.u : pane.width - 31 * pane.u) - width / 2
            y: (index < 2 ? 31 * pane.u : pane.height - 31 * pane.u) - height / 2
            rotation: 45
            antialiasing: true
            color: pane.base
            border.width: Math.max(1, 1.5 * pane.u)
            border.color: pane.accent
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * 0.35
                height: width
                color: pane.ink
            }
        }
    }
}
