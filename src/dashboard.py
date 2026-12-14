"""Build the dashboard (one self-contained HTML file) and the two PNG charts used in the README."""
import html

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go

from privacy import load_catalog
from settings import OUT, REPORTS

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e8e8e8"
CAUSES = {"CUS-04": ("Missing birth dates", "New app made the field optional in July"),
          "TXN-05": ("Late loads", "Nightly job kept failing in September"),
          "TXN-07": ("Transactions loaded twice", "File for 14-16 October loaded twice")}


def r(name):
    return pd.read_csv(REPORTS / f"{name}.csv")


def fmt(v):
    if isinstance(v, float):
        return "" if pd.isna(v) else f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.2f}".rstrip("0").rstrip(".")
    return f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else html.escape(str(v))


def table(d, names=None, id_=""):
    d = d.rename(columns=names or {})
    num = [pd.api.types.is_numeric_dtype(d[c]) for c in d]
    head = "".join(f"<th{' class=n' if n else ''}>{html.escape(str(c)).replace('_', ' ')}</th>" for c, n in zip(d, num))
    body = "".join("<tr>" + "".join(f"<td{' class=n' if n else ''}>{fmt(v)}</td>" for v, n in zip(row, num)) + "</tr>" for row in d.itertuples(index=False))
    return f"<div class='tbl'><table id='{id_}'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def chart(fig, height, first=False, legend=False):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=40, t=36 if legend else 10, b=40), showlegend=legend,
                      font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", size=13, color=INK), bargap=.35, bargroupgap=.08,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0), barcornerradius=4)
    fig.update_xaxes(gridcolor=GRID, zerolinecolor="#999999", automargin=True)
    fig.update_yaxes(gridcolor=GRID, automargin=True)
    return fig.to_html(full_html=False, include_plotlyjs=first, config={"displaylogo": False, "responsive": True, "displayModeBar": False})


def hbar(d, y, x, hover, text):
    return go.Figure(go.Bar(y=d[y], x=d[x], orientation="h", marker_color=BLUE, text=text, textposition="outside", cliponaxis=False,
                            customdata=d[hover], hovertemplate="%{y}<br>" + "<br>".join(f"{h.replace('_', ' ')}: %{{customdata[{i}]}}" for i, h in enumerate(hover)) + "<extra></extra>"))


