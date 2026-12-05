"""Response settings for the companion."""

from typing import Any

from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QVBoxLayout, QWidget,
)


class CompanionPreferenceControls(QWidget):
    """Edit local thinking preferences."""

    def __init__(self, response: dict | None = None) -> None:
        super().__init__()
        self._build(response or {})

    def _build(self, response: dict[str, Any]) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(self._response_group(response))

    def _response_group(self, values: dict[str, Any]) -> QGroupBox:
        group = QGroupBox("Responses")
        layout = QVBoxLayout(group)
        self.effort = QComboBox()
        for label in ("Off", "Low", "Medium", "High"):
            self.effort.addItem(label, label.lower())
        selected = str(values.get("reasoning_effort", "medium")).lower()
        if values.get("thinking_enabled") is False:
            selected = "off"
        index = self.effort.findData(selected)
        self.effort.setCurrentIndex(index if index >= 0 else 2)
        form = QFormLayout()
        form.addRow("Reasoning effort", self.effort)
        layout.addLayout(form)
        return group

    def response_settings(self) -> dict[str, object]:
        effort = str(self.effort.currentData() or "medium")
        return {
            "thinking_enabled": effort != "off",
            "reasoning_effort": effort,
        }


__all__ = ["CompanionPreferenceControls"]
