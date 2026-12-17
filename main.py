import datetime
from pathlib import Path
import random

import threading

import time

import tkinter as tk

from tkinter import ttk


class ProductionLineSimulation:

    def __init__(self, defect_rate: float = 0.15, batch_size: int = 6):

        self.defect_rate = defect_rate

        self.batch_size = batch_size

        self.running = False

        self.paused = False

        # Counters

        self.produced_total = 0

        self.passed_units = 0

        self.defective_units = 0

        self.packed_boxes = 0

        self.current_pack_progress = 0

        # Active station status

        self.station_status = {

            "station_1": "Idle",

            "qc_station": "Idle",

            "sorter": "Idle",

            "packaging": "Idle",

        }

        self.logs = []

    def reset(self) -> None:

        self.running = False

        self.paused = False

        self.produced_total = 0

        self.passed_units = 0

        self.defective_units = 0

        self.packed_boxes = 0

        self.current_pack_progress = 0

        for key in self.station_status:

            self.station_status[key] = "Idle"

        self.logs.clear()
    def push_telemetry(self, metric_name: str, value: float, station: str) -> None:

         timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
         csv_path = Path(__file__).resolve().parent / "telemetry.csv"
         write_header = not csv_path.exists()
         with csv_path.open("a", encoding="utf-8") as f:
            if write_header:
                 f.write("timestamp,station,metric,value\n")
            f.write(f"{timestamp},{station},{metric_name},{value}\n")

    def step_unit(self) -> dict:

        self.produced_total += 1

        unit_id = self.produced_total

        # 1. Manufacturing station

        self.station_status["station_1"] = f"Processing #{unit_id}"

        time.sleep(0.35)

        # 2. Automated QC inspection

        self.station_status["qc_station"] = f"Inspecting #{unit_id}"

        time.sleep(0.30)

        is_defective = random.random() < self.defect_rate

        if is_defective:

            self.defective_units += 1

            self.station_status["sorter"] = f"Rejecting #{unit_id}"

            time.sleep(0.25)

            event = f"Unit #{unit_id}: DEFECTIVE -> Sorted to Reject Bin"

        else:

            self.passed_units += 1

            self.station_status["sorter"] = f"Routing #{unit_id} -> Pack"

            time.sleep(0.20)

            # 4. Final packaging

            self.station_status["packaging"] = f"Packing #{unit_id}"

            self.current_pack_progress += 1

            time.sleep(0.25)

            if self.current_pack_progress >= self.batch_size:

                self.packed_boxes += 1

                self.current_pack_progress = 0

                event = (

                    f"Unit #{unit_id}: PASS -> Packed "

                    f"(Box #{self.packed_boxes} completed)"

                )

            else:

                event = (

                    f"Unit #{unit_id}: PASS -> Packed "

                    f"({self.current_pack_progress}/{self.batch_size} in box)"

                )

        # Return stations to ready/idle state after cycle

        for key in self.station_status:

            self.station_status[key] = "Ready"

        self.push_telemetry("produced_total", float(self.produced_total), "line")

        self.push_telemetry("passed_units", float(self.passed_units), "qc_station")

        self.push_telemetry("defective_units", float(self.defective_units), "sorter")

        self.push_telemetry("packed_boxes", float(self.packed_boxes), "packaging")

        self.logs.append(event)

        return {

            "unit_id": unit_id,

            "defective": is_defective,

            "event": event,

        }


