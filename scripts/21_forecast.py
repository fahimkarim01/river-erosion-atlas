"""Can past satellite history predict next monsoon's erosion hotspots? Rolling-origin, temporal holdout."""
import sys, json, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score as ap, roc_auc_score as auc
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from rea.config import *
from rea.pipeline import run
from rea.forecast import cell_table, FEATS, CELL_PX

water, valid, tf, thr, dates, corr, tr = run()
df = cell_table(water, tr, YEARS)
lab = df[df.y.notna()]
print("cells", len(df), "labelled rows", len(lab)); print(lab.groupby("year").agg(n=("y", "size"), base=("y", "mean"), eroded_px=("eroded_frac", lambda s: (s * CELL_PX).sum())).round(3))

def recall_area(g, s, budget=0.10):
    k = max(int(len(g) * budget), 1); top = np.argsort(-s)[:k]
    tot = (g.eroded_frac.to_numpy()).sum()
    return float(g.eroded_frac.to_numpy()[top].sum() / tot) if tot > 0 else np.nan
def recall_cells(g, s, budget=0.10):
    k = max(int(len(g) * budget), 1); top = np.argsort(-s)[:k]
    return float(g.y.to_numpy()[top].sum() / max(g.y.sum(), 1))

res = []
allp = []
for yr in range(2021, 2026):
    train = lab[lab.year <= yr - 1]; test = lab[lab.year == yr].reset_index(drop=True)
    scores = {"random": np.random.default_rng(yr).random(len(test)),
              "last_year_erosion": test.e1.to_numpy(),
              "closeness_to_water": -test.dmin.to_numpy(),
              "cumulative_erosion": test.ecum.to_numpy()}
    cols_all = FEATS
    m = LGBMClassifier(n_estimators=200, learning_rate=0.04, num_leaves=8, min_child_samples=40, subsample=0.8, subsample_freq=1,
                       colsample_bytree=0.8, reg_lambda=5, random_state=3, n_jobs=4, verbose=-1).fit(train[cols_all], train.y.astype(int))
    scores["lightgbm"] = m.predict_proba(test[cols_all])[:, 1]
    lr_cols = [c for c in cols_all if c != "e2"]
    lr = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=1000)).fit(train[lr_cols].fillna(0), train.y.astype(int))
    scores["logistic"] = lr.predict_proba(test[lr_cols].fillna(0))[:, 1]
    allp.append(test[["year", "row", "col", "y"]].assign(lightgbm=scores["lightgbm"], last_year_erosion=scores["last_year_erosion"], closeness_to_water=scores["closeness_to_water"]))
    for k, s in scores.items():
        res.append(dict(test_year=yr, model=k, n=len(test), base_rate=test.y.mean(), ap=ap(test.y, s), auc=auc(test.y, s),
                        top10_cells_hit=recall_cells(test, s), top10_area_captured=recall_area(test, s)))
R = pd.DataFrame(res)
summ = R.groupby("model").agg(ap=("ap", "mean"), auc=("auc", "mean"), top10_cells_hit=("top10_cells_hit", "mean"), top10_area_captured=("top10_area_captured", "mean"),
                              base=("base_rate", "mean")).sort_values("ap", ascending=False)
print(summ.round(3)); print(R.pivot(index="model", columns="test_year", values="ap").round(3))
R.to_csv(RESULTS / "forecast_backtest.csv", index=False)

# paired spatial-block bootstrap (10x10 cells = 5 km blocks) of AP differences, pooled over test years
P = pd.concat(allp, ignore_index=True); P["blk"] = (P.row // 10).astype(str) + "_" + (P.col // 10).astype(str)
groups = {b: g.index.to_numpy() for b, g in P.groupby("blk")}; keys = np.array(list(groups)); rng = np.random.default_rng(5)
def boot(a, b, n=400):
    d = []
    for _ in range(n):
        idx = np.concatenate([groups[k] for k in rng.choice(keys, len(keys), replace=True)])
        yy = P.y.to_numpy()[idx]
        if yy.sum() == 0: continue
        d.append(ap(yy, P[a].to_numpy()[idx]) - ap(yy, P[b].to_numpy()[idx]))
    d = np.array(d); return dict(a=a, b=b, diff=float(ap(P.y, P[a]) - ap(P.y, P[b])), lo=float(np.percentile(d, 2.5)), hi=float(np.percentile(d, 97.5)))
boots = [boot("lightgbm", "last_year_erosion"), boot("lightgbm", "closeness_to_water")]
print(boots)
# permutation-free importance from the last model
imp = pd.Series(m.feature_importances_, index=cols_all).sort_values(ascending=False); print(imp.to_dict())
json.dump(dict(summary=summ.reset_index().to_dict("records"), per_year=R.to_dict("records"), importance=imp.to_dict(), bootstrap=boots), open(RESULTS / "forecast.json", "w"), indent=1)

# final forecast: features at dry season 2026 -> monsoon 2027
final_train = lab
fm = LGBMClassifier(n_estimators=200, learning_rate=0.04, num_leaves=8, min_child_samples=40, subsample=0.8, subsample_freq=1,
                    colsample_bytree=0.8, reg_lambda=5, random_state=3, n_jobs=4, verbose=-1).fit(final_train[FEATS], final_train.y.astype(int))
now = df[df.year == 2026].copy()
now["risk"] = fm.predict_proba(now[FEATS])[:, 1]
now.to_pickle(RESULTS / "forecast_now.pkl")
print("forecast cells", len(now), "mean risk", now.risk.mean().round(3), "top 5%:", now.risk.quantile(.95).round(3))
