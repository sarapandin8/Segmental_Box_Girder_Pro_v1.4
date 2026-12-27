"""Compact shared action for a current, already confirmed review."""
import streamlit as st

def edit_review(project, result, config, save, key):
    if result is None:
        if config:
            st.info("Previous inputs restored for review. Sources or scope may have changed; confirm again before Calculate.")
        return True
    st.success("Confirmed calculation basis available. No repeated entry or confirmation is required for unchanged sources.")
    a,b=st.columns([1,2])
    if a.button("Calculate",type="primary",key=key+"_quick"):
        try:
            save(project,config)
            st.rerun()
        except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError) as exc:
            st.error(str(exc))
    return b.checkbox("Edit calculation inputs / scope",key=key+"_edit")
