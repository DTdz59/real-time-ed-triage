import pyreadr
import pandas as pd

rdata_path = 'data/5v_cleandf.rdata/5v_cleandf.rdata'
csv_path = 'data/dataset.csv'

print(f"Reading {rdata_path}...")
result = pyreadr.read_r(rdata_path)

# Extract the pandas DataFrame (usually it's the first key, or the key matches the filename)
key = list(result.keys())[0]
df = result[key]

print(f"Dataset loaded. Shape: {df.shape}")
print("Columns:")
print(list(df.columns))

print(f"Saving to {csv_path}...")
df.to_csv(csv_path, index=False)
print("Done.")
