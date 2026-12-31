"""The main window, one file per feature. ``app.py`` combines these mixins into ``MainWindow``.

- ``panes.py``: Splitter panes: results on the left, board in the middle, layers on the right.
- ``commands.py``: Keyboard shortcuts and the File actions the shelf turns into buttons.
- ``solver_log.py``: The Solver log dock: solver lines, board notes, placement failures.
- ``tools.py``: Which canvas tool is armed: navigate, crop, port, measure, PDN clicks.
- ``unsaved.py``: Saved / Unsaved state, the title star, and the close prompt.
- ``project_open.py``: Open a board, an ODB++ folder, or a project, and show its saved results.
- ``project_save.py``: Save, Save as, a new project folder, and Update board.
- ``project_sync.py``: Copy the project into the widgets, and the widgets back into the project.
- ``region.py``: Layers, nets, reference, crop rectangle, margin, Port nets, and Auto crop.
- ``stackup.py``: The stackup table on the Board tab.
- ``ports.py``: Lumped ports: the two-click tool, Port every pad, the list, and port R.
- ``selection.py``: Clicking a placed component on the canvas, and Delete.
- ``pairs.py``: Differential pairs. Adding one does not rerun the solver.
- ``run_settings.py``: Every number and dropdown on the Run tab and in the S parameters / PDN windows.
- ``measure.py``: The measure tool and the TDR probe marker on the board.
- ``mesh_preview.py``: Preview mesh on the GUI thread, and the cell-count gate.
- ``pdn_fields.py``: VRM, load, and part lists and their value fields.
- ``pdn_clicks.py``: Placing a VRM, a load, or a part: power click, then ground click.
- ``pdn_run.py``: The PDN run: DC sheet solve on a thread, then the optional openEMS field run.
- ``s_run.py``: S parameters: build the job in the solver Python (prepare_worker) before openEMS starts.
- ``solver_run.py``: The openEMS worker process: its output lines, finish, and Cancel.
- ``export.py``: Touchstone, CSV, and PDN CSV export.
- ``numbers.py``: Reading numbers back out of text fields and spin boxes.
- ``pdn_thread.py``: DC drop and AC sweep off the GUI thread. It does not start openEMS.
- ``project_paths.py``: Where a project file and the ``.sim`` runs live.
- ``solver_dialog.py``: Settings → Solver Python: the interpreter that runs openEMS, and the cell-count gates.
- ``solver_process.py``: The solver interpreter: QSettings, its environment, and its exit codes.
"""
