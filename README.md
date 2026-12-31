# PCB simulator

Desktop app for a cropped region of a board. It imports the copper, attaches lumped ports, and runs openEMS. Results are S parameters, Z parameters, and a single-ended TDR. A separate PDN button solves the DC IR drop and the AC plane impedance on a copper grid. That solve does not start openEMS. Export is Touchstone and CSV. The PDN page has its own CSV.

```
python -m pcb_simulator_ui
```

Clone with the engine submodule: `git clone --recurse-submodules`. Solver assumptions live in `engine/README.md`.

Open the board from the app. The solver Python is a machine setting (empty uses the same interpreter). This app does not download openEMS. Restart the app after code changes. One openEMS run at a time: closing the window stops the solver. The PDN solve can run while that job is open, and it does not delete the S-parameter results.

New project asks for a folder, then a board. The board is copied into that folder and the original file stays where it is. A later edit to the original does not change the project. Once a board is open, Open board becomes Update board: it asks for the file again, replaces the copy, and keeps the ports and settings. Save project as starts another folder from the same board, with its own results. A `.pcbsim.json` that already sits beside a board still opens, and that project's `.sim` stays next to the board. The window title and the File tab show the project name, with `*` after it while the project is unsaved.

One shelf across the top holds File, Place, Components, View, Board, Run, and Settings. There is no menu bar above it. Place puts a port, VRM, load, or part on the board. The Components tab opens a window for each list: ports, differential pairs, the VRM, loads, and parts. Preview mesh, S parameters, and PDN are on Run. Ctrl+R still starts S parameters. The board fills the center, about three quarters of the width, and the results sit on the right. Growing or shrinking the window moves both panes. Drag the splitter handle when you want a different split; after that, the handle stays where you put it. The shelf is a tab bar and one short panel. Click the tab that is already open to hide the panel, and click a tab to show it again. It wraps, and it does not grow a horizontal scrollbar. The Board tab can scroll up and down. The solver log stays docked at the bottom.

## Assumptions

These are the choices that change the impedance you read back.

### Copper thickness is not in the solve

Each copper layer is a conducting sheet on one z plane. The thickness in the stackup is stored and shown. It does not move the next layer, and it is not meshed. The PDN grid is the exception: it uses this thickness as the foil resistance. The field solve still does not.

Only dielectric thickness separates the sheets. On a board whose prepreg is 0.1 mm, F.Cu and the copper under it are 0.1 mm apart. A 35 µm foil is not added to that gap.

A real foil has sidewalls. That extra capacitance lowers the characteristic impedance. A closed-form microstrip estimate (not a result from this solver), εr 4.5:

| Height | Width | 35 µm copper | Zero-thickness sheet |
| --- | --- | --- | --- |
| 0.10 mm | 0.15 mm | 48 Ω | 58 Ω |
| 0.10 mm | 0.20 mm | 40 Ω | 47 Ω |
| 1.24 mm | 2.2 mm | 51 Ω | 52 Ω |

On the thin prepreg the miss is several ohms. On a thick core it is about an ohm. Differential pairs are more sensitive still, because the odd mode uses the facing sidewalls.

Copper is always lossy: every trace, pad, and pour is an openEMS conducting sheet with the stackup foil thickness and the Conductivity from the PDN window (5.8e7 S/m). That sheet model carries the DC resistance and the skin effect up to f max, so a coil or a resonator has finite Q. Vias are solid copper cylinders of the drill radius, which is less resistance than a plated barrel. Roughness is omitted. Dielectric εr is in the field solve. The tanδ on a layer is the value at 10 GHz. A layer with tanδ above 0 stores a Djordjevic–Sarkar fit: Debye poles from 1 MHz to 200 GHz, one pole per decade, DC conductivity 0. The field solve uses those poles when the installed openEMS contains the Debye updater (openEMS v0.37.0). openEMS v0.37.0-rc1 stores the property and steps it with the Lorentz updater, which reads different numbers, so on that build each layer stays at its stackup εr with no loss. A blank or 0 is lossless on either build. When the poles are applied, the ohms of a short trace move by a fraction of an ohm and the S-parameters pick up the dielectric insertion-loss slope. A constant conductivity matched at one frequency is far too lossy at the bottom of the band, and the TDR then falls along a trace whose width does not change.

**Revisit:** extrude the foil, or widen the sheet by about the thickness, so this error is in the Z parameters. Meshing 35 µm directly needs cells smaller than the foil and pulls the timestep back down for the whole run.

