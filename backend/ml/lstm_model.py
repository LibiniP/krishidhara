"""LSTM model for the irrigation decision (the project document lists LSTM as a model to train).

An LSTM reads a SEQUENCE. Here each example is the last 5 readings of one field (the current reading plus the 4 before it,
only the past is used) and the answer is "irrigate or not" for the latest reading. It is compared with the other models and
tracked in MLflow, but the app keeps serving Gradient Boosting: the server's predictor takes one set of readings, not a history.

Needs TensorFlow:  pip install tensorflow   (train_model.py skips the LSTM if it is not installed)
"""
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score

WINDOW, SEED = 5, 42


def train_lstm(df: pd.DataFrame, features: list, cat: list, num: list, epochs: int = 25):
    """df: the full dataset (needs field_id, timestamp, irrigation_required). Train = years up to 2022, test = after.
    Returns {"model", "scores", "params", "history"}."""
    import tensorflow as tf
    from tensorflow import keras

    tf.keras.utils.set_random_seed(SEED)
    df = df.sort_values(["field_id", "timestamp"]).reset_index(drop=True)
    is_train = (df.timestamp.dt.year <= 2022).to_numpy()

    x = pd.get_dummies(df[features], columns=cat).astype("float32")
    mu, sd = x.loc[is_train, num].mean(), x.loc[is_train, num].std().replace(0, 1)   # scale with TRAINING statistics only
    x[num] = (x[num] - mu) / sd
    x = x.to_numpy(dtype="float32")

    start = df.groupby("field_id").cumcount().to_numpy()          # how many earlier readings this field has
    seq = np.zeros((len(df), WINDOW, x.shape[1]), dtype="float32")
    for i in range(len(df)):
        # the last WINDOW readings of the same field; if there are fewer, the first reading is repeated
        seq[i] = x[[max(i - k, i - start[i]) for k in range(WINDOW - 1, -1, -1)]]
    y = df.irrigation_required.to_numpy(dtype="float32")

    tr = np.where(is_train)[0]
    tr = tr[np.argsort(df.timestamp.to_numpy()[tr])]
    cut = int(len(tr) * 0.85)                                      # the last 15% of the training years check when to stop
    fit_i, val_i = tr[:cut], tr[cut:]

    model = keras.Sequential([
        keras.layers.Input((WINDOW, x.shape[1])),
        keras.layers.LSTM(32),
        keras.layers.Dropout(0.2),
        keras.layers.Dense(16, activation="relu"),
        keras.layers.Dense(1, activation="sigmoid"),
    ])
    model.compile(optimizer=keras.optimizers.Adam(1e-3), loss="binary_crossentropy")
    history = model.fit(seq[fit_i], y[fit_i], validation_data=(seq[val_i], y[val_i]), epochs=epochs, batch_size=64, verbose=0,
                        callbacks=[keras.callbacks.EarlyStopping(patience=4, restore_best_weights=True)])

    prob = model.predict(seq[~is_train], verbose=0).ravel()
    pred = (prob >= 0.5).astype(int)
    y_te = y[~is_train].astype(int)
    scores = {"accuracy": float(accuracy_score(y_te, pred)), "f1": float(f1_score(y_te, pred)),
              "roc_auc": float(roc_auc_score(y_te, prob)), "recall": float(recall_score(y_te, pred)),
              "precision": float(precision_score(y_te, pred))}
    params = {"model": "LSTM (Keras)", "window": WINDOW, "units": 32, "dropout": 0.2, "epochs_run": len(history.history["loss"])}
    return {"model": model, "scores": scores, "params": params, "history": history.history}
