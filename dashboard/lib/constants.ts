// Shared thresholds — one definition per metric, so no two views can diverge.

// A model's |Δ momentum| must clear this to read as an adoption MOVE, not noise
// (a model drifting a few ranks isn't a signal). MUST match the Python report's
// delivery/render.py `_MOVER_FLOOR` so the dashboard and the rendered report agree
// on "how many models moved".
export const MOVER_NOISE_FLOOR = 0.15;