### Port R is the instrument

The default 50 Ω is the termination of that lumped port, same role as a VNA or TDR. It is not the trace impedance. A 40 Ω trace on a 50 Ω port shows a reflection and about 40 Ω on the TDR. Each port can be edited.

A port is a sheet from the signal copper down to that port's reference. The first click places the sheet on the signal, 0.2 mm across, and the second click names the reference. If that net is already under the first click, the sheet stays there and uses the nearest layer of that net. Otherwise it runs toward the click. The sheet reaches those two nets and no other. Each port keeps its own reference, and the crop keeps every one of them. There is no reference dropdown.

openEMS spreads a port's resistance evenly along its sheet, and copper under part of the sheet shorts that part. A sheet drawn across a gap onto both pads would then act as a fraction of its R. The solve therefore keeps the resistor on the mesh edges clearly in the gap and puts copper under the rest of the drawn sheet, so the port is its typed R. That moves a pad edge by at most one cell, the same as the copper lattice. A port between layers is unchanged.

An S-parameter run ends each excitation once its S column has stopped changing. There is no Stop choice. Every 15 s after the source pulse, the worker transforms each port's voltage and current record twice: up to now, and up to 20% of the post-pulse record earlier. The difference is how far that last stretch moved each S entry. The change still to come follows from how fast the port signals are shrinking over that stretch against the one before (a ratio r adds at most r / (1 − r) of the last change). An entry has settled when that remaining change is within 1% of |S| (an absolute 0.01 below −40 dB), and the driven port also has to hold its input impedance within 1%, so a coil whose S11 sits near −1 is not called settled while Z still moves. Every frequency has to settle on two checks in a row. Then the worker writes `ABORT` and openEMS stops. Z, Smith, the differential curves, and the TDR are all computed from S, so they have settled with it. The solver log says how much of the band is still moving every two minutes. openEMS's own energy stop is set to 1e-8, so a run that gets there has settled at every port. Max timesteps stays the backstop.

The source pulse is shorter than f max asks for: its −20 dB frequency is 5 × f max, up to the 5 GHz the mesh is built for, and never below f max. S is a ratio of reflected to incident wave, so it does not depend on the pulse shape as long as the pulse covers the band. A shorter pulse ends sooner and leaves less of the record inside it. The PDN field run keeps its pulse at f max.

A run counts as finished when it converged, or when the tail fit below agreed and continued the record. Otherwise the log says it did not converge and names the band. An excitation that did not converge is computed with extra damping, e^(−σt) on its port records, which is the response slightly off the frequency axis. A passive board is still passive there, so Re Z stays at or above 0 and a resonance stays finite. σ is the smallest of: what brings the end of the record down to 1% of its peak, 2% of 2πf (a reactance moves by about 2%, and a resonance shows at most Q 25), and 2% divided by the trace round trip. The TDR keeps the undamped record. Damping only applies when the record still ends above 1% of its peak. The log also names any frequency band where the result delivers power instead of absorbing it (for one port, Re Z11 negative by more than 5% of |Z11|). A passive board cannot do that, so those points come from a field that had not settled.

The tail fit is automatic, for a structure that rings or drains slowly, such as a coil, whose record would otherwise end long after the result you need. Convergence is preferred: if S has already settled, the recorded samples are kept even when the fits agree. If S has not settled and the two fits agree, the fit ends the run and continues the record. Every 15 s after the source pulse, each port's voltage and current probe is fitted as a sum of decaying resonances (matrix pencil, up to 24 poles, growing poles dropped), once on the last half of the record so far and once on the last 80%. Each fit continues the record until it is gone, and the S column follows. When the two columns agree within 1% on the driven port's input impedance at 98% of the frequencies, on two checks in a row, the worker writes `ABORT` and openEMS stops. The extended probes go to `exc_k/tail/` and the S parameters come from there. The recorded files are not changed. The solver log names the band where the fits still disagree. An excitation that converged is kept as recorded. One that ends otherwise is extended when one last check agrees. When the two fits never agree, the recorded samples are used as they are. The step cap is not lowered; Max timesteps stays the backstop. The fit assumes a linear passive tail made of a few resonances. On the business-card coil it agreed with the full 800 ns record within 0.1% from a 200 ns cut. It does not fix a wrong mesh, port, or geometry.

### Differential impedance

There is no odd-mode source. A differential result is computed from two normal ports placed on the two legs at the same end.

