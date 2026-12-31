"""Top shelf: File, Place, Components, View, Board, Run, and Settings. One panel height pushes the board down.

| File | What it owns |
| --- | --- |
| `assemble.py` | `assemble_shelf`: the shelf, the splitter with results, board, and layer list, and the log dock |
| `ribbon.py` | `_Shelf`, the tab row and one panel. Clicking the open tab hides the panel |
| `sizing.py` | Height of a page at a width, used by the ribbon and the run dialogs |
| `layout_helpers.py` | Shared builders: labeled fields, button rows, lists, spin boxes, and the dialogs |
| `pdn_fields.py` | VRM, load, part, and PDN run editors created on the window |
| `file_tab.py` | File tab |
| `place_tab.py` | Place tab: the tool row and the port, VRM, load, and part pages |
| `components.py` | Components tab: the ports, pairs, VRM, load, and part windows |
| `view_tab.py` | View tab: Layers, Recenter, Measure, Nets |
| `board_tab.py` | Board tab: Stackup |
| `run_tab.py` | Run tab: crop region, run buttons, and the settings both runs share |
| `s_dialog.py` | S parameters… window |
| `pdn_dialog.py` | PDN… window |
| `settings_tab.py` | Settings tab: solver Python |
"""

from .assemble import assemble_shelf
from .layout_helpers import _show_dialog

__all__ = ["assemble_shelf", "_show_dialog"]
