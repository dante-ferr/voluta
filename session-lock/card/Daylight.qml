import QtQuick

// Leaving the tunnel, drawn over the desktop as progress goes from 0 to 1: its
// arched mouth comes closer out of the darkness, the desktop's own lights bloom,
// then the eyes adjust and it settles. Without `tunnel` only the bloom shows.
Item {
    id: daylight

    property real progress: 0
    property bool tunnel: true
    property color base: "#101014"
    // Picture of this screen's desktop; without one there is no bloom.
    property url snapshot: ""
    // Quick to dazzle, held while the opening widens, gone by three quarters.
    readonly property real glare: progress < 0.1 ? smooth(progress / 0.1)
                                                 : 1 - smooth((progress - 0.25) / 0.5)
    // Half-width of the mouth: a one-pixel point that grows ever faster, like
    // walking towards it, until its blurred edge is past every corner.
    readonly property real passedMouth: Math.max(width, height) * 1.4
    readonly property real mouth: 0.5 + passedMouth * Math.pow(Math.min(1, progress / 0.8), 2.6)

    function smooth(t) { const v = Math.max(0, Math.min(1, t)); return v * v * (3 - 2 * v); }

    Bloom {
        anchors.fill: parent
        snapshot: daylight.snapshot
        strength: daylight.glare
    }

    ShaderEffect {
        anchors.fill: parent
        visible: daylight.tunnel && daylight.progress < 0.8
        property color base: daylight.base
        property size size: Qt.size(width, height)
        property real radius: daylight.mouth
        // The blur grows with the mouth, as a near edge would.
        property real softness: Math.max(0.5, daylight.mouth * 0.22)
        fragmentShader: "shaders/tunnel.frag.qsb"
    }
}
