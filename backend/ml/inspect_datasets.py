
import pandas as pd
import os

# Folder containing the downloaded datasets
DATA_FOLDER = "data/raw"

files = [
    "india_crop_dataset.csv",
    "india_data_dictionary.csv",
    "usda_daily_waterbalance.csv",
    "usda_daily_weather.csv"
]

for filename in files:

    filepath = os.path.join(DATA_FOLDER, filename)

    print("\n" + "=" * 60)
    print("DATASET:", filename)
    print("=" * 60)

    if not os.path.exists(filepath):
        print("File not found!")
        continue

    df = pd.read_csv(filepath)

    print("\nShape (rows, columns):")
    print(df.shape)

    print("\nColumn names:")
    print(df.columns.tolist())

    print("\nFirst five records:")
    print(df.head())

    print("\nMissing values:")
    print(df.isnull().sum())

    print("\nData types:")
    print(df.dtypes)
