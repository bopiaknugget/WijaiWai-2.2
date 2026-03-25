# Quick Task 260324-fgv Summary

**Task:** Decrease header area by half and center the logo
**Date:** 2026-03-24
**Commit:** ce08888

## Changes

**app.py** — header branding section:
- Column ratio: `[1, 2, 1]` → `[2, 1, 2]` (center column is now half the page width)
- Image: `use_container_width=False, width=400` → `use_container_width=True` (fills and centers in narrower column)
