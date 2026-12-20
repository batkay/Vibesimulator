"""One dielectric layer as an openEMS material."""

from __future__ import annotations

from .engine import openems_supports_debye

_noted = False


def _note_constant_dielectric() -> None:
    global _noted
    if _noted:
        return
    _noted = True
    print(
        "This openEMS cannot timestep the loss-tangent fit, "
        "so each layer stays at its stackup εr with no loss.",
        flush=True,
    )


def add_dielectric(csx, mat: dict):
    """Constant εr when tanδ is 0, and on an openEMS with no Debye updater.

    Poles are applied only when this binary contains the Debye updater.
    The stackup εr stays the material epsilon in the constant case. eps_inf
    is the high-frequency end of the fit and is not the typed εr.
    The installed CSXCAD binding accepts Python float only. A numpy scalar
    misses the property name and the call fails.
    """
    poles = mat.get("debye") or []
    if not poles or not openems_supports_debye():
        if poles:
            _note_constant_dielectric()
        prop = csx.AddMaterial(mat["name"])
        prop.SetMaterialProperty(epsilon=float(mat["eps_r"]), kappa=float(mat.get("kappa") or 0.0))
        return prop
    from CSXCAD.CSProperties import CSPropDebyeMaterial

    prop = CSPropDebyeMaterial(
        csx.GetParameterSet(),
        name=str(mat["name"]),
        order=len(poles),
        epsilon=float(mat["eps_inf"]),
        kappa=float(mat.get("kappa") or 0.0),
    )
    for index, pole in enumerate(poles):
        prop.SetDispersiveMaterialProperty(
            index,
            eps_delta=float(pole["delta"]),
            eps_relax=float(pole["tau"]),
        )
    csx.AddProperty(prop)
    return prop