Each port still goes to the reference plane at its own R. The solver runs once per port and fills the full single-ended S matrix. On the Components tab, open Pairs and choose the positive leg and the negative leg. That does not start a new solve. The results list then offers the pair:

- TDR shows Zdiff and Zcommon.
- Z shows Zdiff versus frequency.
- Smith shows Sdd.
- Magnitude and phase show Sdd and Scc. Uncheck a curve to hide it.

With the single-ended matrix normalized to one reference R (the usual 50 Ω):

- Sdd = 0.5 (Spp − Spn − Snp + Snn)
- Scc = 0.5 (Spp + Spn + Snp + Snn)

Zdiff is referenced to Rp + Rn, which is 100 Ω when both ports are 50 Ω. Zcommon is referenced to half of that. The Display Z0 box still renormalizes the single-ended network, and the differential curves use twice that value. Touchstone export stays the single-ended matrix. The CSV button above the plot, and Export CSV on the File tab, write every single-ended S and Z, every port’s TDR, Sdd and Scc, the differential TDR, and the port voltages and currents. The file keeps the simulated port impedance.

Ports at opposite ends of a trace are a through path. Pairing those two ports does not measure the differential impedance of a coupled pair.

The sheet-copper miss and the 0.2 mm lattice both move Zdiff. The odd mode depends on the facing sidewalls, which the sheets leave out, and a gap under 0.2 mm becomes one cell.

### Mesh

Copper mesh defaults to Standard. Every copper edge snaps to a 0.2 mm lattice. A trace or a gap thinner than that becomes one cell, so width and spacing can each be off by about 0.1 mm. Fine is a 0.1 mm lattice. The grid does not go below 0.05 mm.

That width error moves impedance on its own. A pair whose gap is under 0.2 mm is a poor fit for differential work until the lattice is finer.

Z uses up to 4 cells per dielectric, but not finer than 0.05 mm. A 0.1 mm prepreg is two cells of 0.05 mm. The core keeps 4 cells when they are coarser than that floor. Air above and below the board is graded out to a tenth of a wavelength at 5 GHz. Raising f max does not refine that cell.

Pour outlines are metal. Their vertices do not each become a grid line. The pour's bounding box does.

Vias are solid cylinders of the drill diameter, plus the annular copper already on the layers. Plating thickness is not a tube wall.

Solder mask, silk, fab, courtyard, and 3D shapes are not meshed.

### Region and runtime

Crop is the default. Port nets is on by default. With no rectangle and no checked nets, the S-parameter run keeps the nets you placed ports on, plus each port's reference, and the rectangle follows that copper plus the margin. Reference vias farther than 1.5 mm from that signal copper are left out, including the annular ring on the via. The reference pour stays. Nets you check are the ones that stay. With Port nets off and nothing checked, the whole outline is used and every net in the region is kept. Checked nets are simulated, and each port's reference net is always kept.

The timestep is set by the smallest cell in the whole mesh. Auto threads start the timestep loop on every core. The default step cap is 1,000,000. An S-parameter run stops earlier once S has converged, or once the tail fit agrees (see above).

One simulation is one port excited. N ports means N runs. S[i, k] is the reflected wave at port i divided by the incident wave at port k.

### Speed and accuracy

The timestep loop scales as cells × timesteps × ports, divided by the cores it is actually using. Building the operator happens before the first step and grows with the same cell count. The smallest cell sets the timestep, so a finer grid costs twice: more cells, and more steps to cover the same nanoseconds. **Preview mesh** prints the cell count and a rough memory figure (about 100 bytes per cell) before a run. A run that is already going keeps the mesh and the thread count it started with.

These are the controls that change that cost, and what they do to the result. The copper-thickness miss in the table above is still there at every setting below. A finer lattice does not put the foil sidewalls back.

