"""Dielectric layers: the tanδ fit written on the job, and the openEMS material.

``djordjevic.py`` runs on the GUI side and writes ``debye`` poles on the job.
``engine.py`` decides whether the installed openEMS can timestep those poles.
``material.py`` adds the layer to the openEMS model in the solver process.
"""
