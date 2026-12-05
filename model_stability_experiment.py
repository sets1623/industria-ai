from pathlib import Path
import pandas as pd
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error

files = list(Path("storage/uploads").glob("*.csv"))
if not files:
    raise FileNotFoundError("No CSV found in storage/uploads")

df = pd.read_csv(files[0])

df["Time"] = pd.to_datetime(df["Time"], errors="coerce")
df["27"] = pd.to_numeric(df["27"], errors="coerce")

df = df.dropna(subset=["Time", "27"])
df = df.sort_values("Time").reset_index(drop=True)

df = df.loc[~((df["25"] == 0) & (df["27"] == 0))].copy()

excluded = ["Time", "27", "Pass/Fail"]
seeds = [7, 21, 42, 77, 123]
folds = [(0.60, 0.10), (0.70, 0.10), (0.80, 0.10), (0.90, 0.10)]

results = []
feature_frequency = {}

print("\n========== RANDOM FOREST STABILITY EXPERIMENT ==========")

for fold_number, (train_fraction, test_fraction) in enumerate(folds, 1):

    train_end = int(len(df) * train_fraction)
    test_end = min(len(df), int(len(df) * (train_fraction + test_fraction)))

    train = df.iloc[:train_end]
    test = df.iloc[train_end:test_end]

    candidates = [
        c for c in df.columns
        if c not in excluded and pd.api.types.is_numeric_dtype(df[c])
    ]

    X_train = train[candidates].replace([np.inf, -np.inf], np.nan)
    X_test = test[candidates].replace([np.inf, -np.inf], np.nan)

    valid = [
        c for c in candidates
        if X_train[c].notna().any()
        and X_train[c].nunique(dropna=True) > 1
    ]

    X_train = X_train[valid]
    X_test = X_test[valid]

    imputer = SimpleImputer(strategy="median")

    X_train = pd.DataFrame(
        imputer.fit_transform(X_train),
        columns=valid,
        index=train.index
    )

    X_test = pd.DataFrame(
        imputer.transform(X_test),
        columns=valid,
        index=test.index
    )

    y_train = train["27"]
    y_test = test["27"]

    print(f"\n========== FOLD {fold_number} ==========")

    for seed in seeds:

        params = dict(
            n_estimators=100,
            max_depth=5,
            min_samples_leaf=10,
            random_state=seed,
            n_jobs=-1
        )

        full = RandomForestRegressor(**params)
        full.fit(X_train, y_train)

        full_pred = full.predict(X_test)
        full_mae = mean_absolute_error(y_test, full_pred)

        importance = pd.Series(
            full.feature_importances_,
            index=valid
        ).sort_values(ascending=False)

        top10 = importance.head(10).index.tolist()

        for feature in top10:
            feature_frequency[feature] = feature_frequency.get(feature, 0) + 1

        compact = RandomForestRegressor(**params)
        compact.fit(X_train[top10], y_train)

        compact_pred = compact.predict(X_test[top10])
        compact_mae = mean_absolute_error(y_test, compact_pred)

        results.append({
            "Fold": fold_number,
            "Seed": seed,
            "Full_MAE": full_mae,
            "Top10_MAE": compact_mae
        })

        print(
            f"Seed {seed}: "
            f"Full MAE={full_mae:.5f} | "
            f"Top10 MAE={compact_mae:.5f}"
        )

result = pd.DataFrame(results)

print("\n========== OVERALL STABILITY SUMMARY ==========")

for model in ["Full_MAE", "Top10_MAE"]:
    print(
        f"{model}: "
        f"Average={result[model].mean():.5f} | "
        f"Worst={result[model].max():.5f} | "
        f"Best={result[model].min():.5f} | "
        f"Std={result[model].std():.5f}"
    )

print("\n========== RESULTS BY FOLD ==========")
print(
    result.groupby("Fold")[["Full_MAE", "Top10_MAE"]]
    .mean().round(5).to_string()
)

print("\n========== TOP 15 FEATURE SELECTION FREQUENCY ==========")
for feature, count in sorted(
    feature_frequency.items(),
    key=lambda item: item[1],
    reverse=True
)[:15]:
    print(f"Feature {feature}: selected {count}/20 times")

print("\n========== EXPERIMENT COMPLETE ==========")
