// Check fixtures: the keep-outs E1 must respect (check_fit.py --ref-dir build/keepout).
//   which="battery": the battery (reference/battery_505060.stl) grown 2 mm round and 1 mm above
//                    (Josh, 2026-12-14: "at least 2 mm round and 1 mm above"), from the display back
//   which="lead":    the lead's lane grown 1 mm round: no rib or post across it
//   which="bad_rib": a bad fixture, a rib over the battery reaching Z -6.0 (must fail)
which = "battery";
if (which == "battery") minkowski() { import("../../reference/battery_505060.stl"); cube([4, 4, 2], center = true); }
if (which == "lead") minkowski() { import("../../reference/battery_lead.stl"); cube([2, 2, 0.02], center = true); }
if (which == "bad_rib") translate([-60, -30, -9.7]) cube([20, 3, 3.7]);
