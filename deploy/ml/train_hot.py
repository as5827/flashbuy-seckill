# -*- coding: utf-8 -*-
"""
LightGBM 秒杀 SKU 热度预测（离线训练 → 在线预热闭环）
====================================================
输入：deploy/ml/sku_features.csv（由 deploy/spark/ml_export.py 从 DWS 导出）
输出：
  1) deploy/ml/pred_result.csv   预测结果 + 实际值（报告画"预测 vs 实际"曲线）
  2) Redis（127.0.0.1:6380）
       ml:hot:sku            ZSET，score = 预测次日成交单数（前 20 名即"最热 SKU"）
       ml:pred:{sku}         HASH，单 SKU 预测明细（含类目、预测值、实际值）
       ml:model:meta         HASH，模型指标（MAE/MAPE/训练行数/特征重要性 Top）
  3) deploy/ml/hot_skus.json     预热清单（给调度/运维看）

设计要点（对齐设计文档 10.3）：
  - 特征：当天曝光/加购/成交/GMV/加购率 + 近 3 日均值（热度斜率）+ 星期几
  - 标签：次日成交单数（回归）
  - 消融：LightGBM vs Ridge vs 随机森林，证明树模型 + 特征工程有效
  - 用时间切分而不是随机切分：避免"未来信息泄漏"

运行：python deploy/ml/train_hot.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FEATURE_CSV = os.path.join(HERE, "sku_features.csv")
PRED_CSV = os.path.join(HERE, "pred_result.csv")
HOT_JSON = os.path.join(HERE, "hot_skus.json")
REDIS_HOST = os.environ.get("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6380"))

FEATURES = ["category_code", "view_cnt", "cart_cnt", "paid_orders", "ctr", "gmv",
            "view_ma3", "cart_ma3", "paid_ma3", "dow"]
LABEL = "label_paid_next"


def mape(y_true, y_pred, eps=1.0):
    """MAPE：分母加 eps，避免标签为 0 时爆掉（本数据集不少 SKU 当天 0 成交）。"""
    return float(np.mean(np.abs(y_true - y_pred) / np.maximum(np.abs(y_true), eps)) * 100)


def load_data():
    dtypes = {
        "sku_id": "int64", "category": "category",
        "view_cnt": "int64", "cart_cnt": "int64", "paid_orders": "int64",
        "ctr": "float32", "gmv": "float32",
        "view_ma3": "float32", "cart_ma3": "float32", "paid_ma3": "float32",
        "dow": "int8", "label_paid_next": "float32", "dt": "str",
    }
    df = pd.read_csv(FEATURE_CSV, dtype=dtypes)
    df["category_code"] = df["category"].cat.codes.astype("int16")
    df = df.dropna(subset=[LABEL])
    return df


def time_split(df, test_days=7, min_rows=1000):
    """按日期切分：最后 N 个"有量"的日子做测试集，模拟"用历史预测未来"。

    生成器把 28 天大促窗口之外的日子留得很稀（年末几天只有个位数订单），
    直接取最后 3 天会得到 4 行的测试集，指标毫无意义；
    所以只把单日样本数 >= min_rows 的日期纳入测试窗口。
    """
    counts = df.groupby("dt").size()
    dense = counts[counts >= min_rows].index.sort_values()
    picked = list(dense[-test_days:]) if len(dense) else list(sorted(df["dt"].unique())[-3:])
    is_test = df["dt"].isin(set(picked))
    return df[~is_test], df[is_test], picked


def train_lightgbm(train, test):
    import lightgbm as lgb
    model = lgb.LGBMRegressor(
        n_estimators=400, learning_rate=0.05, num_leaves=31,
        min_child_samples=100, subsample=0.9, colsample_bytree=0.9,
        reg_lambda=2.0, random_state=42, n_jobs=4, verbose=-1,
    )
    model.fit(train[FEATURES], train[LABEL],
              eval_set=[(test[FEATURES], test[LABEL])],
              eval_metric="l1")
    return model


def train_baselines(train, test, sample=200000):
    """消融对比：Ridge（线性）与随机森林（树集成但无 boosting）。"""
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x_tr, y_tr = train[FEATURES], train[LABEL]
    out = {}

    ridge = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    ridge.fit(x_tr, y_tr)
    out["ridge"] = ridge

    # 随机森林在 160 万行上太慢，抽样 20 万行做公平对比（同一份特征）
    if len(x_tr) > sample:
        idx = np.random.RandomState(42).choice(len(x_tr), sample, replace=False)
        x_rf, y_rf = x_tr.iloc[idx], y_tr.iloc[idx]
    else:
        x_rf, y_rf = x_tr, y_tr
    rf = RandomForestRegressor(n_estimators=80, max_depth=14, n_jobs=4, random_state=42)
    rf.fit(x_rf, y_rf)
    out["random_forest"] = rf
    return out


def push_to_redis(pred_df, metrics, top_n=20):
    """把"最热 SKU 榜单"和"单 SKU 预测明细"写进 Redis，形成预热闭环。"""
    try:
        import redis
    except ImportError:
        print("[Redis] 未安装 redis-py，跳过在线预热写入")
        return None
    r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    r.ping()

    # 按 SKU 聚合测试期预测值（等价于"下一场活动"的热度排序）
    grp = (pred_df.groupby(["sku_id", "category"], observed=True)
           .agg(pred=("pred", "mean"), actual=(LABEL, "mean"),
                view_cnt=("view_cnt", "mean"), cart_cnt=("cart_cnt", "mean"),
                ctr=("ctr", "mean"))
           .reset_index()
           .sort_values("pred", ascending=False))
    latest_day = pred_df["dt"].max()

    pipe = r.pipeline()
    pipe.delete("ml:hot:sku")
    for _, row in grp.head(top_n).iterrows():
        sku = int(row["sku_id"])
        pipe.zadd("ml:hot:sku", {str(sku): float(round(row["pred"], 4))})
        pipe.hset(f"ml:pred:{sku}", mapping={
            "sku_id": sku,
            "category": str(row["category"]),
            "pred_next_paid": round(float(row["pred"]), 4),
            "actual_next_paid": round(float(row["actual"]), 4),
            "view_cnt": int(row["view_cnt"]),
            "cart_cnt": int(row["cart_cnt"]),
            "ctr": round(float(row["ctr"]), 6),
            "base_date": latest_day,
        })
        pipe.expire(f"ml:pred:{sku}", 7 * 86400)
    pipe.hset("ml:model:meta", mapping={
        "mae": metrics["lightgbm"]["mae"],
        "mape": metrics["lightgbm"]["mape"],
        "train_rows": metrics["train_rows"],
        "test_rows": metrics["test_rows"],
        "top_features": json.dumps(metrics["feature_importance"][:5], ensure_ascii=False),
        "base_date": latest_day,
    })
    pipe.execute()
    print(f"[Redis] 已写入 ml:hot:sku（Top{top_n}）+ {top_n} 个 ml:pred:* 明细")
    return grp.head(top_n)


def main():
    if not os.path.exists(FEATURE_CSV):
        sys.exit(f"缺少特征文件 {FEATURE_CSV}，先跑 deploy/spark/ml_export.py")

    print("[1/5] 读取特征 ...")
    df = load_data()
    train, test, test_days = time_split(df)
    print(f"      训练 {len(train):,} 行 / 测试 {len(test):,} 行")
    print(f"      测试日：{test_days[0]} ~ {test_days[-1]}（共 {len(test_days)} 天）")

    print("[2/5] 训练 LightGBM ...")
    model = train_lightgbm(train, test)
    metrics = {"train_rows": int(len(train)), "test_rows": int(len(test)), "models": {}}

    pred = model.predict(test[FEATURES])
    y = test[LABEL].values
    metrics["models"]["lightgbm"] = {
        "mae": round(float(np.mean(np.abs(y - pred))), 4),
        "rmse": round(float(np.sqrt(np.mean((y - pred) ** 2))), 4),
        "mape": round(mape(y, pred), 2),
    }
    metrics["lightgbm"] = metrics["models"]["lightgbm"]

    # 业务基线：直接拿"当天成交单数"当预测（运营最朴素的拍脑袋做法），
    # 模型真正的对手是它，而不是 0 预测
    naive = test["paid_orders"].values.astype(float)
    metrics["models"]["naive_yesterday"] = {
        "mae": round(float(np.mean(np.abs(y - naive))), 4),
        "rmse": round(float(np.sqrt(np.mean((y - naive) ** 2))), 4),
        "mape": round(mape(y, naive), 2),
    }

    print("[3/5] 消融对比（Ridge / 随机森林）...")
    try:
        baselines = train_baselines(train, test)
        for name, m in baselines.items():
            p = m.predict(test[FEATURES])
            metrics["models"][name] = {
                "mae": round(float(np.mean(np.abs(y - p))), 4),
                "rmse": round(float(np.sqrt(np.mean((y - p) ** 2))), 4),
                "mape": round(mape(y, p), 2),
            }
    except Exception as exc:  # 消融失败不影响主流程
        print(f"      消融对比跳过：{exc}")

    importance = sorted(
        [{"feature": f, "gain": float(g)} for f, g in zip(FEATURES, model.feature_importances_)],
        key=lambda x: -x["gain"])
    metrics["feature_importance"] = importance

    print("[4/5] 导出预测结果 ...")
    pred_df = test[["sku_id", "category", "dt", "view_cnt", "cart_cnt", "ctr", LABEL]].copy()
    pred_df["pred"] = model.predict(test[FEATURES]).round(4)

    # 预热真正需要的是"排序对不对"：数值 MAE 受每日随机波动主导，
    # 而 Top20 榜单命中率与 Spearman 秩相关才决定缓存预热是否押中热点 SKU
    rho, hit = [], []
    for _, g in pred_df.groupby("dt"):
        if len(g) < 50:
            continue
        rho.append(g["pred"].corr(g[LABEL], method="spearman"))
        p20 = set(g.nlargest(20, "pred")["sku_id"])
        a20 = set(g.nlargest(20, LABEL)["sku_id"])
        hit.append(len(p20 & a20) / 20)
    metrics["ranking"] = {
        "spearman_mean": round(float(np.mean(rho)), 4),
        "precision_at_20": round(float(np.mean(hit)), 4),
    }
    pred_df.to_csv(PRED_CSV, index=False)
    print(f"      → {PRED_CSV}")

    print("[5/5] 写 Redis 预热清单 ...")
    top = push_to_redis(pred_df, metrics)
    if top is not None:
        hot = top[["sku_id", "category", "pred", "actual", "view_cnt", "cart_cnt"]]
        hot.to_json(HOT_JSON, orient="records", force_ascii=False, indent=2)
        print(f"      → {HOT_JSON}（Top{len(hot)} 最热 SKU）")

    print("\n===== 模型指标 =====")
    for name, m in metrics["models"].items():
        print(f"  {name:14s} MAE={m['mae']:.4f}  RMSE={m['rmse']:.4f}  MAPE={m['mape']:.2f}%")
    print("===== 特征重要性 Top5 =====")
    for item in importance[:5]:
        print(f"  {item['feature']:14s} gain={item['gain']:.1f}")
    print("===== 榜单质量（预热真正关心的指标）=====")
    print(f"  Spearman 秩相关 = {metrics['ranking']['spearman_mean']:.4f}")
    print(f"  Top20 命中率    = {metrics['ranking']['precision_at_20'] * 100:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
