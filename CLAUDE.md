# Rules for Claude Code in this repo
- Read TASKS.md first. Only edit the files listed there for the person you're working with.
- Never edit another person's file in src/, README.md, src/constants.py, or anything
  in data/stubs/ or data/raw/.
- Read inputs from data/raw/ or data/out/ (fall back to data/stubs/ if the real file
  doesn't exist yet). Write only the output CSV that belongs to the file being edited.
- Shared CSV columns are fixed; see README.md. Never rename or add columns.
- Python, standard library plus pandas/numpy/matplotlib only. Seed from src/constants.py.
- Every function gets a test with a hand-checked expected value.
- Explain every modeling choice in a comment so the owner can defend it to judges.
