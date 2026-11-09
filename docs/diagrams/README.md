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
```

The SVG is always written. The PNG needs the Cairo library; if it is missing (common on Windows), only the SVG is produced, which opens in any browser.
