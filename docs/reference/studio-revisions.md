---
title: Client & Studio Revision Workflow
description: Deliver fast explainer revisions by changing one YAML brief — portable projects, zero cloud lock-in, predictable rerenders.
---

# Client & Studio Revision Workflow

Explainer videos rarely stop at v1. Clients ask to tighten a line, switch a camera angle, or try a cleaner visual style. PraisonAI Film turns those revisions into a **60-second edit-and-render loop**.

![Animated comparison from Studio Ink to Realistic 3D to Client Revision V2](../images/demo-revision-compare.gif)

---

## How the Revision Loop Works

1. **Draft v1 from one brief (`brief_v1.yaml`):**
   ```bash
   aifilm render brief_v1.yaml --out cut_v1_preview.mp4
   ```
2. **Apply the client's change** (copy to `brief_v2_revised.yaml` — change a spoken line, swap `style: studio_ink` to `style: clean_vector` or `style: realistic`, or switch `edits.cut.style` to `cinematic`).
3. **Render the revised cut in seconds:**
   ```bash
   aifilm render brief_v2_revised.yaml --out cut_v2_preview.mp4
   ```
4. **Export the client-ready full-HD master** with G0–G3 verification:
   ```bash
   aifilm render brief_v2_revised.yaml --final --out cut_v2_final_1080p.mp4
   ```

---

## Why Agencies & DevRel Teams Use This Workflow

- **Portable folders:** Every project folder (`film.yaml` + `film.schema.json`) works identically when zipped, committed to Git, or moved to another machine.
- **Zero cloud uploads:** Client scripts, brand styles, and footage stay 100% local on your workstation or internal CI runner.
- **Clean version diffs:** Because the entire film is plain YAML, Git pull requests show exact line-by-line creative changes between v1 and v2.
- **Consistent brand style packs:** Package your client's color palette and look as a reusable Python style pack (`aifilm style new client_brand --package`) so every future explainer matches automatically.