class LineHMIApp:

    def __init__(self, root: tk.Tk):

        self.root = root

        self.root.title("Automated Production & Packaging Line - HMI")

        self.root.geometry("780x520")

        self.sim = ProductionLineSimulation(defect_rate=0.15, batch_size=6)

        self._worker_thread = None

        self._last_log_count = 0

        self._build_ui()

        self._refresh_ui()

    def _build_ui(self) -> None:

        header = ttk.Label(

            self.root,

            text="Automated Production & Packaging Line (HMI)",

            font=("Segoe UI", 15, "bold"),

        )

        header.pack(pady=(12, 6))

        # Control buttons

        ctrl_frame = ttk.Frame(self.root)

        ctrl_frame.pack(pady=6)

        self.start_btn = ttk.Button(ctrl_frame, text="Start", command=self.start_sim)

        self.start_btn.grid(row=0, column=0, padx=5)

        self.pause_btn = ttk.Button(

            ctrl_frame, text="Pause / Resume", command=self.toggle_pause

        )

        self.pause_btn.grid(row=0, column=1, padx=5)

        self.reset_btn = ttk.Button(ctrl_frame, text="Reset", command=self.reset_sim)

        self.reset_btn.grid(row=0, column=2, padx=5)

        # Stations frame

        stations_box = ttk.LabelFrame(self.root, text="Stations Status", padding=10)

        stations_box.pack(fill="x", padx=16, pady=8)

        self.station_labels = {}

        station_names = [

            ("station_1", "1. Manufacturing Station"),

            ("qc_station", "2. Automated QC Inspection"),

            ("sorter", "3. Defect Sorter"),

            ("packaging", "4. Final Packaging"),

        ]

        for idx, (key, title) in enumerate(station_names):

            ttk.Label(stations_box, text=title, font=("Segoe UI", 10, "bold")).grid(

                row=idx, column=0, sticky="w", pady=3

            )

            lbl = ttk.Label(stations_box, text="Idle", font=("Segoe UI", 10))

            lbl.grid(row=idx, column=1, sticky="e", padx=12)

            self.station_labels[key] = lbl

        # KPI metrics frame

        kpi_box = ttk.LabelFrame(self.root, text="Live Production KPIs", padding=10)

        kpi_box.pack(fill="x", padx=16, pady=6)

        self.kpi_var = tk.StringVar()

        ttk.Label(kpi_box, textvariable=self.kpi_var, font=("Segoe UI", 10)).pack(

            anchor="w"

        )

        # Event log

        log_box = ttk.LabelFrame(self.root, text="Line Event Log", padding=8)

        log_box.pack(fill="both", expand=True, padx=16, pady=(6, 14))

        self.log_text = tk.Text(log_box, height=10, state="disabled")

        self.log_text.pack(fill="both", expand=True)

    def _run_loop(self) -> None:

        while self.sim.running:

            if self.sim.paused:

                time.sleep(0.1)

                continue

            self.sim.step_unit()

    def start_sim(self) -> None:

        if not self.sim.running:

            self.sim.running = True

            self.sim.paused = False

            self._worker_thread = threading.Thread(target=self._run_loop, daemon=True)

            self._worker_thread.start()

    def toggle_pause(self) -> None:

        if self.sim.running:

            self.sim.paused = not self.sim.paused

    def reset_sim(self) -> None:

        self.sim.reset()

        self._last_log_count = 0

        self.log_text.configure(state="normal")

        self.log_text.delete("1.0", tk.END)

        self.log_text.configure(state="disabled")

    def _refresh_ui(self) -> None:

        for key, lbl in self.station_labels.items():

            lbl.configure(text=self.sim.station_status[key])

        defect_rate_pct = (

            (self.sim.defective_units / self.sim.produced_total) * 100

            if self.sim.produced_total > 0

            else 0.0

        )

        self.kpi_var.set(

            f"Total Produced: {self.sim.produced_total}   |   "

            f"Passed: {self.sim.passed_units}   |   "

            f"Defective: {self.sim.defective_units} ({defect_rate_pct:.1f}%)   |   "

            f"Packed Boxes: {self.sim.packed_boxes} (Current Box: {self.sim.current_pack_progress}/{self.sim.batch_size})"

        )

        if len(self.sim.logs) > self._last_log_count:

            new_entries = self.sim.logs[self._last_log_count :]

            self._last_log_count = len(self.sim.logs)

            self.log_text.configure(state="normal")

            for entry in new_entries:

                self.log_text.insert(tk.END, entry + "\n")

            self.log_text.see(tk.END)

            self.log_text.configure(state="disabled")

        self.root.after(150, self._refresh_ui)


def main() -> None:

    root = tk.Tk()

    LineHMIApp(root)

    root.mainloop()


if __name__ == "__main__":

    main()