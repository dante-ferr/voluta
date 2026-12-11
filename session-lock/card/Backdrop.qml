import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

// Full-screen ground shared by the greeter and the lock: the current
// wallpaper, blurred and veiled in the palette background. The edges carry no
// ornament; the scene stays in its circle around the centre.
Item {
    id: backdrop

    property url source: ""
    property color base: "#101014"
    property color accent: "#b08a5a"

    readonly property bool ready: source.toString() === "" || wall.status === Image.Ready || wall.status === Image.Error

    function tint(color, alpha) { return Qt.rgba(color.r, color.g, color.b, alpha); }

    Rectangle {
        anchors.fill: parent
        color: backdrop.base
    }

    Image {
        id: wall
        anchors.fill: parent
        source: backdrop.source
        fillMode: Image.PreserveAspectCrop
        // Decode off the render thread at screen size; the plain base shows first.
        asynchronous: true
        cache: false
        sourceSize: Qt.size(Math.max(1, backdrop.width), Math.max(1, backdrop.height))
        visible: false
    }
    MultiEffect {
        anchors.fill: wall
        source: wall
        visible: wall.status === Image.Ready
        autoPaddingEnabled: false
        blurEnabled: true
        blurMax: 64
        blur: 0.9
        brightness: -0.12
        saturation: -0.2
    }

    // Veil: lighter at the top, heavier where the form sits.
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: backdrop.tint(backdrop.base, 0.32) }
            GradientStop { position: 0.6; color: backdrop.tint(backdrop.base, 0.48) }
            GradientStop { position: 1.0; color: backdrop.tint(backdrop.base, 0.78) }
        }
    }

    // Vignette.
    Shape {
        anchors.fill: parent
        ShapePath {
            strokeWidth: -1
            fillGradient: RadialGradient {
                centerX: backdrop.width / 2
                centerY: backdrop.height / 2
                centerRadius: Math.max(backdrop.width, backdrop.height) * 0.72
                focalX: centerX
                focalY: centerY
                GradientStop { position: 0.35; color: backdrop.tint(backdrop.base, 0) }
                GradientStop { position: 1.0; color: backdrop.tint(backdrop.base, 0.85) }
            }
            startX: 0; startY: 0
            PathLine { x: backdrop.width; y: 0 }
            PathLine { x: backdrop.width; y: backdrop.height }
            PathLine { x: 0; y: backdrop.height }
            PathLine { x: 0; y: 0 }
        }
    }
}
