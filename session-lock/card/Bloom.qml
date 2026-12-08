import QtQuick
import QtQuick.Effects

// Bloom taken from a snapshot of the desktop: its lights flare in their own
// colors. Adds light only. Rebuild the .qsb files with
// `qsb --qt6 -o NAME.frag.qsb NAME.frag`.
Item {
    id: bloom

    property url snapshot: ""
    property real strength: 0
    property real threshold: 0.28

    readonly property size small: Qt.size(Math.max(1, Math.round(width / 4)), Math.max(1, Math.round(height / 4)))

    visible: desktop.status === Image.Ready && strength > 0

    Image {
        id: desktop
        width: bloom.small.width
        height: bloom.small.height
        source: bloom.snapshot
        // Loaded before the overlay's first frame; never cached.
        asynchronous: false
        cache: false
        mipmap: true
        visible: false
    }

    ShaderEffect {
        id: highlights
        width: bloom.small.width
        height: bloom.small.height
        property var source: desktop
        property real threshold: bloom.threshold
        fragmentShader: "shaders/highlights.frag.qsb"
    }
    ShaderEffectSource {
        id: core
        sourceItem: highlights
        textureSize: bloom.small
        hideSource: true
    }

    ShaderEffectSource {
        id: raw
        sourceItem: desktop
        textureSize: bloom.small
    }

    component Spread: MultiEffect {
        width: bloom.small.width
        height: bloom.small.height
        source: core
        autoPaddingEnabled: false
        blurEnabled: true
        blur: 1.0
    }
    Spread { id: near; blurMax: 24 }
    // The multiplier carries the spill far beyond each light.
    Spread { id: far; blurMax: 64; blurMultiplier: 1.5 }
    ShaderEffectSource { id: halo; sourceItem: near; textureSize: bloom.small; hideSource: true }
    ShaderEffectSource { id: spill; sourceItem: far; textureSize: bloom.small; hideSource: true }

    ShaderEffect {
        anchors.fill: parent
        property var core: core
        property var halo: halo
        property var spill: spill
        property var desktop: raw
        property real strength: bloom.strength
        fragmentShader: "shaders/bloom.frag.qsb"
    }
}
