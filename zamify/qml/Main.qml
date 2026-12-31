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
    pageStack.initialPage: ListenPage {
        backend: root.backend
        onHistoryRequested: root.pageStack.push(historyPage.createObject(root.pageStack))
    }

    // Qt warns about pages created without a visual parent, which is what
    // Kirigami does when given a Component. So the history page is created
    // here, and destroyed once it has left the stack.
    Connections {
        target: root.pageStack

        function onPageRemoved(page) {
            if (page !== root.pageStack.initialPage)
                page.destroy();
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
