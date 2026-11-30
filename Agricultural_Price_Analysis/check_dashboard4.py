
import pandas as pd
import os

files = [
    "prediction_results.csv",
    "model_comparison.csv"
]

for file in files:
    print("\n" + "=" * 60)
    print("FILE:", file)
    print("=" * 60)

    if os.path.exists(file):
        df = pd.read_csv(file)

        print("\nAVAILABLE COLUMNS:")
        print(df.columns.tolist())

        print("\nDATASET SHAPE:")
        print(df.shape)

        print("\nFIRST 5 ROWS:")
        print(df.head().to_string())
    else:
        print("FILE NOT FOUND!")