def build():
    rules, catch, acc = r("rule_results"), r("catch_rate_by_error"), r("report_accuracy")
    summary, priv, owners = r("catch_rate_summary").iloc[0], r("privacy_summary").iloc[0], r("score_by_owner")
    months, scores, fixes = r("rule_failures_by_month"), r("score_by_table"), r("fix_log")
    quarantined = r("quarantine").drop_duplicates(["table", "record_id"])
    worst = acc.loc[acc.raw_error_pct.abs().idxmax()]

    tiles = [(f"{worst.raw_error_pct:+.0f}%", f"{worst.metric}: error in the raw data"), (f"{worst.cleaned_error_pct:+.1f}%", "the same number after cleaning"),
             (f"{summary.caught_pct:.0f}%", f"of {int(summary.planted):,} planted errors caught"), (f"{int(summary.false_alarms)}", f"false alarms out of {int(summary.alarms):,}"),
             (f"{len(fixes):,}", "values corrected automatically"), (f"{len(quarantined):,}", "records set aside for an owner")]
    tiles = "".join(f"<div class='tile'><b>{v}</b><span>{html.escape(t)}</span></div>" for v, t in tiles)

    f1 = go.Figure([go.Bar(y=acc.metric, x=acc[c], orientation="h", name=n, marker_color=col, text=[f"{v:+.1f}%" for v in acc[c]], textposition="outside",
                           cliponaxis=False, hovertemplate="%{y}<br>" + n + ": %{x:+.2f}% from the true value<extra></extra>")
                    for c, n, col in [("raw_error_pct", "Raw data", ORANGE), ("cleaned_error_pct", "After cleaning", BLUE)]])
    f1.update_xaxes(title="% away from the true value")
    f1.update_yaxes(autorange="reversed")

    b = rules.assign(failed_pct=(100 - rules.pass_rate_pct).round(2)).sort_values("failed_pct")
    f2 = hbar(b, "rule", "failed_pct", ["rule_id", "failed", "records_checked", "owner"], [f"{v:.1f}%" for v in b.failed_pct])
    f2.update_xaxes(title="% of checked records that fail")

    cause_html = ""
    for rid, (title, why) in CAUSES.items():
        d = months[months.rule_id == rid]
        f = go.Figure(go.Scatter(x=d.month, y=d.failed_pct, mode="lines+markers", line=dict(color=BLUE, width=2), marker=dict(size=8),
                                 customdata=d.failed, hovertemplate="%{x|%b %Y}<br>%{y:.1f}% fail (%{customdata:,} records)<extra></extra>"))
        f.update_layout(hovermode="x")
        f.update_yaxes(ticksuffix="%", range=[0, 13])
        f.update_xaxes(dtick="M3", tickformat="%b")
        cause_html += f"<div><h3>{title}</h3><p class='note'>{why}</p>{chart(f, 230)}</div>"

    o = owners.sort_values("failed_checks")
    f4 = hbar(o, "owner", "failed_checks", ["failed_checks", "rules", "rules_below_target"], [f"{v:,}" for v in o.failed_checks])
    f4.update_xaxes(title="Failed checks to resolve")
    c = catch.sort_values("caught_pct", ascending=False)
    f5 = hbar(c, "error_type", "caught_pct", ["planted", "caught"], [f"{v:.0f}%" for v in c.caught_pct])
    f5.update_xaxes(title="% of planted errors caught", range=[0, 108])

    status = rules.assign(status=rules.meets_target.map({True: "✓ meets target", False: "✕ below target"}))
    rule_tbl = table(status[["rule_id", "table", "rule", "dimension", "severity", "owner", "action", "failed", "pass_rate_pct", "target_pct", "status"]])
    cat = pd.DataFrame([{"table": t, "column": col, "description": v[3], "owner": d["owner"], "sensitivity": v[0], "personal data": "yes" if v[1] else "no",
                         "in masked copy": v[2].replace("_", " ")} for t, d in load_catalog()["tables"].items() for col, v in d["columns"].items()])

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bank Data Governance</title><style>
:root{{color-scheme:light}} body{{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;background:#f7f7f7;color:{INK}}}
header,main{{max-width:1120px;margin:0 auto;padding:24px}} header{{padding-bottom:0}} h1{{font-size:26px;margin:0}} h2{{font-size:20px;margin:0 0 4px}} h3{{font-size:15px;margin:16px 0 0}}
p{{margin:4px 0 12px;max-width:75ch}} .note,header p{{color:{MUTED}}} nav a{{margin-right:16px;color:#1757ac}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:20px}} .tile,section{{background:#fff;border:1px solid {GRID};border-radius:8px}}
.tile{{padding:14px}} .tile b{{display:block;font-size:24px}} .tile span{{color:{MUTED};font-size:13px}} section{{padding:20px;margin-bottom:20px}}
.three{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}} .three>div{{min-width:0}}
.tbl{{overflow:auto;max-height:420px}} table{{border-collapse:collapse;width:100%;font-size:13px}} th{{position:sticky;top:0;background:#fff;text-align:left;border-bottom:1px solid #bbb;padding:6px 8px}}
td{{padding:6px 8px;border-bottom:1px solid {GRID};vertical-align:top}} .n{{text-align:right;font-variant-numeric:tabular-nums}} input{{font:inherit;padding:8px;width:min(320px,100%);box-sizing:border-box;margin-bottom:8px}}
</style></head><body><header><h1>Bank data governance</h1><p>A fictional digital bank, 2025. All data is synthetic, and the errors were planted on purpose so the rules can be scored.</p>
<nav><a href="#trust">Reports</a><a href="#rules">Rules</a><a href="#causes">Causes</a><a href="#owners">Owners</a><a href="#caught">Catch rate</a><a href="#privacy">Privacy</a><a href="#catalog">Catalog</a></nav></header><main>
<div class="tiles">{tiles}</div>
<section id="trust"><h2>How wrong were the bank's reports?</h2><p>The same report run on raw data and on cleaned data, compared with the true values.</p>{chart(f1, 400, first=True, legend=True)}
{table(acc[["metric", "raw_data", "cleaned_data", "true_value"]])}</section>
<section id="rules"><h2>Where is the data broken?</h2><p>{len(rules)} rules check completeness, validity, uniqueness, consistency, accuracy and timeliness. {int((~rules.meets_target).sum())} are below their target.</p>{chart(f2, 680)}
{table(scores[["table", "score", "rules", "rules_below_target", "failed_checks"]])}<h3>All rules</h3>{rule_tbl}</section>
<section id="causes"><h2>When did it break, and why?</h2><p>Failures that jump in one month point to a cause that can be fixed at the source. % of records failing, by the month they arrived.</p><div class="three">{cause_html}</div></section>
<section id="owners"><h2>Who needs to fix it?</h2><p>One damaged transaction can fail two checks: its own, and the account balance check owned by Finance.</p>{chart(f4, 330)}</section>
<section id="caught"><h2>Can the rules be trusted?</h2><p>The answer key is only used here. Wrong values that look normal are missed, because no rule can tell them from real ones without a second source.</p>{chart(f5, 720)}</section>
<section id="privacy"><h2>Is personal data protected?</h2><p>{int(priv.personal_columns_found)} columns with personal data were found by scanning the values. In the masked customer copy, names, emails, phones and ID numbers are gone,
customer numbers are keyed tokens, and every combination of age band, country and signup year covers at least {int(priv.smallest_group_after)} people (before: {int(priv.smallest_group_before)}).</p>{table(r("masked_customers_sample").head(8))}</section>
<section id="catalog"><h2>What does each column mean?</h2><input id="q" type="search" placeholder="Search the catalog" aria-label="Search the catalog">{table(cat, id_="cat")}</section></main>
<script>addEventListener("load",()=>dispatchEvent(new Event("resize")));document.getElementById("q").addEventListener("input",e=>{{const q=e.target.value.toLowerCase();document.querySelectorAll("#cat tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))}})</script>
</body></html>"""
    (OUT / "dashboard.html").write_text(page, encoding="utf-8")
    pngs(acc, months)
    print(f"wrote dashboard.html ({len(page) / 1e6:.1f} MB)")


def pngs(acc, months):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999"})
    fig, ax = plt.subplots(figsize=(9, 4.4))
    for k, (c, n, col) in enumerate([("raw_error_pct", "Raw data", ORANGE), ("cleaned_error_pct", "After cleaning", BLUE)]):
        y = [i + (k - .5) * .36 for i in range(len(acc))]
        ax.barh(y, acc[c], .32, color=col, label=n)
        for yy, v in zip(y, acc[c]):
            ax.annotate(f"{v:+.1f}%", (v, yy), xytext=(4 if v >= 0 else -4, 0), textcoords="offset points", va="center", ha="left" if v >= 0 else "right", fontsize=8.5)
    ax.set_yticks(range(len(acc)), acc.metric); ax.invert_yaxis(); ax.axvline(0, color="#999999", lw=.8); ax.margins(x=.12)
    ax.set_xlabel("% away from the true value"); ax.set_title("How wrong the management report was", loc="left"); ax.legend(frameon=False, loc="upper right")
    fig.tight_layout(); fig.savefig(OUT / "report_accuracy.png", dpi=130); plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(11, 3), sharey=True)
    for ax, (rid, (title, why)) in zip(axes, CAUSES.items()):
        d = months[months.rule_id == rid]
        ax.plot(range(12), d.failed_pct, color=BLUE, lw=2, marker="o", ms=5); ax.set_xticks(range(0, 12, 2), ["Jan", "Mar", "May", "Jul", "Sep", "Nov"])
        ax.set_title(f"{title}\n", loc="left", fontsize=11); ax.text(0, 1.03, why, transform=ax.transAxes, color=MUTED, fontsize=8.5); ax.grid(axis="y", color=GRID)
    axes[0].set_ylabel("% of records failing"); axes[0].set_ylim(0, 13)
    fig.tight_layout(); fig.savefig(OUT / "root_causes.png", dpi=130); plt.close(fig)


if __name__ == "__main__":
    build()
