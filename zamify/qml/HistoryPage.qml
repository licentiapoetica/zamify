import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    id: page

    required property var backend

    signal entryChosen(int index)

    title: "History"

    actions: [
        Kirigami.Action {
            text: "Clear History…"
            icon.name: "edit-clear-history"
            enabled: list.count > 0
            onTriggered: clearDialog.open()
        }
    ]

    Kirigami.PromptDialog {
        id: clearDialog

        title: "Clear history?"
        subtitle: "This removes all identified songs from the list."
        standardButtons: Kirigami.Dialog.Cancel
        customFooterActions: [
            Kirigami.Action {
                text: "Clear History"
                icon.name: "edit-clear-history"
                onTriggered: {
                    page.backend.clearHistory();
                    clearDialog.close();
                }
            }
        ]
    }

    ListView {
        id: list

        model: page.backend.history

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: list.count === 0
            icon.name: "view-history"
            text: "No songs yet"
            explanation: "Songs you identify appear here."
        }

        delegate: QQC2.ItemDelegate {
            id: entry

            required property int index
            required property var modelData

            width: ListView.view.width
            text: modelData.title
            onClicked: page.entryChosen(index)

            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing

                Image {
                    Layout.preferredWidth: Kirigami.Units.iconSizes.large
                    Layout.preferredHeight: Kirigami.Units.iconSizes.large
                    source: entry.modelData.cover ?? ""
                    sourceSize: Qt.size(128, 128)
                    asynchronous: true
                    fillMode: Image.PreserveAspectCrop
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0

                    QQC2.Label {
                        Layout.fillWidth: true
                        text: entry.modelData.title
                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                    }
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: entry.modelData.artist
                        textFormat: Text.PlainText
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        elide: Text.ElideRight
                    }
                }

                QQC2.Label {
                    text: new Date(entry.modelData.time).toLocaleString(Qt.locale(), Locale.ShortFormat)
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                }

                QQC2.ToolButton {
                    icon.name: "edit-delete-remove"
                    text: "Remove from history"
                    display: QQC2.AbstractButton.IconOnly
                    onClicked: page.backend.removeEntry(entry.index)

                    QQC2.ToolTip.text: text
                    QQC2.ToolTip.visible: hovered
                    QQC2.ToolTip.delay: Kirigami.Units.toolTipDelay
                }
            }
        }
    }
}
