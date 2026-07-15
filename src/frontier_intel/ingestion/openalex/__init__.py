"""OpenAlex ingestion — institution resolution, recent-work author discovery,
author affiliation history, and per-work author lists (roster ground truth).

OpenAlex is free (no key; a polite `mailto` earns a bigger pool) and exposes
disambiguated author IDs — the ER canonical key the register-first design needs.
Discovery is WORKS-based (authors on the lab's recent papers), not the noisy
institution->authors endpoint (which conflates ever-affiliated + visitors +
disambiguation errors).
"""
