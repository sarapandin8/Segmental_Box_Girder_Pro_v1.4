from copy import deepcopy
from math import sqrt
import pytest
from core.concrete_properties import (reference_values,update_materials,mode,reference_discrepancies,
                                     PROJECT_VALUES,CODE_ESTIMATES)
from core.aashto_units import KSI_TO_MPA

def project():
    return {"meta":{},"materials":{"fc_mpa":50., "fci_mpa":45.,"gamma_c_kn_m3":24.5,
                     "Ec_mpa":36669.,"fr_mpa":4.88,"beta1":.65,"Ep_mpa":197000.},
            "fea_results":{"not_to_change":[1]}}

def test_reference_normal_weight_and_out_of_range_density():
    p=project(); r=reference_values(p["materials"])
    assert r["Ec_mpa"]==pytest.approx(120000*.145**2*(50/KSI_TO_MPA)**.33*KSI_TO_MPA)
    assert r["fr_mpa"]==pytest.approx(.24*sqrt(50/KSI_TO_MPA)*KSI_TO_MPA)
    assert r["beta1"]==pytest.approx(.85-.05*(50/KSI_TO_MPA-4))
    assert r["nominal_density"] and r["wc_actual_kcf"]>.155
    assert r["wc_estimate_kcf"]==.145
    assert set(reference_discrepancies(p["materials"],r))=={"Ec_mpa","fr_mpa","beta1"}

def test_manual_preserves_adopted_values_and_auto_tracks_strength():
    p=project(); old=deepcopy(p)
    assert mode(p)==PROJECT_VALUES
    r,ch=update_materials(p,PROJECT_VALUES)
    assert ch and p["materials"]["Ec_mpa"]==old["materials"]["Ec_mpa"]
    assert p["materials"]["fr_mpa"]==old["materials"]["fr_mpa"]
    assert p["materials"]["beta1"]==r["beta1"]
    assert p["materials"]["fci_mpa"]==45.
    r,ch=update_materials(p,CODE_ESTIMATES)
    assert ch and p["materials"]["Ec_mpa"]==r["Ec_mpa"]
    assert p["materials"]["fr_mpa"]==r["fr_mpa"]
    assert mode(p)==CODE_ESTIMATES
    assert not reference_discrepancies(p["materials"],r)
    p["materials"]["fc_mpa"]=60
    r,ch=update_materials(p,CODE_ESTIMATES)
    assert ch and p["materials"]["Ec_mpa"]==r["Ec_mpa"] and p["materials"]["beta1"]==.65
    assert p["materials"]["gamma_c_kn_m3"]==24.5 and p["fea_results"]==old["fea_results"]
    assert update_materials(p,CODE_ESTIMATES)[1] is False

def test_nominal_density_does_not_modify_dead_load_gamma():
    p=project(); p["materials"]["gamma_c_kn_m3"]=23.0
    ref,_=update_materials(p,CODE_ESTIMATES)
    assert not ref["nominal_density"] and ref["wc_actual_kcf"]==ref["wc_estimate_kcf"]
    assert p["materials"]["gamma_c_kn_m3"]==23.0

def test_invalid_input_no_mutation():
    p=project(); p["materials"]["fc_mpa"]=0
    before=deepcopy(p)
    with pytest.raises(ValueError):update_materials(p,CODE_ESTIMATES)
    assert p==before
