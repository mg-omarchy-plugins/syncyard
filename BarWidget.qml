import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model

// Whether a local model runs, and in its panel which one. Syncyard's backend is
// asked; only when there is none does look.py look for a model server itself.
Panel {
  id: root
  moduleName: "mg.syncyard"
  ipcTarget: "mg.syncyard"

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  readonly property string address: Model.address(setting("address", "http://127.0.0.1:9930"))
  readonly property string programs: String(setting("programs", "llama-server, llama, basalt-inference, basalt, serve.server, tts-server, sd-server"))
  readonly property string folder: decodeURIComponent(String(Qt.resolvedUrl(".")).replace(/^file:\/\//, ""))

  property var view: Model.nothing()
  readonly property string name: view.title || strings.t("unnamed")
  readonly property bool idle: view.state === "off"
  // Through text, so the buttons are only rebuilt when they differ.
  readonly property string buttonsJson: JSON.stringify(Model.buttons(view))
  readonly property var buttons: JSON.parse(buttonsJson)

  // Looks in a row that the backend didn't answer.
  property int misses: 0
  // The look that is under way.
  property var looking: null
  // The address changed while look.py was running, so what it finds is too late.
  property bool moved: false
  property bool stopping: false
  property var stop: null
  property string trouble: ""
  property int cursor: -1
  property real now: Date.now() / 1000

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  // done(status, text) is called once; the status is 0 without an answer.
  function ask(method, path, done) {
    var request = new XMLHttpRequest()
    var finished = false
    function finish(status, text) {
      if (finished) return
      finished = true
      done(status, text)
    }
    request.onreadystatechange = function() {
      if (request.readyState === XMLHttpRequest.DONE) finish(request.status, request.responseText)
    }
    request.open(method, address + path)
    if (method === "POST") request.setRequestHeader("X-Syncyard", "1")
    request.send(method === "POST" ? "{}" : undefined)
    return {
      cancel: function() { finish(0, ""); request.abort() },
      drop: function() { finished = true; request.abort() }
    }
  }

  // The GPU is only asked about while the panel is open: asking keeps it awake.
  function look() {
    if (looking || finder.running) return
    next.stop()
    patience.restart()
    looking = ask("GET", "/api/state" + (opened ? "" : "?gpu=no"), function(status, text) {
      looking = null
      patience.stop()
      var found = status === 200 ? Model.readState(text) : null
      if (found) {
        misses = 0
        show(found)
      } else if (!Model.gone(view, ++misses)) {
        again(1000)
      } else {
        finder.command = ["python3", "-B", folder + "look.py", programs].concat(opened ? ["--gpu"] : [])
        finder.running = true
      }
    })
  }

  function finish() {
    var said = finder.ended ? found.text : ""
    finder.ended = false
    if (moved) {
      moved = false
      look()
    } else {
      show(Model.readLook(said))
    }
  }

  function show(latest) {
    view = latest
    now = Date.now() / 1000
    again(Model.pause(latest, opened))
  }

  function again(ms) {
    next.interval = ms
    next.restart()
  }

  // Unloads the model, or dismisses the one that failed. Syncyard itself
  // refuses to stop a server that isn't its own.
  function stopModel() {
    if (stopping) return
    stopping = true
    trouble = ""
    stop = ask("POST", "/api/stop", function(status, text) {
      stopping = false
      if (status !== 200) trouble = Model.failure(text) || strings.t("silent")
      look()
    })
  }

  function press(what) {
    if (what === "open") {
      Quickshell.execDetached([folder + "open"])
      close()
    } else {
      stopModel()
    }
  }

  // 131,072 in English, 131.072 in German.
  function grouped(value) {
    return Number(value).toLocaleString(Qt.locale(Commons.I18n.formatLocale), "f", 0)
  }

  function elapsed() {
    var time = Model.elapsed(now - view.since, view.state === "loading")
    return time.values.reduce(function(text, value) { return text.arg(Commons.I18n.formatNumber(value)) }, strings.t("elapsed." + time.key))
  }

  onOpenedChanged: {
    cursor = -1
    trouble = ""
    look()
  }
  onButtonsJsonChanged: cursor = -1
  onAddressChanged: {
    if (looking) looking.drop()
    looking = null
    misses = 0
    view = Model.nothing()
    moved = finder.running
    look()
  }
  Component.onCompleted: look()

  Timer { id: next; onTriggered: root.look() }

  Timer {
    id: patience
    interval: 3000
    onTriggered: if (root.looking) root.looking.cancel()
  }

  // Unloading a large model takes a while, but not this long.
  Timer {
    interval: 120000
    running: root.stopping
    onTriggered: root.stop.cancel()
  }

  // The next look waits for this one, so it always has to end: also when
  // python3 can't be started, which has no exit, or when the GPU's driver hangs.
  Process {
    id: finder
    property bool ended: false
    stdout: StdioCollector { id: found; waitForEnd: true }
    onExited: ended = true
    onRunningChanged: if (!running) Qt.callLater(root.finish)
  }

  Timer {
    interval: 5000
    running: finder.running
    onTriggered: finder.signal(9)
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    // Syncyard's two arrows, in a circle that is filled while a model is there.
    text: root.idle ? "\u{F0FE2}" : "\u{F0FE1}"
    active: root.view.state === "failed"
    tooltipText: root.idle ? strings.t("none") : strings.t("tip." + root.view.state).arg(root.name)
    onPressed: root.toggle()

    opacity: root.view.state === "loading" ? pulse.value : 1
    QtObject {
      id: pulse
      property real value: 1
      property SequentialAnimation beat: SequentialAnimation {
        running: root.view.state === "loading" && Style.duration(100) > 0
        loops: Animation.Infinite
        onStopped: pulse.value = 1
        NumberAnimation { target: pulse; property: "value"; to: 0.4; duration: Style.duration(700); easing.type: Easing.InOutSine }
        NumberAnimation { target: pulse; property: "value"; to: 1; duration: Style.duration(700); easing.type: Easing.InOutSine }
      }
    }
  }

  component Row: Item {
    property string label
    property string value
    visible: value !== ""
    width: parent.width
    implicitHeight: valueText.implicitHeight

    Text {
      id: labelText
      textFormat: Text.PlainText
      text: parent.label
      color: Qt.darker(root.barForeground, 1.4)
      font.family: root.bar.fontFamily
      font.pixelSize: Style.font.body
    }

    Text {
      id: valueText
      textFormat: Text.PlainText
      anchors.left: labelText.right
      anchors.leftMargin: Style.space(16)
      anchors.right: parent.right
      horizontalAlignment: Text.AlignRight
      text: parent.value
      elide: Text.ElideRight
      color: root.barForeground
      font.family: root.bar.fontFamily
      font.pixelSize: Style.font.body
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: panel.loadedContent
    contentWidth: panel.fittedContentWidth(Style.space(360))
    contentHeight: panel.fittedContentHeight(panel.loadedContentHeight)

    content: PanelKeyCatcher {
      anchors.fill: parent
      implicitHeight: column.implicitHeight
      onMoveRequested: function(dx, dy) {
        var last = root.buttons.length - 1
        root.cursor = root.cursor < 0 ? (last < 0 ? -1 : 0) : Math.max(0, Math.min(last, root.cursor + dx + dy))
      }
      onActivateRequested: if (root.cursor >= 0) root.press(root.buttons[root.cursor])
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      Column {
        id: column
        width: parent.width
        spacing: Style.space(10)

        PanelHero {
          width: parent.width
          title: root.idle ? strings.t("none") : root.name
          meta: root.idle ? "" : strings.t("state." + root.view.state)
          foreground: root.barForeground
          fontFamily: root.bar.fontFamily
          iconComponent: Text {
            textFormat: Text.PlainText
            text: button.text
            color: root.view.state === "failed" ? Commons.Color.urgent : root.barForeground
            font.family: root.bar.fontFamily
            font.pixelSize: Style.font.display
          }
        }

        PanelSeparator {
          visible: !root.idle
          foreground: root.barForeground
        }

        Text {
          visible: root.view.line !== ""
          width: parent.width
          textFormat: Text.PlainText
          text: root.view.line
          wrapMode: Text.Wrap
          maximumLineCount: 4
          elide: Text.ElideRight
          color: root.barForeground
          font.family: root.bar.fontFamily
          font.pixelSize: Style.font.body
        }

        Column {
          visible: !root.idle && root.view.state !== "failed"
          width: parent.width
          spacing: Style.space(6)

          Row {
            readonly property bool ours: root.view.state !== "outside"
            label: ours ? strings.t("row.runtime") : strings.t("row.program")
            value: ours ? root.view.runtime : strings.t("value.program").arg(root.view.port).arg(root.view.runtime)
          }
          Row { label: strings.t("row.version"); value: root.view.version }
          Row {
            label: strings.t("row.context")
            value: root.view.context > 0 ? strings.t("value.context").arg(root.grouped(root.view.context)) : ""
          }
          Row {
            label: strings.t("row.memory")
            value: root.view.total > 0 ? strings.t("value.memory")
              .arg(Commons.I18n.formatNumber(Model.gigabytes(root.view.used), 1)).arg(Commons.I18n.formatNumber(Model.gigabytes(root.view.total), 1)) : ""
          }
          Row {
            label: root.view.state === "loading" ? strings.t("row.loading") : strings.t("row.running")
            value: root.view.since > 0 ? root.elapsed() : ""
          }
        }

        Text {
          visible: root.trouble !== ""
          width: parent.width
          textFormat: Text.PlainText
          text: root.trouble
          wrapMode: Text.Wrap
          color: Commons.Color.urgent
          font.family: root.bar.fontFamily
          font.pixelSize: Style.font.body
        }

        Flow {
          visible: root.buttons.length > 0
          width: parent.width
          spacing: Style.spacing.controlGap

          Repeater {
            model: root.buttons

            Button {
              required property string modelData
              required property int index
              text: modelData !== "open" && root.stopping ? strings.t("unloading") : strings.t("button." + modelData)
              enabled: modelData === "open" || !root.stopping
              bordered: true
              hasCursor: root.cursor === index
              foreground: root.barForeground
              fontFamily: root.bar.fontFamily
              onClicked: root.press(modelData)
            }
          }
        }
      }
    }
  }
}
