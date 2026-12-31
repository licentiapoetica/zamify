import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Page {
    id: page

    required property var backend
    readonly property bool found: backend.state === "found"
    readonly property var track: backend.track

    signal historyRequested

    title: "Zamify"

    actions: [
        Kirigami.Action {
            text: "History"
            icon.name: "view-history"
            shortcut: "Ctrl+H"
            onTriggered: page.historyRequested()
        }
    ]

    ColumnLayout {
        anchors.fill: parent
        spacing: Kirigami.Units.largeSpacing

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Kirigami.Units.smallSpacing

            Repeater {
                model: [
                    { source: "system", label: "Desktop Audio", icon: "audio-speakers-symbolic" },
                    { source: "mic", label: "Microphone", icon: "audio-input-microphone-symbolic" }
                ]

                QQC2.ToolButton {
                    required property var modelData

                    text: modelData.label
                    icon.name: modelData.icon
                    checkable: true
                    autoExclusive: true
                    checked: page.backend.source === modelData.source
                    onClicked: page.backend.setSource(modelData.source)
                }
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ListenButton {
                anchors.centerIn: parent
                visible: !page.found
                focus: true
                listening: page.backend.state === "listening"
                level: page.backend.level
                onClicked: page.backend.toggle()
            }

            Kirigami.ShadowedImage {
                id: cover

                anchors.centerIn: parent
                width: Math.min(parent.width, parent.height, Kirigami.Units.gridUnit * 18)
                height: width
                visible: page.found
                radius: Kirigami.Units.cornerRadius
                color: Kirigami.Theme.alternateBackgroundColor
                source: page.track.cover ?? ""
                fillMode: Image.PreserveAspectCrop
                shadow.size: Kirigami.Units.gridUnit
                shadow.color: Qt.rgba(0, 0, 0, 0.35)
                shadow.yOffset: 2

                Kirigami.Icon {
                    anchors.centerIn: parent
                    width: Kirigami.Units.iconSizes.huge
                    height: width
                    visible: cover.status !== Image.Ready
                    source: "media-album-cover"
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            Kirigami.Heading {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
                textFormat: Text.PlainText
                text: {
                    switch (page.backend.state) {
                    case "listening": return "Listening…";
                    case "found": return page.track.title;
                    case "notfound": return "Song not identified";
                    case "error": return "Something went wrong";
                    default: return "What's playing?";
                    }
                }
            }

            QQC2.Label {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                textFormat: Text.PlainText
                text: {
                    switch (page.backend.state) {
                    case "listening": return "This takes 4 to 12 seconds.";
                    case "found": return page.track.artist;
                    case "idle": return "Press the button to identify a song.";
                    default: return page.backend.message;
                    }
                }
            }

            QQC2.Label {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: Kirigami.Theme.disabledTextColor
                visible: page.found && text.length > 0
                text: [page.track.album, page.track.year, page.track.genre].filter(Boolean).join(" · ")
            }
        }

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            visible: page.found

            QQC2.Button {
                text: "YouTube"
                onClicked: page.backend.openUrl(page.track.youtubeUrl)
            }
            QQC2.Button {
                text: "Spotify"
                onClicked: page.backend.openSpotify(page.track.spotifyUrl)
            }
            QQC2.Button {
                text: "Shazam"
                visible: Boolean(page.track.shazamUrl)
                onClicked: page.backend.openUrl(page.track.shazamUrl)
            }
            QQC2.Button {
                icon.name: "edit-copy"
                text: "Copy artist and title"
                display: QQC2.AbstractButton.IconOnly
                onClicked: {
                    page.backend.copy(page.track.artist + " – " + page.track.title);
                    applicationWindow().showPassiveNotification("Copied", "short");
                }

                QQC2.ToolTip.text: text
                QQC2.ToolTip.visible: hovered
                QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
            }
        }

        QQC2.Button {
            Layout.alignment: Qt.AlignHCenter
            Layout.bottomMargin: Kirigami.Units.largeSpacing
            visible: page.found
            highlighted: true
            icon.name: "media-record-symbolic"
            text: "Identify Another Song"
            onClicked: page.backend.listen()
        }
    }
}
