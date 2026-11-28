# Studio Revision Workflow Demo (1 Brief → 2 Styles → Client Revision)

This portable example demonstrates PraisonAI Film's core commercial workflow for technical video studios and developer-relations teams:

1. **Take one editable client brief** (`brief_v1.yaml`) — an engineering team (Ada, Bolt the robot, and Marmalade the cat) announcing a fast local release.
2. **Render the exact same brief in two visual styles** with one CLI flag (`--style studio_ink` vs `--style realistic` — sculpted 3D humans, robot & cat, zero script changes).
3. **Apply a real client revision request** (`brief_v2_revised.yaml` — updated headline, revised line, and tighter camera framing) and deliver the revised MP4 locally in seconds.

## Run with Installed `aifilm`

```sh
# 1. Cut A — Default hand-inked studio style
aifilm render brief_v1.yaml --style studio_ink --out cut_a_studio_ink.mp4

# 2. Cut B — Exact same brief switched to realistic 3D studio style (1 flag)
aifilm render brief_v1.yaml --style realistic --out cut_b_realistic.mp4

# 3. Cut C — Client-requested revision (new title, dialogue & camera change)
aifilm render brief_v2_revised.yaml --style realistic --out cut_c_revised_realistic.mp4

# Add --final to any command above for gated 1920x1080 @ 24fps export
```
