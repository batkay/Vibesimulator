"""Which canvas tool is armed: navigate, crop, port, measure, PDN clicks."""

from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QGroupBox, QHBoxLayout, QVBoxLayout


class ToolsMixin:
    """Which canvas tool is armed: navigate, crop, port, measure, PDN clicks."""

    def _group(self, title: str, body) -> QGroupBox:
        box = QGroupBox(title)
        if isinstance(body, QVBoxLayout) or isinstance(body, QFormLayout) or isinstance(body, QHBoxLayout):
            box.setLayout(body)
        else:
            layout = QVBoxLayout(box)
            layout.addLayout(body)
        return box

    def _set_tool(self, tool: str) -> None:
        self._two_click = None
        self._part_anchor = None
        self._terminal_anchor = None
        self.view.set_tool(tool)
        self.view.set_two_click(False)
        self._select_tool(tool)
        if tool == "port":
            self._two_click = ("armed",)
            self.view.set_two_click(True)
        messages = {
            "navigate": "Click a port or a measurement, then Delete removes it. Click copper to highlight its net.",
            "crop": "Drag a rectangle on the board. The margin is added around it.",
            "port": "Click the signal copper. The port is placed on that click. Then click the reference for that port.",
            "vrm": "Click the power pad, then the ground pad. Voltage is the number on this page, including margin.",
            "load": "Click the power pad, then the ground pad. Current is the number on this page.",
            "part": "Click a pad to place the RLC. A two-pad footprint spans both pads.",
            "measure": "Click two points. Each line stays. On a trace, the length follows the copper. A pour is only the straight distance. Delete removes the selected line.",
        }
        text = messages.get(tool, "Drag with the right button to pan. Scroll to zoom toward the cursor.")
        if tool != "navigate":
            text += " Escape returns to pan. A point already down is cleared first."
        self.statusBar().showMessage(text)

    def _gesture_open(self) -> bool:
        """True while a second click, or a crop drag, would finish something already started."""
        if self._terminal_anchor is not None or self._part_anchor is not None:
            return True
        view = self.view
        if view._dragging or view._rubber is not None or view._port_anchor is not None or view._measure_anchor is not None:
            return True
        return isinstance(self._two_click, tuple) and len(self._two_click) == 3

    def _cancel_gesture(self) -> None:
        """Drop the half-placed port, source, or crop. The tool stays armed."""
        self._terminal_anchor = None
        self._part_anchor = None
        keep_two_click = self.view._tool == "port" and (self.view._two_click_mode or self._two_click is not None)
        if self._two_click is not None:
            self._two_click = ("armed",)
        self.view.cancel_gesture()
        self.view.set_two_click(keep_two_click)

    def _on_escape(self) -> None:
        if self._gesture_open():
            self._cancel_gesture()
            self.statusBar().showMessage("Stopped that placement. Escape again returns to pan.")
            return
        if self.view._tool != "navigate":
            self._set_tool("navigate")

    def _select_tool(self, tool: str) -> None:
        button = getattr(self, "_tool_buttons", {}).get(tool)
        if button is not None:
            button.setChecked(True)
        order = ("navigate", "port", "vrm", "load", "part", "crop")
        stack = getattr(self, "_place_stack", None)
        if stack is None:
            return
        if tool in order:
            stack.setCurrentIndex(order.index(tool))
        elif tool == "measure":
            stack.setCurrentIndex(0)

    def _arm_two_click(self) -> None:
        self._set_tool("port")
        self.view.set_two_click(True)
        self._two_click = ("armed",)
        self.statusBar().showMessage(
            "Click the signal net. The port is placed on that click. "
            "Then click the reference net. Escape clears this point. Escape again returns to pan."
        )