| Setting | Default | Effect on the solve | Effect on the result |
| --- | --- | --- | --- |
| Crop, or whole outline | Crop | The mesh is the rectangle plus an air border. Whole outline is the whole board. | Copper and dielectric outside the rectangle are left out. A tight crop around a short trace is the largest speed cut. |
| Margin | 2 mm | Grows the rectangle on every side, clipped to the outline. | Keeps ground and dielectric around the trace. A margin of 0 mm can end the reference plane at the trace and move both Z and the reflections. The absorbing boundary sits further out than this margin; the mesher adds that air on its own. |
| Checked nets | none | Unchecked copper is omitted, so its edges are not grid lines. Each port's reference net is kept either way. | A neighbor or a return path you unchecked is absent. With nothing checked, every net in the region is in the solve. |
| Reference net | GND when the board has one | Changes which pour is kept with the checked nets. | One-click ports run down to this net. The wrong plane is a different return path. |
| Copper mesh | Standard 0.2 mm | Sets the copper lattice. See the table under this one. Open space stays at a tenth of a wavelength at 5 GHz. | Trace width and gap snap to that lattice. The error is up to about half a pitch. |
| f max | 5 GHz | No mesh change. The frequency list follows f max. The source pulse is five times wider in bandwidth, up to 5 GHz, so a low f max does not make the pulse long. | The plots stop at f max. The TDR edge is the Hamming step of S, so it scales as 1 / f max: on the ohms plot the 10–90% rise is about 0.23 ns at 5 GHz, about 20 mm on the distance axis at εeff 2.75. Doubling f max halves it. The v(t) tab is the source pulse, which is shorter than that edge when f max is under 5 GHz. There is no S above f max. The copper grid and the open-space cell stay put, so a uniform trace keeps the same impedance. |
| Frequency points | 401 | Applied after the timestep loop, when the recorded voltages are turned into S. A few hundred versus a few thousand is a small part of the run. | Spacing is f max / (frequency points). The TDR time record is about (frequency points) / f max long: 401 points at 5 GHz is about 80 ns. Fewer points shorten that record and hide a long line. The rise time follows f max. Frequency points do not add detail the timestep loop never computed. The first plotted frequency is one step above DC; the TDR extrapolates to DC. |
| Energy limit | 1e-4 | PDN field run only. Stop when the energy left in the volume has fallen by this factor. | The S-parameter run stops on convergence, or earlier when the tail fit agrees, with openEMS's own energy stop at 1e-8. |
| Max timesteps | 1,000,000 | Hard cap on steps. It does not make a step faster. A run that already converged does not get faster if you lower this. | The cap is a step count. A finer mesh has a shorter timestep, so the same cap covers fewer nanoseconds. A run that hits the cap first, and whose tail fits did not agree, did not converge: the solver log names the band still moving, those S values are damped so they stay finite and passive, and the TDR plot stops once the trace is past. Raise it when a run is hitting it. |
| Threads | auto (every core) | Passed into the timestep loop. The loop often levels off around 4–8 cores; more cores then add little. | Same mesh and the same excitation. The ohms do not move. |
| Boundary | MUR | MUR is two air cells on each side. PML is eight absorber cells plus those two air cells. The PDN field run uses PML. | MUR shortens the air box. A wall close to the copper can reflect a little. The trace impedance is the copper and the stackup. |
| Port nets | on | With no nets checked, the S-parameter run keeps the port nets and each reference. Reference vias farther than 1.5 mm from that signal copper are omitted. With no rectangle, the region follows those port nets plus the margin. Nets you check are kept. The PDN run uses the power net and its reference. | Copper without a port is absent, and a distant return via is absent. The pour of the reference stays inside the region. |
| How many ports | — | One full timestep run per port. A differential pair is computed from those runs and adds none. | You only get S, Z, and TDR for the ports you placed. |
| Port R | 50 Ω | No mesh change. | The termination at that port. A trace that is not 50 Ω reflects. This is separate from the trace impedance. |
| Stackup thickness, εr, tanδ | from the board | A value in the board file is used as written. A dielectric with thickness and no εr imports as 4.5 with a warning, and one with no tanδ imports as 0.02. A copper layer with no thickness imports as 35 µm. KiCad, ODB++, and IPC-2581 follow the same rule. εr sets the open-space cell, a tenth of a wavelength at 5 GHz, so a higher εr makes that cell slightly finer. f max does not. Dielectric thickness can change the z count: a slab uses up to 4 cells, and never finer than 0.05 mm. A 0.1 mm prepreg is two cells. Copper thickness is stored and is not meshed. tanδ does not change the mesh. | εr and dielectric height are the impedance. tanδ is the 10 GHz loss tangent. The job stores Debye poles from 1 MHz to 200 GHz. The field solve uses them when openEMS has the Debye updater. Otherwise the layer stays at this εr with no loss. A blank or 0 is lossless. When the poles are applied, the ohms of a short trace move by a fraction of an ohm. |
| Display Z0 | first port's R | Redraws the plots from the saved S matrix. | Renormalizes the single-ended curves. Differential curves use twice this value. |
| εeff | from the top dielectric | Redraws the TDR distance axis. | Constant-velocity scale only. It moves the millimeter axis and leaves ohms and S alone. |

