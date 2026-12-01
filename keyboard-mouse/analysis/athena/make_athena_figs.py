import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

fp = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
fm.fontManager.addfont(fp)
plt.rcParams["font.family"] = fm.FontProperties(fname=fp).get_name()
plt.rcParams["axes.unicode_minus"] = False

BLUE = "#3b6fb5"
BLUEL = "#dbeafe"
EDGE = "#2c4f80"

# ---- fig_athena_dup : 중복 퍼널 ----
fig, ax = plt.subplots(figsize=(7.2, 3.1))
labels = ["전체 레코드", "고유 (사용자·분)", "중복 레코드"]
vals = [140560, 32682, 107878]
colors = [BLUEL, BLUE, "#9db8dd"]
bars = ax.barh(labels[::-1], vals[::-1], color=colors[::-1], edgecolor=EDGE, linewidth=0.8)
for b, v in zip(bars, vals[::-1]):
    ax.text(v + 1500, b.get_y() + b.get_height()/2, f"{v:,}", va="center", fontsize=11, color="#222")
ax.set_xlim(0, 160000)
ax.set_title("Athena 중복 조회 — 전체 140,560건 중 76.7%가 중복 (분당 최대 421건)", fontsize=11.5, pad=10)
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(length=0)
plt.tight_layout()
plt.savefig("figs/fig_athena_dup.png", dpi=170, bbox_inches="tight")
plt.close()

# ---- fig_athena_flags : 품질 플래그 ----
flags = [
    ("partial_timing / unverified_calc", 140560, 100.0),
    ("partial_dynamics (리듬 부분계산)", 45828, 32.6),
    ("overlapping_start (창 겹침)", 37601, 26.8),
    ("ambiguous_wd (모호 창)", 37254, 26.5),
    ("missing_or_unmatched_wd (매칭실패)", 8574, 6.1),
]
fig, ax = plt.subplots(figsize=(7.4, 3.2))
names = [f[0] for f in flags][::-1]
pct = [f[2] for f in flags][::-1]
cnt = [f[1] for f in flags][::-1]
bars = ax.barh(names, pct, color=BLUE, edgecolor=EDGE, linewidth=0.8)
for b, p, c in zip(bars, pct, cnt):
    ax.text(p + 1.5, b.get_y() + b.get_height()/2, f"{p:.1f}%  ({c:,})", va="center", fontsize=10, color="#222")
ax.set_xlim(0, 118)
ax.set_xlabel("해당 플래그가 붙은 레코드 비율 (%)", fontsize=10)
ax.set_title("Athena 품질 플래그 분포 — 전체가 '타이밍 불완전·계산 미검증'", fontsize=11.5, pad=10)
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(length=0)
plt.tight_layout()
plt.savefig("figs/fig_athena_flags.png", dpi=170, bbox_inches="tight")
plt.close()

# ---- fig_athena_users : 사용자별 편중 + 역상관 ----
users = ["B83C", "6E59", "3394", "D7C1", "B5B6", "2B8E", "EB17", "C39C"]
nwin = [47428, 42113, 41584, 6347, 1667, 1268, 107, 46]
typ = [3.1, 1.7, 1.8, 1.6, 3.7, 6.7, 26.7, 21.8]

fig, ax1 = plt.subplots(figsize=(7.6, 3.5))
x = range(len(users))
b = ax1.bar(x, nwin, color=BLUE, edgecolor=EDGE, linewidth=0.8, width=0.62, label="창 수 (n_windows)")
ax1.set_ylabel("창 수 (n_windows)", fontsize=10, color=EDGE)
ax1.set_yscale("log")
ax1.set_ylim(20, 120000)
ax1.set_xticks(list(x))
ax1.set_xticklabels([f"CP-{u}" for u in users], fontsize=8.5, rotation=20)
ax1.tick_params(axis="y", labelcolor=EDGE)
for xi, v in zip(x, nwin):
    ax1.text(xi, v*1.15, f"{v:,}", ha="center", fontsize=8, color="#333")

ax2 = ax1.twinx()
ax2.plot(x, typ, "o-", color="#c0392b", linewidth=1.8, markersize=6, label="평균 타이핑 (avg_typing)")
ax2.set_ylabel("평균 타이핑 (keystrokes/창)", fontsize=10, color="#c0392b")
ax2.tick_params(axis="y", labelcolor="#c0392b")
ax2.set_ylim(0, 32)

ax1.set_title("Athena 사용자별 분포 — 상위 3명이 창의 93%, 그러나 타이핑은 최저 (역상관)", fontsize=11, pad=10)
ax1.spines[["top"]].set_visible(False)
ax2.spines[["top"]].set_visible(False)
lines1, lab1 = ax1.get_legend_handles_labels()
lines2, lab2 = ax2.get_legend_handles_labels()
ax1.legend(lines1 + lines2, lab1 + lab2, loc="upper right", fontsize=8.5, framealpha=0.9)
plt.tight_layout()
plt.savefig("figs/fig_athena_users.png", dpi=170, bbox_inches="tight")
plt.close()

print("saved: fig_athena_dup, fig_athena_flags, fig_athena_users")
