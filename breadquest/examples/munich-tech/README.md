# Example: Munich, technical working-student and internship roles

A complete search setup for one city and one field, to copy from: `python3 -m breadquest setup --example munich-tech`.

- `sources.toml`: Munich and its S-Bahn towns, about 100 Federal Employment Agency queries (embedded, software,
  robotics, AI and data, semiconductors, medtech, automotive), about 60 employer job boards (Greenhouse, Ashby,
  Personio, Workday, SuccessFactors, ...).
- `sweep.toml`: rotating web searches over job-board systems, job boards and fields.
- `platforms.toml`: LinkedIn, StepStone, Indeed and Xing search pages for the browser scan.

For another city: change `[search]` (home, home_names, commute_towns, radius_km) and `[ba] wo`, replace the
employers, and rewrite the place names in `sweep.toml` and `platforms.toml`. For another field: `lanes add`.
