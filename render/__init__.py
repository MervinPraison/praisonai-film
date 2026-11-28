"""Render plugins (docs/films.md "Modular render"): hosts/*.py (where frames are drawn) and encoders/*.py (how frames
become clips, and how clips join), one file each, found by folder. render/shots.py plans a film shot by shot, keeps a
clip cache keyed by each shot's fingerprint and spreads shots over hosts."""
