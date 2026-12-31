import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root

    required property var backend

    title: "Zamify"
    width: Kirigami.Units.gridUnit * 22
    height: Kirigami.Units.gridUnit * 34
    minimumWidth: Kirigami.Units.gridUnit * 18
    minimumHeight: Kirigami.Units.gridUnit * 28
    visible: true

    // One page at a time, also in wide windows.
    pageStack.defaultColumnWidth: width
    pageStack.initialPage: listenPage

    Component {
        id: listenPage

        ListenPage {
            backend: root.backend
            onHistoryRequested: root.pageStack.push(historyPage)
        }
    }

    Component {
        id: historyPage

        HistoryPage {
            backend: root.backend
            onEntryChosen: index => {
                root.backend.showEntry(index);
                root.pageStack.pop();
            }
        }
    }
}
