"""Tail extrapolation for the S-parameter run.

After the source pulse, every port voltage and current is the free decay of
the board: a few damped oscillations. ``tail_fit`` finds those from the
recorded tail and continues them. ``early_stop`` watches a running
excitation, stops openEMS once two fits on different stretches of the tail
predict the same S column, and writes extended probe files for ``CalcPort``.

Enabled per project with ``stop`` ``tail`` (Run tab, Stop: Tail fit). With
any other stop, nothing in this package runs.
"""
