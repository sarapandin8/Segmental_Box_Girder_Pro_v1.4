"""Normal-weight AASHTO 2020 material estimates with explicit adoption.

No implicit change to stored Ec/fr for old projects. The same neutral-axis
stress block coefficients as the current ULS engine are presented. DL unit
weight outside Eq. 5.4.2.4-1 range uses a clearly labelled nominal-density
estimate, not extrapolation or a change to the adopted DL unit weight.
"""
from math import isfinite, sqrt
from core.aashto_units import KSI_TO_MPA
from core.segmental_inputs import stage_modulus_estimate, KCF_TO_KN_M3
from core.uls_flexure_review import stress_block

PROJECT_VALUES = "Project / measured values"
CODE_ESTIMATES = "AASHTO normal-weight estimates"
MODES = (PROJECT_VALUES, CODE_ESTIMATES)

def reference_values(material):
    fc = float(material["fc_mpa"])
    gamma = float(material["gamma_c_kn_m3"])
    if not isfinite(fc) or not isfinite(gamma) or min(fc, gamma) <= 0:
        raise ValueError("Use finite, positive f′c and concrete unit weight.")
    alpha, beta = stress_block(fc)
    mod = stage_modulus_estimate(fc, gamma)
    return {"fc_mpa":fc, "Ec_mpa":mod["value_mpa"],
            "fr_mpa":.24*sqrt(fc/KSI_TO_MPA)*KSI_TO_MPA,
            "beta1":beta, "alpha1":alpha, "wc_actual_kcf":gamma/KCF_TO_KN_M3,
            "wc_estimate_kcf":mod["wc_kcf"], "nominal_density":mod["nominal_density"],
            "modulus_source":mod["source"]}

def mode(project):
    value=project.get("meta",{}).get("concrete_property_basis",PROJECT_VALUES)
    return value if value in MODES else PROJECT_VALUES

def update_materials(project, chosen):
    """Apply an explicit choice; recompute beta1 (derived, not a user input).

    Validate all references before modifying anything. Other material/FEA
    data unchanged, normal existing fingerprints invalidate dependent results.
    """
    if chosen not in MODES:
        raise ValueError("Unknown concrete property basis.")
    material=project["materials"]
    ref=reference_values(material)
    updates={"beta1":ref["beta1"]}
    if chosen==CODE_ESTIMATES:
        updates.update(Ec_mpa=ref["Ec_mpa"],fr_mpa=ref["fr_mpa"])
    changed=any(material.get(k)!=v for k,v in updates.items())
    material.update(updates)
    project.setdefault("meta",{})["concrete_property_basis"]=chosen
    return ref,changed

def reference_discrepancies(material, ref):
    """Stored differences are not proof of errors (e.g. measured modulus)."""
    return [k for k in ("Ec_mpa","fr_mpa","beta1")
            if abs(float(material[k])-float(ref[k]))>max(.005, .005*abs(float(ref[k])))]
