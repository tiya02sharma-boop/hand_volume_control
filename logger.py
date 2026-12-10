"""
logger.py  --  Optional CSV logging for your evaluation

Run with:   python main.py --log run1.csv

Each frame becomes one row, so you can later plot raw vs. filtered distance,
count false triggers, or measure latency per frame in pandas / Excel.
"""

import csv
import time


class CsvLogger:
    HEADER = ["time", "state", "d_raw", "d_filtered", "delta",
              "volume", "muted", "frame_ms"]

    def __init__(self, path):
        self.file = open(path, "w", newline="")
        self.writer = csv.writer(self.file)
        self.writer.writerow(self.HEADER)

    def log(self, result, volume, muted, frame_ms):
        self.writer.writerow([
            f"{time.time():.4f}", result.state,
            result.d_raw, result.d_filtered, result.delta,
            f"{volume:.4f}", int(muted), f"{frame_ms:.2f}",
        ])

    def close(self):
        self.file.close()
