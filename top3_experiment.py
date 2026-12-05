from pathlib import Path
import pandas as pd
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error

files = list(Path("storage/uploads").glob("*.csv"))
if not files:
    raise FileNotFoundError("No CSV file found in storage/uploads")

df = pd.read_csv(files[0])

df["Time"] = pd.to_datetime(df["Time"], errors="coerce")
df["27"] = pd.to_numeric(df["27"], errors="coerce")
df = df.dropna(subset=["Time", "27"])
df = df.sort_values("Time").reset_index(drop=True)

df = df.loc[~((df["25"] == 0) & (df["27"] == 0))].copy()

target = "27"
excluded = ["Time", "27", "Pass/Fail"]

folds = [(0.60, 0.10), (0.70, 0.10), (0.80, 0.10), (0.90, 0.10)]

full_scores = []
compact_scores = []
selected_features = []

print("\n========== TOP 3 FEATURE EXPERIMENT ==========")

for fold, (train_fraction, test_fraction) in enumerate(folds, 1):
    train_end = int(len(df) * train_fraction)
    test_end = min(len(df), int(len(df) * (train_fraction + test_fraction)))

    train = df.iloc[:train_end].copy()
    test = df.iloc[train_end:test_end].copy()

    candidate_columns = [
        c for c in df.columns
        if c not in excluded
        and pd.api.types.is_numeric_dtype(df[c])
    ]

    X_train = train[candidate_columns].replace([np.inf, -np.inf], np.nan)
    X_test = test[candidate_columns].replace([np.inf, -np.inf], np.nan)

    valid_columns = [
        c for c in candidate_columns
        if X_train[c].notna().any() and X_train[c].nunique(dropna=True) > 1
    ]

    X_train = X_train[valid_columns]
    X_test = X_test[valid_columns]

    y_train = train[target]
    y_test = test[target]

    imputer = SimpleImputer(strategy="median")
    X_train_array = imputer.fit_transform(X_train)
    X_test_array = imputer.transform(X_test)

    X_train = pd.DataFrame(
        X_train_array, columns=valid_columns, index=train.index
    )
    X_test = pd.DataFrame(
        X_test_array, columns=valid_columns, index=test.index
    )

    params = dict(
        n_estimators=100,
        max_depth=5,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1
    )

    full_model = RandomForestRegressor(**params)
    full_model.fit(X_train, y_train)

    full_prediction = full_model.predict(X_test)
    full_mae = mean_absolute_error(y_test, full_prediction)

    importance = pd.Series(
        full_model.feature_importances_,
        index=valid_columns
    ).sort_values(ascending=False)

    top_features = importance.head(3).index.tolist()
    selected_features.append(top_features)

    compact_model = RandomForestRegressor(**params)
    compact_model.fit(X_train[top_features], y_train)

    # IMPORTANT: prediction uses exactly the same three columns as training.
    compact_prediction = compact_model.predict(X_test[top_features])
    compact_mae = mean_absolute_error(y_test, compact_prediction)

    full_scores.append(full_mae)
    compact_scores.append(compact_mae)

    print(f"\nFOLD {fold}")
    print("Training records:", len(train))
    print("Testing records:", len(test))
    print("Selected top 3 features:", top_features)
    print(f"Full model MAE: {full_mae:.5f}")
    print(f"Top 3 model MAE: {compact_mae:.5f}")

print("\n========== FINAL SUMMARY ==========")
print(f"Average full model MAE: {np.mean(full_scores):.5f}")
print(f"Average top 3 model MAE: {np.mean(compact_scores):.5f}")
print(f"Worst full model MAE: {np.max(full_scores):.5f}")
print(f"Worst top 3 model MAE: {np.max(compact_scores):.5f}")

print("\n========== FEATURE SELECTION BY FOLD ==========")
for i, features in enumerate(selected_features, 1):
    print(f"Fold {i}: {features}")

print("\n========== EXPERIMENT COMPLETE ==========")
