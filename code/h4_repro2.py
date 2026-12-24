"""H4 support (PREREG_BCB.md), read-only: reproduce three remaining cases outside the harness. Run per venv."""
import random, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

print("pandas", pd.__version__, "python", sys.version.split()[0])

# BigCodeBench/462 reference code, test_case_8 seeds
for seed in (123, 124, 42):
    random.seed(seed)
    cats = ["a", "b", "c", "d", "e"]
    df = pd.DataFrame({"Category": [cats[random.randint(0, 4)] for _ in range(100)], "Value": [random.randint(1, 100) for _ in range(100)]})
    vc = df["Category"].value_counts()
    print("462 seed", seed, list(zip(vc.index.tolist(), vc.tolist())), "| object:", df["Category"].astype(object).value_counts().index.tolist())

# BigCodeBench/1031: tie order among top-30 counts
random.seed(0)
import string
data = ["".join(random.choices(string.ascii_lowercase, k=3)) for _ in range(1000)]
vc = pd.DataFrame(data, columns=["String"])["String"].value_counts()
print("1031 top10", list(zip(vc.index[:10].tolist(), vc.tolist()[:10])), "| object top10:", pd.Series(data, dtype=object).value_counts().index[:10].tolist())

# BigCodeBench/167: stacked barh with zero-width segments
for seed in range(4):
    random.seed(seed)
    labels = [f"Type{i + 1}" for i in range(10)]
    data = pd.DataFrame({l: [random.randint(0, 100) for _ in range(10)] for l in labels})
    fig, ax = plt.subplots()
    data.plot(kind="barh", stacked=True, ax=ax)
    zero_patches = [(round(p.get_x(), 1), round(p.get_y(), 2)) for p in ax.patches if p.get_width() == 0]
    print("167 seed", seed, "zeros in data:", int((data == 0).sum().sum()), "zero-width patches at (x,y):", zero_patches)
    plt.close("all")

# BigCodeBench/1043 (dsc33 code path): order of extra categories
CATEGORIES = ["A", "B", "C", "D", "E"]
data_list = ["A", "B", "C", "D", "E", "F", "G"]
extra = list(set(data_list) - set(CATEGORIES))
cc = pd.Series(data_list).value_counts()
fig, ax = plt.subplots()
ax.bar(CATEGORIES + extra, cc.reindex(CATEGORIES + extra, fill_value=0), width=0.8, align="center")
fig.canvas.draw()
print("1043 extra (python set order):", extra, "| xticks:", [t.get_text() for t in ax.get_xticklabels()], "| value_counts index:", cc.index.tolist())
