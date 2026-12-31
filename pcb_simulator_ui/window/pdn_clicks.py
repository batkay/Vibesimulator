"""Placing a VRM, a load, or a part: power click, then ground click."""

from __future__ import annotations

from pcb_simulator.project import PdnPartRecord, PdnTerminalRecord
from .numbers import blank_zero


def _pad_where(footprint: str, pad: str, x: float, y: float) -> str:
    if footprint and pad:
        return f"{footprint}.{pad}"
    if footprint:
        return footprint
    return f"{x:.2f}, {y:.2f} mm"


def _same_pad(first, second) -> bool:
    return first.footprint == second.footprint and first.name == second.name and first.center == second.center


def _next_part_name(parts, r_ohm, l_nh, c_nf) -> str:
    prefix = "C" if c_nf else "L" if l_nh and not r_ohm else "R"
    used = {part.name for part in parts}
    number = 1
    while f"{prefix}{number}" in used:
        number += 1
    return f"{prefix}{number}"


class PdnClicksMixin:
    """Placing a VRM, a load, or a part: power click, then ground click."""

    def _click_supply(self, kind: str, x: float, y: float, layer: str, net: str, footprint: str = "", pad: str = "") -> None:
        """First click is power. Second click is ground, the same way a two-click port picks both ends."""
        if self.board is None:
            return
        anchor = self._terminal_anchor
        if anchor is not None and anchor.get("kind") != kind:
            anchor = None
            self._terminal_anchor = None
            self.view.set_two_click(False)
        if anchor is None:
            self._arm_supply(kind, x, y, layer, net, footprint, pad)
            return
        if footprint and footprint == anchor["footprint"] and pad and pad == anchor["pad"]:
            self._placement_failed("Click the ground pad, not the same pad.")
            return
        if not footprint and abs(x - anchor["x"]) < 0.05 and abs(y - anchor["y"]) < 0.05:
            self._placement_failed("Click the ground, not the same point.")
            return
        if not net:
            self._placement_failed("Click the ground on copper.")
            return
        ref = self._return_locked()
        if ref and net != ref:
            self._placement_failed(f"That is {net}. Ground has to be {ref}.")
            return
        if not ref:
            self.project.reference_net = net
        self._terminal_anchor = None
        self.view.set_two_click(False)
        if kind == "vrm":
            self._commit_vrm(anchor, x, y, layer, footprint, pad)
        else:
            self._commit_load(anchor, x, y, layer, footprint, pad)

    def _arm_supply(self, kind: str, x: float, y: float, layer: str, net: str, footprint: str, pad: str) -> None:
        ref = self._return_locked()
        if ref and net == ref:
            self._placement_failed(f"That is {ref}. Click the power pad first, then the ground.")
            return
        if not net:
            self._placement_failed("Click the power pad first.")
            return
        self._terminal_anchor = {
            "kind": kind,
            "x": x,
            "y": y,
            "layer": layer,
            "net": net,
            "footprint": footprint,
            "pad": pad,
        }
        self.view.begin_span_preview(x, y)
        where = _pad_where(footprint, pad, x, y)
        if kind == "vrm":
            self.statusBar().showMessage(
                f"Power at {where} on {net}. Click the ground pad. Voltage is {self.vrm_v.value():g} V. Escape stops this."
            )
        else:
            self.statusBar().showMessage(
                f"Power at {where} on {net}. Click the ground pad. Current is {self.load_i.value():g} A. Escape stops this."
            )
        if net in [self.power_net.itemText(i) for i in range(self.power_net.count())] and not self.power_net.currentText():
            self.power_net.setCurrentText(net)
            self.project.power_net = net

    def _commit_vrm(self, power: dict, gx: float, gy: float, g_layer: str, g_footprint: str, g_pad: str) -> None:
        self.project.vrm = PdnTerminalRecord(
            name="VRM",
            x=power["x"],
            y=power["y"],
            net=power["net"],
            layer=power["layer"],
            footprint=power["footprint"],
            pad=power["pad"],
            volts=float(self.vrm_v.value()),
            amps=0.0,
            r_ohm=float(self.vrm_r.value()),
            l_nh=float(self.vrm_l.value()),
            gx=gx,
            gy=gy,
            g_layer=g_layer,
            g_footprint=g_footprint,
            g_pad=g_pad,
        )
        self._refresh_pdn_lists()
        ground = _pad_where(g_footprint, g_pad, gx, gy)
        self.statusBar().showMessage(
            f"VRM from {_pad_where(power['footprint'], power['pad'], power['x'], power['y'])} to {ground} at {self.vrm_v.value():g} V."
        )

    def _commit_load(self, power: dict, gx: float, gy: float, g_layer: str, g_footprint: str, g_pad: str) -> None:
        self.project.loads = [
            item
            for item in self.project.loads
            if not (power["footprint"] and item.footprint == power["footprint"] and item.pad == power["pad"])
        ]
        used = {item.name for item in self.project.loads}
        number = 1
        while f"I{number}" in used:
            number += 1
        self.project.loads.append(
            PdnTerminalRecord(
                name=f"I{number}",
                x=power["x"],
                y=power["y"],
                net=power["net"],
                layer=power["layer"],
                footprint=power["footprint"],
                pad=power["pad"],
                volts=0.0,
                amps=float(self.load_i.value()),
                gx=gx,
                gy=gy,
                g_layer=g_layer,
                g_footprint=g_footprint,
                g_pad=g_pad,
            )
        )
        self._refresh_pdn_lists()
        self.load_list.setCurrentRow(len(self.project.loads) - 1)
        ground = _pad_where(g_footprint, g_pad, gx, gy)
        self.statusBar().showMessage(
            f"Load I{number} from {_pad_where(power['footprint'], power['pad'], power['x'], power['y'])} to {ground}, {self.load_i.value():g} A."
        )

    def _place_part_from_pad(self, pad) -> None:
        if self.board is None:
            return
        mates = [item for item in self.board.pads if item.footprint and item.footprint == pad.footprint]
        if len(mates) == 2:
            self.view.set_two_click(False)
            self._part_anchor = None
            self._commit_part(mates[0], mates[1])
            return
        if self._part_anchor is None or _same_pad(self._part_anchor, pad):
            self._part_anchor = pad
            self.view.begin_span_preview(float(pad.center[0]), float(pad.center[1]))
            self.statusBar().showMessage(f"First pad {pad.footprint}.{pad.name}. Click the other pad.")
            return
        first = self._part_anchor
        self._part_anchor = None
        self.view.set_two_click(False)
        self._commit_part(first, pad)

    def _commit_part(self, first, second) -> None:
        r_ohm = blank_zero(self.part_r.value())
        l_nh = blank_zero(self.part_l.value())
        c_nf = blank_zero(self.part_c.value())
        name = self.part_name.text().strip() or _next_part_name(self.project.parts, r_ohm, l_nh, c_nf)
        self.project.parts = [item for item in self.project.parts if item.name != name]
        self.project.parts.append(
            PdnPartRecord(
                name=name,
                ax=float(first.center[0]),
                ay=float(first.center[1]),
                net_a=first.net,
                bx=float(second.center[0]),
                by=float(second.center[1]),
                net_b=second.net,
                layer_a=first.layers[0] if first.layers else "",
                layer_b=second.layers[0] if second.layers else "",
                footprint=first.footprint if first.footprint and first.footprint == second.footprint else "",
                r_ohm=r_ohm,
                l_nh=l_nh,
                c_nf=c_nf,
            )
        )
        self._refresh_pdn_lists()
        self.statusBar().showMessage(f"Placed {name}. It does not change the copper, and the S-parameter run ignores it.")
