from pathlib import Path
import pandas as pd
import numpy as np

from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error

# Load dataset
files = list(Path("storage/uploads").glob("*.csv"))
if not files:
    raise FileNotFoundError("No CSV file found in storage/uploads")

df = pd.read_csv(files[0])

# Prepare target and chronological order
df["Time"] = pd.to_datetime(df["Time"], errors="coerce")
df["27"] = pd.to_numeric(df["27"], errors="coerce")
df = df.dropna(subset=["Time", "27"]).copy()
df = df.sort_values("Time").reset_index(drop=True)

# Remove the previously identified zero pair
df = df.loc[~((df["25"] == 0) & (df["27"] == 0))].copy()

target = "27"
excluded = ["Time", "27", "Pass/Fail"]
top_k_values = [3, 5, 10, 20]

folds = [
    (0.60, 0.10),
    (0.70, 0.10),
    (0.80, 0.10),
    (0.90, 0.10),
]

results = []
selected_by_fold = {}

params = dict(
    n_estimators=100,
    max_depth=5,
    min_samples_leaf=10,
    random_state=42,
    n_jobs=-1
)

print("\n========== FEATURE COMPRESSION EXPERIMENT ==========")
print("Models: Full, Top 3, Top 5, Top 10, Top 20")

for fold_number, (train_fraction, test_fraction) in enumerate(folds, 1):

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
        if X_train[c].notna().any()
        and X_train[c].nunique(dropna=True) > 1
    ]

    X_train = X_train[valid_columns]
    X_test = X_test[valid_columns]

    y_train = train[target]
    y_test = test[target]

    # Fit imputer using training data only
    imputer = SimpleImputer(strategy="median")

    X_train = pd.DataFrame(
        imputer.fit_transform(X_train),
        columns=valid_columns,
        index=train.index
    )

    X_test = pd.DataFrame(
        imputer.transform(X_test),
        columns=valid_columns,
        index=test.index
    )

    # Train full model
    full_model = RandomForestRegressor(**params)
    full_model.fit(X_train, y_train)

    full_prediction = full_model.predict(X_test)
    full_mae = mean_absolute_error(y_test, full_prediction)

    # Select features from training model only
    importance = pd.Series(
        full_model.feature_importances_,
        index=valid_columns
    ).sort_values(ascending=False)

    print(f"\n========== FOLD {fold_number} ==========")
    print("Training records:", len(train))
    print("Testing records:", len(test))
    print("Available features:", len(valid_columns))
    print(f"Full model MAE: {full_mae:.5f}")

    results.append({
        "Fold": fold_number,
        "Model": "Full",
        "Features": len(valid_columns),
        "MAE": full_mae
    })

    for k in top_k_values:
        top_features = importance.head(min(k, len(valid_columns))).index.tolist()

        compact_model = RandomForestRegressor(**params)
        compact_model.fit(X_train[top_features], y_train)

        prediction = compact_model.predict(X_test[top_features])
        mae = mean_absolute_error(y_test, prediction)

        results.append({
            "Fold": fold_number,
            "Model": f"Top {k}",
            "Features": len(top_features),
            "MAE": mae
        })

        selected_by_fold[(fold_number, k)] = top_features

        print(f"Top {k} MAE: {mae:.5f}")

    print("Top 3 selected:", importance.head(3).index.tolist())

# Final comparison
result_df = pd.DataFrame(results)

summary = result_df.groupby("Model")["MAE"].agg(
    Average_MAE="mean",
    Worst_MAE="max",
    Best_MAE="min"
)

print("\n========== FINAL MODEL COMPARISON ==========")
print(summary.round(5).to_string())

print("\n========== INDIVIDUAL FOLD RESULTS ==========")
print(result_df.pivot(
    index="Fold",
    columns="Model",
    values="MAE"
).round(5).to_string())

print("\n========== SELECTED FEATURES ==========")
for fold in range(1, 5):
    for k in top_k_values:
        print(f"Fold {fold} Top {k}: {selected_by_fold[(fold, k)]}")

print("\n========== EXPERIMENT COMPLETE ==========")
