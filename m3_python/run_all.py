"""Runs every step in order and writes all CSVs and figures into the current folder."""
import runpy
for script in ["q1_model.py", "q1_extras.py", "q1_uk.py", "q2_us.py", "q2_uk.py", "q3_debt_risk.py"]:
    print(f"\n########## {script}")
    runpy.run_path(script, run_name="__main__")