Copper lattice for **Copper mesh**, most to least accurate. The project file stores it as `cells_per_feature` (4, 2, 1); an older file with another count loads as the nearest choice.

| Copper mesh | Lattice | Practical effect |
| --- | --- | --- |
| Fine | 0.1 mm | About four times the cells on the copper, and about twice as many timesteps, in the refined part of the mesh. Open space stays coarse, so a small crop slows by less than that. |
| Standard | 0.2 mm | Default. About 0.1 mm of width or gap error. A gap under 0.2 mm is one cell. |
| Coarse | 0.4 mm | Fastest copper grid. Width and gap can each be off by about 0.2 mm. |

A first look that should finish sooner: leave Boundary on MUR and Port nets on. Crop to the traces when the route is short, leave the margin at 2 mm, place the ports, keep Copper mesh on Standard or Coarse, and set f max to the highest frequency you will read. A coil or another structure that drains slowly through its port stops on its own once the tail fit agrees. Preview the mesh and read the cell count before Run. Move to PML and Copper mesh Fine when that preview is a size you can stand.

These are fixed in the mesher and are not on the panel. Open space is 10 cells per wavelength at 5 GHz, and it does not follow f max. The grid grows by at most 1.4× from one cell to the next. Each dielectric gets up to 4 cells. The air border around the crop is the cells spent grading from the copper pitch out to the wavelength cell, then the outer band from Boundary: two air cells for MUR, or eight absorber cells plus those two for PML.

## PDN

Place a VRM, one or more loads, and optional RLC parts, then press PDN on the Run tab. That click runs the DC drop and the AC sweep on one grid. It does not start openEMS, and it does not delete `.sim\current`.

The grid pitch defaults to 0.5 mm and is floored at 0.2 mm. It is not the FDTD lattice. A cell is metal when its square meets that net's copper, so a trace thinner than the pitch still occupies a cell. Conductivity defaults to 5.8e7 S/m, is uniform, and does not rise with temperature. Via plating defaults to 0.025 mm. Barrel resistance uses the area π × plating × (drill − plating) and the distance between the sheets. Holes in the imported copper are the voids.

A VRM and a load each take two clicks: the power pad, then the ground pad or ground copper. The voltage you type is held between those clicks, so a margined rail is that number, and the ground click is held at 0 V. A load's current leaves the power click and returns at the ground click. A VRM with no load current has zero drop. The table reports the loop drop, the power-net drop, and the ground-net drop. A missing path names the load.

A part is electrical only. It does not add or remove copper. R, L, and C are what you type; a blank or zero element is absent, and a KiCad value string is not read. A part with C is open at DC, so a decap's ESR does not conduct. A series resistor is R only. On a two-pad footprint one click spans both pads. Any other footprint takes two clicks. Where the pads are already joined by a pour, the part sits in parallel. The S-parameter run ignores the VRM, the loads, and the parts.

The AC sweep is fifty log frequencies from 1 kHz to 1 GHz, on one power layer and one ground layer. Auto picks the power layer with the most copper and the nearest reference layer. Other layers stay in the DC drop only. Overlapping cells get C = ε0 εr × area / h. This grid leaves tanδ out. The openEMS field solve uses the same fit when that updater is present. Loop inductance sits once, on the power-layer branch, as μ0 × h for a square cell. Series R follows the skin depth of the same conductivity: R(f) = Rdc × max(1, thickness / δ), with δ = 1 / sqrt(π f μ σ). Roughness is omitted. |Z| at a load is the voltage around a 1 A loop. A VRM with R = 0 and L = 0 is a short in the AC sweep and an ideal voltage in the DC solve. The target line is the ripple divided by the step current.

The board can show power-net voltage or current density, |I| / (thickness × pitch). Red is the lower voltage. Results land in the project folder's `.sim\pdn` and reload when you open that project. A launch with no path stays empty. Above about 200,000 nodes the run warns and stops.

## Boards

KiCad 6–9 `.kicad_pcb`, and KiCad 10 files whose nets are names only. ODB++ job folder (or a zip of one) and IPC-2581 XML. Native Altium `.PcbDoc` and Xpedition `.pcb` are not read; export ODB++ or IPC-2581 from those tools.

Coordinates stay in the KiCad frame: +X right, +Y down, matching the KiCad canvas.

