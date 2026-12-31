"""Qt file-dialog filter for boards the engine can load."""

BOARD_FILTER = (
    "Boards (*.kicad_pcb *.xml *.cvg *.ipc2581 *.zip *.tgz *.tar *.tar.gz *.PcbDoc *.pcb);;"
    "KiCad (*.kicad_pcb);;"
    "IPC-2581 (*.xml *.cvg *.ipc2581);;"
    "ODB++ archive (*.zip *.tgz *.tar *.tar.gz);;"
    "Altium/Xpedition native (*.PcbDoc *.pcb);;"
    "All files (*.*)"
)
