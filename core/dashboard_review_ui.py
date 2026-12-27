"""Session-local, bounded display rows. Never serialized with the project."""
import streamlit as st
from core.dashboard_review import remember, register

_SESSION_KEY = "_dashboard_display_rows"
def display_cache():
    epoch = int(st.session_state.get("project_widget_epoch", 0))
    saved = st.session_state.get(_SESSION_KEY)
    if not saved or saved[0] != epoch:
        saved = (epoch, {})
        st.session_state[_SESSION_KEY] = saved
    return saved[1]

def observe(project, key, result, state):
    # Called in an analysis workspace, after the existing analysis result gate.
    # Presentation failure cannot invalidate a valid engineering result.
    cache = display_cache()
    try:
        remember(cache, project, key, result, state)
    except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError, IndexError):
        cache.pop(key, None)

def dashboard(project):
    return register(project, display_cache())
