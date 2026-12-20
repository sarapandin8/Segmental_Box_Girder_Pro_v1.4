import copy
import pytest
from core.segmental_loss import schedule_rows,validate_schedule,source_span,material_functions,solve,input_fingerprint

def fixture():
    t={"tendon":"T1","area_mm2":3080.,"force_imported_kN":4297.,"strand_count":22,"jack_from":"Start",
       "vertical_profile":[{"x_m":0.,"dp_top_m":1.2,"seg_type":"Start of Tendon"},{"x_m":10.,"dp_top_m":1.2,"seg_type":"Linear to End of Tendon"}],
       "horizontal_profile":[{"x_m":0.,"horiz_off_m":0.,"seg_type":"Start of Tendon"},{"x_m":10.,"horiz_off_m":0.,"seg_type":"Linear to End of Tendon"}]}
    model={"valid":True,"active_bridge_object":"S1","span_m":10.,"tendons":[t],"model_fingerprint":"test"}
    p={"project":{"bridge_object":"S1","span_m":11.,"tendon_system":"External / Unbonded PT"},
       "section":{"Ac_m2":5.,"I33_m4":5.,"I22_m4":20.,"yt_from_top_m":1.2},
       "materials":{"Ep_mpa":197000.,"fc_mpa":60.,"fci_mpa":60.,"fpu_mpa":1860.,"fpy_mpa":1674.},
       "prestress":{"mu_external":0.,"wobble_external_per_m":0.,"anchor_set_mm":0.,"RH_percent":75.},
       "fea_results":{"stage_imports":{"uls":{"valid":True,"bridge_objects":["S1"],"summary":{"distance_min_m":0.,"distance_max_m":10.},"sha256":"abc"}}}}
    schedule={"source_fingerprint":"test","confirmed":True,"rows":schedule_rows(model)}
    cfg=dict(jack_age_days=30,curing_age_days=7,final_age_days=27000,eci_mpa=36669,self_weight_kn_m=0,sdl_kn_m=0,sdl_age_days=90,vs_in=4,creep_multiplier=1,shrink_multiplier=1,deviator_allowance_rad=0,relaxation_70_pct=2.5,relaxation_80_pct=4.5)
    return p,model,schedule,cfg

def test_full_loss_reconciles_using_imported_pj_and_source_extent():
    p,m,s,c=fixture()
    result=solve(p,m,s,c,cells=40,steps=80)
    assert result["span_m"]==10
    assert result["pj_kn"]==4297
    assert 0<result["pe_kn"]<4297
    assert result["loss_pct"]==pytest.approx(100*(1-result["pe_kn"]/4297))
    assert sum(result["components"].values())==pytest.approx(result["fpj_mpa"]-result["fpe_mpa"])
    assert result["review_only"]
    assert result["components"]["elastic"]==pytest.approx(0)
    assert result["components"]["friction"]==pytest.approx(0)
    assert result["components"]["anchorage"]==pytest.approx(0)
    assert result["history"][-1]["age_days"]==27000

def test_area_inconsistent_and_unconfirmed_block():
    p,m,s,c=fixture()
    s["rows"][0]["Strand area (mm²)"]=139
    assert any("differs" in x for x in validate_schedule(m,s)[1])
    with pytest.raises(ValueError,match="differs"): solve(p,m,s,c)
    s["rows"][0]["Strand area (mm²)"]=140;s["confirmed"]=False
    with pytest.raises(ValueError,match="Confirm actual"): solve(p,m,s,c)

def test_one_end_anchor_draw_in_exact_average_for_straight_without_friction():
    p,m,s,c=fixture();p["prestress"]["anchor_set_mm"]=6
    r=solve(p,m,s,c,cells=40,steps=50)
    assert r["components"]["anchorage"]==pytest.approx(197000*.006/10,abs=1e-7)

def test_source_span_not_rescaled_and_mismatch_blocks():
    p,m,s,c=fixture()
    assert source_span(p,m)==(10,[])
    p["fea_results"]["stage_imports"]["uls"]["summary"]["distance_max_m"]=11
    with pytest.raises(ValueError,match="cut origin/span"): solve(p,m,s,c)

def test_unsupported_two_end_rejected():
    p,m,s,c=fixture();m["tendons"][0]["jack_from"]="Both"
    with pytest.raises(ValueError,match="two-end"): solve(p,m,s,c)

def test_fingerprint_changes_with_losses_and_schedule():
    p,m,s,c=fixture()
    first=input_fingerprint(p,m,s,c)
    c["sdl_kn_m"]=20
    assert input_fingerprint(p,m,s,c)!=first
    c["sdl_kn_m"]=0;s["confirmed"]=False
    assert input_fingerprint(p,m,s,c)!=first

def test_aashto_time_measured_from_load_and_cure():
    phi,sh=material_functions(60,75,4,7)
    assert phi(30,30)==0 and phi(180,30)>phi(60,30)>0
    assert sh(7)==0 and sh(90)>sh(30)>0

def test_mixed_tendon_areas_and_forces_are_force_weighted():
    p,m,s,c=fixture()
    t=copy.deepcopy(m['tendons'][0]);t.update(tendon="T2",area_mm2=1400.,force_imported_kN=1900.,strand_count=10);m['tendons'].append(t)
    s["rows"]=schedule_rows(m)
    r=solve(p,m,s,c,cells=40,steps=60)
    assert r["pj_kn"]==6197
    assert r["pe_kn"]==pytest.approx(sum(t["Pe (kN)"] for t in r["tendons"]))
    assert r["loss_pct"]==pytest.approx(100*(1-r["pe_kn"]/6197))


def test_source_span_diagnostics_identify_stage_object_and_extent():
    p,m,s,c=fixture()
    u=p["fea_results"]["stage_imports"]["uls"]
    u["summary"]["distance_max_m"]=11
    u["bridge_objects"]=["S2"]
    _, errors=source_span(p,m)
    assert len(errors)==1
    assert "uls" in errors[0] and "S2" in errors[0] and "S1" in errors[0]
    assert "11.000000" in errors[0] and "10.000000" in errors[0]
    assert "Section 5.1" in errors[0]
    u["summary"].pop("distance_max_m")
    assert "missing/invalid" in source_span(p,m)[1][0]


def test_final_service_fea_not_prerequisite_for_losses():
    p,m,s,c=fixture()
    p["fea_results"]["stage_imports"]={}
    assert source_span(p,m)==(10,[])
    assert solve(p,m,s,c,cells=40,steps=50)["review_only"]
