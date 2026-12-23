"""Flash a colored border in the Anki reviewer showing which button was pressed."""

from anki.cards import Card
from aqt import gui_hooks, mw
from aqt.deckbrowser import DeckBrowser
from aqt.overview import Overview
from aqt.qt import (
    QAction,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QSlider,
    Qt,
    qconnect,
)
from aqt.reviewer import Reviewer
from aqt.webview import WebContent

COLORS = {
    1: "#ff0000",  # Again
    2: "#ff9900",  # Hard
    3: "#00ee00",  # Good
    4: "#0099ff",  # Easy
}

# Read from disk once, when Anki starts. The sliders keep it up to date.
config = mw.addonManager.getConfig(__name__)

# The element is added next to #qa, not inside it, because Anki replaces the
# contents of #qa every time it shows a question or an answer.
OVERLAY = """
<style>
#answer-flash {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  opacity: 0;
  pointer-events: none;
  z-index: 9999;
}
</style>
<div id="answer-flash"></div>
<script>
(() => {
  let animation = null;
  window.answerFlash = (color, duration, blur, spread, opacity) => {
    const el = document.getElementById("answer-flash");
    if (animation) animation.cancel();
    // inset, x-offset, y-offset, blur-radius, spread-radius, color
    el.style.boxShadow = `inset 0 0 ${blur}vh ${spread}vh ${color}`;

    animation = el.animate(
      [{ opacity: opacity }, { opacity: 0 }],
      { duration: duration, easing: "ease-in" }
    );
  };
})();
</script>
"""


# Flash


def add_overlay(web_content: WebContent, context: object) -> None:
    # These three screens share the main window's web view. Reviews only need
    # Reviewer; the other two let the settings window show a preview there.
    if isinstance(context, (Reviewer, DeckBrowser, Overview)):
        web_content.body += OVERLAY


def play_flash(ease: int) -> None:
    color = COLORS[ease]
    duration = config["duration_ms"]
    blur = config["blur_radius"]
    spread = config["spread_radius"]
    opacity = config["opacity"] / 100
    # The check avoids an error on pages without the overlay.
    mw.web.eval(
        f"if (window.answerFlash) answerFlash('{color}', {duration}, {blur}, {spread},{opacity});"
    )


def on_answer(reviewer: Reviewer, card: Card, ease: int) -> None:
    play_flash(ease)


# Settings window


def add_slider(
    form: QFormLayout, name: str, key: str, minimum: int, maximum: int, unit: str, step=1
) -> None:
    """Add a row with a slider that controls config[key]."""
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(minimum, maximum)
    slider.setValue(config[key])
    slider.setMinimumWidth(250)
    # While dragging, only sliderMoved fires. valueChanged waits for the release.
    slider.setTracking(False)
    slider.setSingleStep(step)

    label = QLabel(f"{config[key]}{unit}")
    label.setMinimumWidth(60)

    def preview(new_value: int) -> None:
        config[key] = new_value
        label.setText(f"{new_value}{unit}")
        play_flash(3)  # Good

    def save(new_value: int) -> None:
        preview(new_value)
        mw.addonManager.writeConfig(__name__, config)

    qconnect(slider.sliderMoved, preview)
    qconnect(slider.valueChanged, save)

    row = QHBoxLayout()
    row.addWidget(slider)
    row.addWidget(label)
    form.addRow(name, row)


def open_settings() -> None:
    dialog = QDialog(mw)
    dialog.setWindowTitle("Visual Feedback Settings")
    form = QFormLayout(dialog)

    add_slider(form, "Duration", "duration_ms", 10, 2000, " ms",5)
    add_slider(form, "Blur radius", "blur_radius", 0, 50, " vh")
    add_slider(form, "Spread radius", "spread_radius", 0, 20, " vh")
    add_slider(form, "Opacity", "opacity", 0, 100, " %")

    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    qconnect(buttons.rejected, dialog.reject)
    form.addRow(buttons)

    dialog.exec()


# Setup, run once when Anki starts

gui_hooks.webview_will_set_content.append(add_overlay)
gui_hooks.reviewer_did_answer_card.append(on_answer)

action = QAction("Visual Feedback Settings", mw)
qconnect(action.triggered, open_settings)
mw.form.menuTools.addAction(action)

# Make the Config button in Tools > Add-ons open the same window.
mw.addonManager.setConfigAction(__name__, open_settings)
