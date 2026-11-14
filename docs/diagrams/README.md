# Diagrams

Every diagram is defined as code in `src/` and drawn with `umlkit.py`, a small SVG toolkit written for this project. Positions are set explicitly, so the layout stays clean and aligned. The `.svg` / `.png` files next to this README are generated.

To regenerate a diagram after editing its script (from the repository root, with the virtual environment active):

```
pip install cairosvg
python docs/diagrams/src/use_case_agent.py
python docs/diagrams/src/use_case_admin.py
python docs/diagrams/src/architecture.py
python docs/diagrams/src/dfd.py
python docs/diagrams/src/er.py
python docs/diagrams/src/sequence.py
python docs/diagrams/src/wireframes.py
python docs/diagrams/src/flowchart_request.py
python docs/diagrams/src/flowchart_anomaly.py
python docs/diagrams/src/gantt.py
```

`wireframes.py` (built on `wirekit.py`) draws four low-fidelity screens of the admin panel (overview, audit log, approval queue, policy management).

`gantt.py` (built on `ganttkit.py`) draws the revised work plan with the R1 plan as dashed outlines. `gantt_*.png` is the R1 version, kept for the R1 report.

The SVG is always written. The PNG needs the Cairo library; if it is missing (common on Windows), only the SVG is produced, which opens in any browser.