## Not in this version

Foil sidewalls in the FDTD mesh, roughness, solder mask, an odd-mode source, editing copper, IBIS models, eye diagrams, field dumps, far field, and a 3D view. Placed RLC parts belong to the PDN grid. The S-parameter run ignores them. Differential impedance is derived from the single-ended S matrix, as described above.

## Debug

Nothing reads the window from outside. A running solve is the worker process plus the files it writes. The **Solver log** dock at the bottom of the window is that process’s stdout and stderr. The status bar only echoes a few of the `PCB_SIM` lines.

The worker prints one JSON object per event, flushed as it happens:

```
PCB_SIM {"event": "start", "cells": [106, 106, 50], "ports": 1}
PCB_SIM {"event": "threads", "count": 16}
PCB_SIM {"event": "excite", "index": 0, "count": 1, "port": "P1"}
PCB_SIM {"event": "geometry", "metals": 1200, "vias": 8, "dielectric": 2}
PCB_SIM {"event": "operator", "elapsed_s": 0, "cells": 561800}
PCB_SIM {"event": "operator", "elapsed_s": 10, "cells": 561800}
PCB_SIM {"event": "done", "results": "...", "decayed": true}
```

`threads` is the core count passed into the timestep loop. `cells` is nx, ny, nz. The mesh build also prints `PCB_PREP` lines while it crops, counts cells, and tessellates. The log shows those as plain sentences as they happen.

After the geometry is in, openEMS builds the FDTD operator by walking every cell. It prints `Multithreaded operator using N threads` and then nothing until that walk finishes. The app adds an elapsed-time line every 10 seconds until `openEMS_run_stats.txt` appears, which is when the timestep loop has started. The timestep, speed, and energy lines then show up in the same dock. The dock keeps the last 2000 lines, and unused-polygon warnings can push the engine lines out of view.

The project folder holds the project file, a copy of the board under `board\`, and `.sim`. `.sim\current` is the last S-parameter run that finished. A new S-parameter run deletes `.sim\next` and writes there. When every port has finished, `.sim\next` replaces `.sim\current`. Cancel, a solver failure, or closing the window leaves `.sim\current` and its results as they were. A PDN run writes `.sim\pdn` beside it and leaves `.sim\current` alone. A `.pcbsim.json` that still sits beside the board keeps `.sim` next to that board. While a run is open:

| Path | What it tells you |
| --- | --- |
| `.sim\next\job.json` | Mesh, port R, f max, step cap, `threads` (`null` means auto) |
| `.sim\next\exc_0\` | First port. `exc_1` is the second port, and so on |
| `.sim\next\exc_0\openEMS_run_stats.txt` | Live timestep log. A header and no data rows means the loop has not recorded a step yet |
| `.sim\next\exc_0\openEMS_stats.txt` | Written when that port’s excitation stops. Iteration count below the step cap means S converged, or the tail fit agreed. The solver log says which |
| `.sim\current\results.npz` | The solved S, Z, TDR, and waveforms from the last finished run, beside that run's `job.json` and `exc_*` folders. The `.pcbsim.json` file does not contain them. Opening that project loads this file and, when it is present, `.sim\pdn`. A launch with no path starts empty |
| `.sim\pdn\result.npz` | DC drops, voltage and current-density cells, and the AC impedance. Written when a PDN run succeeds |
| `.sim\pdn\meta.json` | Whether that PDN run succeeded, its message, and its warnings |

`LastWriteTime` on `openEMS_run_stats.txt` is the last time the timestep loop flushed. The file appears after the operator walk, when the timestep loop starts. A file that stays on the header means that loop has not flushed a data row yet.

From PowerShell, the GUI and the worker are separate processes. Sample the worker twice. Cores are CPU-seconds divided by wall-clock seconds. About 1.0 means the timestep loop is on one core.

```
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -like '*pcb_simulator*' } |
  Select-Object ProcessId, CommandLine

$p = Get-Process -Id <worker-pid>
$cpu = $p.CPU; $t = Get-Date
Start-Sleep -Seconds 8
$p.Refresh()
'{0:N2} cores, {1:N0} MB' -f (($p.CPU - $cpu) / ((Get-Date) - $t).TotalSeconds), ($p.WorkingSet64 / 1MB)
```

The worker command line ends in `.sim\next`. Closing the app, or Cancel, kills it. A solve that is already running keeps the mesh and thread count it started with.
