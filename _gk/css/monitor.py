"""Rules for the monitoring widgets (datatable, split button, filter bar, log)."""


def monitor_css(c, t):
    ac, fg = "#" + c["accent"], "#" + c["fg"]
    r, cr = t["rowRadius"], t["cardRadius"]
    return f"""
.gk-datatable {{ background: alpha({fg}, 0.03); border-radius: {cr}px; padding: 2px; }}
.gk-dt-head {{ padding: 2px 8px; }}
.gk-dt-headcell {{ color: alpha({fg}, 0.55); font-size: {11 * t['fontScale'] / 100 * 0.82:.1f}pt; font-weight: 700; padding: 4px 6px; }}
.gk-dt-headcell:hover {{ color: {fg}; }}
.gk-dt-row {{ padding: 3px 8px; border-radius: {r}px; }}
.gk-dt-row:hover {{ background: alpha({fg}, 0.06); }}
.gk-split > button:first-child {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
.gk-split-arrow {{ border-top-left-radius: 0; border-bottom-left-radius: 0; min-width: 26px; padding: 0 4px; }}
.gk-progress-row {{ padding: 6px 4px; }}
.gk-log {{ background: alpha({fg}, 0.04); border-radius: {r}px; padding: 8px; font-family: monospace; }}
.gk-log text {{ background: transparent; color: {fg}; }}
.gk-tree-table {{ background: transparent; }}
.gk-palette row {{ padding: 6px 8px; border-radius: {t['rowRadius']}px; }}
.gk-kanban-col {{ background: alpha({fg}, 0.04); border-radius: {t['cardRadius']}px; padding: 8px; }}
.gk-kanban-card {{ background: alpha({fg}, 0.07); border-radius: {t['rowRadius']}px; padding: 8px; margin: 2px; }}
"""
