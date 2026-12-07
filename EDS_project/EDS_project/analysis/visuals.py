"""6. VISUALIZE: 3 static graphs plus a heatmap (Matplotlib) and 2 Plotly HTML animations."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")            # no GUI needed inside Flask
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go


def _u(cfg, col):
    return f"{col}" if "[" in col else f"{col} [{cfg['units'].get(col, '')}]"


def make_static_graphs(df, cfg, out):
    out = Path(out)
    x, y, g = cfg["x_col"], cfg["y_col"], cfg["group_col"]

    # Graph 1 - histogram: "How is y distributed and does it have a long tail?"
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.hist(df[y], bins=30, color="#1f77b4", edgecolor="white")
    ax.axvline(df[y].mean(), color="red", ls="--", label=f"Mean = {df[y].mean():.2f}")
    ax.axvline(df[y].median(), color="green", ls="-", label=f"Median = {df[y].median():.2f}")
    ax.set(title=f"Distribution of {y} (n={len(df)})", xlabel=_u(cfg, y), ylabel="Frequency")
    ax.legend(); fig.tight_layout(); fig.savefig(out / "graph1_histogram.png", dpi=150); plt.close(fig)

    # Graph 2 - boxplot: "Do the comparison groups differ in y?"
    fig, ax = plt.subplots(figsize=(7, 4.2))
    data = [df[df[g] == k][y] for k in cfg["groups"]]
    ax.boxplot(data, tick_labels=[f"{k}\n(n={len(d)})" for k, d in zip(cfg["groups"], data)], showmeans=True)
    ax.set(title=f"{y} by {g}", xlabel=g, ylabel=_u(cfg, y)); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(out / "graph2_boxplot.png", dpi=150); plt.close(fig)

    # Graph 3 - scatter + trend: "How are x and y related?"
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for k in cfg["groups"]:
        s = df[df[g] == k]
        ax.scatter(s[x], s[y], s=10, alpha=.5, label=f"{g}={k}")
    slope, icpt = np.polyfit(df[x], df[y], 1)
    xs = np.linspace(df[x].min(), df[x].max(), 100)
    ax.plot(xs, slope * xs + icpt, "k--", label="Linear trend")
    ax.set(title=f"{y} vs {x}", xlabel=_u(cfg, x), ylabel=_u(cfg, y)); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(out / "graph3_scatter.png", dpi=150); plt.close(fig)

    # Graph 4 (bonus) - correlation heatmap
    cols = cfg["numeric_cols"]
    corr = np.corrcoef(df[cols].to_numpy(float).T)
    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=30, ha="right"); ax.set_yticks(range(len(cols)), cols)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr[i, j]:.2f}", ha="center", va="center")
    fig.colorbar(im, label="Pearson r"); ax.set_title("Correlation matrix")
    fig.tight_layout(); fig.savefig(out / "graph4_heatmap.png", dpi=150); plt.close(fig)


def _controls(fig, labels, prefix):
    fig.update_layout(
        updatemenus=[dict(type="buttons", showactive=False, x=0.0, y=-0.18, buttons=[
            dict(label="▶ Play", method="animate",
                 args=[None, {"frame": {"duration": 400, "redraw": True}, "fromcurrent": True}]),
            dict(label="⏸ Pause", method="animate",
                 args=[[None], {"frame": {"duration": 0, "redraw": False}, "mode": "immediate"}])])],
        sliders=[dict(currentvalue={"prefix": prefix}, pad={"t": 60}, steps=[
            dict(method="animate", label=str(l),
                 args=[[str(l)], {"mode": "immediate", "frame": {"duration": 0, "redraw": True}}]) for l in labels])])


def make_animations(df, cfg, out):
    out = Path(out)
    x, y, g = cfg["x_col"], cfg["y_col"], cfg["group_col"]

    # Animation 1 - cumulative observation reveal (frame variable = number of observations shown)
    order = cfg.get("time_col") or cfg.get("order_col")
    d = df.sort_values(order) if order in df.columns else df
    xv, yv = d[x].to_numpy(float), d[y].to_numpy(float)
    n = len(d)
    steps = sorted(set(np.linspace(max(1, n // 30), n, 30).astype(int).tolist()))
    padx, pady = (xv.max() - xv.min()) * .05, (yv.max() - yv.min()) * .05
    frames = [go.Frame(name=str(k), data=[go.Scatter(x=xv[:k], y=yv[:k], mode="markers",
                                                     marker=dict(size=5, opacity=.6, color="#1f77b4"))]) for k in steps]
    fig = go.Figure(data=[go.Scatter(x=xv[:steps[0]], y=yv[:steps[0]], mode="markers")], frames=frames)
    fig.update_layout(title=f"Cumulative reveal: {y} vs {x} (frames = observations, sorted by {order})",
                      xaxis=dict(title=_u(cfg, x), range=[xv.min() - padx, xv.max() + padx]),
                      yaxis=dict(title=_u(cfg, y), range=[yv.min() - pady, yv.max() + pady]), height=520)
    _controls(fig, steps, "Observations shown: ")
    fig.write_html(out / "animation1_cumulative.html", include_plotlyjs=True, full_html=True)

    # Animation 2 - distribution of y by comparison group across bins of x (frame variable = x bin)
    edges = np.unique(np.quantile(df[x], np.linspace(0, 1, 6)))
    hist_edges = np.histogram_bin_edges(df[y], bins=20)
    centers = (hist_edges[:-1] + hist_edges[1:]) / 2
    frames, ymax, labels = [], 0, []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        m = (df[x] >= lo) & ((df[x] <= hi) if i == len(edges) - 2 else (df[x] < hi))
        label = f"{lo:.0f}-{hi:.0f}"
        labels.append(label)
        traces = []
        for k in cfg["groups"]:
            cnt, _ = np.histogram(df.loc[m & (df[g] == k), y], bins=hist_edges)
            ymax = max(ymax, cnt.max() if len(cnt) else 0)
            traces.append(go.Bar(x=centers, y=cnt, name=f"{g}={k}"))
        frames.append(go.Frame(name=label, data=traces))
    fig = go.Figure(data=frames[0].data, frames=frames)
    fig.update_layout(title=f"Distribution of {y} by {g} across {x} ranges (frame = {x} bin)",
                      barmode="group", xaxis=dict(title=_u(cfg, y), range=[hist_edges[0], hist_edges[-1]]),
                      yaxis=dict(title="Count", range=[0, ymax * 1.1 + 1]), height=520)
    _controls(fig, labels, f"{x} range: ")
    fig.write_html(out / "animation2_distribution.html", include_plotlyjs=True, full_html=True)
