#!/usr/bin/env python3.11
"""
Master runner — executes the full pipeline in order.
Run from the project root: python3.11 src/run_all.py
"""
import subprocess, sys, os

SCRIPTS = [
    "01_fetch_data.py",
    "02_build_schema.py",
    "03_load_data.py",
    "04_analysis.py",
    "05_visualize.py",
    "05b_visualize_improved.py",
    "06_clustering.py",
    "07_fetch_hrsa.py",
    "07b_load_hrsa.py",
]

src_dir = os.path.dirname(os.path.abspath(__file__))

for script in SCRIPTS:
    path = os.path.join(src_dir, script)
    print(f"\n{'='*50}\nRunning {script}...\n{'='*50}")
    result = subprocess.run([sys.executable, path], check=True)
