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


def paired_fixture():
    p,m,s,c=fixture()
    orig=m["tendons"][0]
    m["tendons"]=[]
    for group in (1,2):
        for side,offset in (("L",-1.),("R",1.)):
            t=copy.deepcopy(orig)
            t["tendon"]=f"T{group}-{side}"
            for r in t["horizontal_profile"]:
                r["horiz_off_m"]=offset
            m["tendons"].append(t)
    s["rows"]=schedule_rows(m)
    for i,r in enumerate(s["rows"]):
        r["Sequence"]=1+i//2
    return p,m,s,c


def test_grouped_loss_symmetry_and_analytic_elastic_shortening():
    p,m,s,c=paired_fixture()
    assert not validate_schedule(m,s)[1]
    r=solve(p,m,s,c,cells=40,steps=80)
    assert [x["Count"] for x in r["jacking_stages"]]==[2,2]
    assert [x["Previously locked"] for x in r["jacking_stages"]]==[0,2]
    assert [x["Pj group (kN)"] for x in r["jacking_stages"]]==[8594,8594]
    # Both group-1 tendons at concrete centroid elevation; opposite
    # horizontal eccentricities cancel in a symmetric load/response.
    # h = Ep*Aps/(Eci*Ac), two existing tendons respond together.
    h=p["materials"]["Ep_mpa"]*3080/(c["eci_mpa"]*p["section"]["Ac_m2"]*1e6)
    fj=4297*1000/3080
    expected=2*h*fj/(1+2*h)
    for t in r["tendons"][:2]:
        assert t["Jacking ES (MPa)"]==pytest.approx(expected,abs=1e-9)
    for t in r["tendons"][2:]:
        assert t["Jacking ES (MPa)"]==pytest.approx(0,abs=1e-9)
    assert r["tendons"][0]["fpe avg (MPa)"]==pytest.approx(r["tendons"][1]["fpe avg (MPa)"])
    assert r["tendons"][2]["fpe avg (MPa)"]==pytest.approx(r["tendons"][3]["fpe avg (MPa)"])
    assert r["pj_kn"]==4*4297
    assert r["jacking_es_avg_mpa"]==pytest.approx(expected/2)
    assert r["loss_pct"]==pytest.approx(100*(1-r["pe_kn"]/r["pj_kn"]))


def test_pair_order_invariant_and_unique_sequential_backward_compatible():
    p,m,s,c=paired_fixture()
    r=solve(p,m,s,c,cells=40,steps=50)
    m["tendons"].reverse();s["rows"].reverse()
    reverse=solve(p,m,s,c,cells=40,steps=50)
    assert reverse["pe_kn"]==pytest.approx(r["pe_kn"],abs=1e-9)
    # Unique sequence IDs continue to produce one tendon per stage.
    for i,row in enumerate(s["rows"],1):row["Sequence"]=i
    sequential=solve(p,m,s,c,cells=40,steps=50)
    assert all(x["Count"]==1 for x in sequential["jacking_stages"])
    assert sequential["jacking_es_avg_mpa"]>r["jacking_es_avg_mpa"]


def test_all_simultaneous_has_no_jacking_sequence_loss_but_other_losses_remain():
    p,m,s,c=paired_fixture()
    for row in s["rows"]:row["Sequence"]=1
    p["prestress"]["anchor_set_mm"]=6
    r=solve(p,m,s,c,cells=40,steps=50)
    assert r["jacking_es_avg_mpa"]==pytest.approx(0)
    assert r["components"]["anchorage"]>0
    assert r["loss_pct"]>0


def test_group_validation_and_pair_suggestion():
    from core.segmental_loss import suggest_lr_stages
    p,m,s,c=paired_fixture()
    assert suggest_lr_stages(s["rows"])=={"T1-L":1,"T1-R":1,"T2-L":2,"T2-R":2}
    assert suggest_lr_stages(s["rows"][:-1])=={}
    for invalid in ([1,1,3,3],[2,2,3,3],[1,1,2,2.5],[0,0,1,1]):
        for r,x in zip(s["rows"],invalid):r["Sequence"]=x
        assert validate_schedule(m,s)[1]
    for r,x in zip(s["rows"],[1,2,2,2]):r["Sequence"]=x
    assert not validate_schedule(m,s)[1]
