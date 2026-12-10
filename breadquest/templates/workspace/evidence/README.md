# Evidence bank

One file per fact you may claim: `E<n>-<slug>.md`. Every CV bullet, letter sentence and interview story cites
these IDs, so nothing gets claimed that you cannot back up. Your AI assistant builds them with you when you say "onboard me".

Format (see `python3 -m jobcopilot evidence new`):

    # E3 · Working student, data pipeline at Example GmbH
    - type: work
    - org: Example GmbH
    - role: Working Student Software
    - dates: 2022-07 – 2024-09
    - source: interview 2026-01-10
    - confirmed: yes
    - proof: reference letter, repo link, certificate (optional)

    ## Situation
    ## Task
    ## Action
    ## Result
    ## Tools
    ## Numbers
    Every figure you may quote, with where it comes from.
