# MARS NAV — 2-minute demo voice-over (English)

**0:00–0:15 — The problem (landing page)**
"Planning a traverse on Mars is not simply drawing a straight line. Terrain slopes and incomplete data make route selection a scientific decision. Our prototype, MARS NAV, explores this problem in Jezero Crater."

**0:15–0:35 — Data and exploration (V6.2)**
"We started with a HiRISE digital terrain model derived from Mars Reconnaissance Orbiter observations. The high-resolution inspection view shows terrain, an experimental slope classification, a geological unit overlay from a separate USGS map, and a 3D model."

**0:35–1:00 — 5 km planning (V7)**
"We expanded the demonstration to a five-by-five-kilometer region. To keep routing responsive, we use a resampled elevation grid at approximately eight meters per cell. We select a start, one scientific observation stop, and a destination."

**1:00–1:25 — Compare routes and inspect metrics**
"The planner uses A-star search to compare route profiles under different distance and slope penalties. Our recorded balanced route covers 3.33 kilometers, with 28.86 meters of cumulative ascent and 17.38 meters of descent. The slope-based model places 99.76 percent of this route in the lowest slope category."

**1:25–1:45 — Reproducibility and limitations (report)**
"We export the entire route and elevation samples as JSON, and generate a readable report. These are research estimates, not certified EVA guidance. Smaller hazards and image-registration errors still require validation."

**1:45–2:00 — Impact and future work**
"MARS NAV connects orbital terrain science to understandable mission decisions. Our next step is multi-scale regional CTX planning with local high-resolution refinement and better validation against real mission constraints."

Video checklist: capture app working; mouse cursor visible; show V7 distance plus route comparison; show warning; no unvalidated performance claims; finish with team/project title and repository/submission link.
