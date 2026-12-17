from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
csv_path = Path(__file__).resolve().parent / "telemetry.csv"
df = pd.read_csv(csv_path)
df.columns = [c.strip() for c in df.columns]
df["timestamp"] = pd.to_datetime(df["timestamp"])
df["value"] = pd.to_numeric(df["value"], errors="coerce")
df = df.dropna(subset=["timestamp", "value"])
plt.figure(figsize=(10, 5))
for metric, group in df.groupby("metric"):
   group = group.sort_values("timestamp")
   plt.plot(group["timestamp"], group["value"], marker="o", label=metric)
plt.title("Production Line Telemetry")
plt.xlabel("Timestamp")
plt.ylabel("Value")
plt.legend()
plt.grid(True)
plt.tight_layout()
output_path = Path(__file__).resolve().parent / "telemetry_chart.png"
plt.savefig(output_path, dpi=200)
plt.show()