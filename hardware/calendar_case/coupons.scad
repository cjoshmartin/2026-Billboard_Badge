// E0 test prints: the stand's print-in-place hinge at four clearances and the wall dock's
// dovetail at three gaps (case plan §4, E0 brief). PLA, flat on the bed, no supports.
//
//   openscad -o stl/coupons.stl coupons.scad                                  # the whole plate
//   openscad -o x.stl -D 'part="hinge"' -D clear=0.30 coupons.scad             # one hinge, print position
//   openscad -o x.stl -D 'part="hinge_back"' -D clear=0.30 coupons.scad        # its two bodies apart,
//   openscad -o x.stl -D 'part="hinge_leg"'  -D clear=0.30 coupons.scad        #   for check_hinge.py
//   openscad -o x.stl -D 'part="groove"' -D gap=0.20 coupons.scad              # dovetail groove block
//   openscad -o x.stl -D 'part="tongue"' coupons.scad                          # dovetail tongue block
//   openscad -o x.stl -D 'part="dt_case"' -D gap=0.20 coupons.scad             # docked pair, for
//   openscad -o x.stl -D 'part="dt_dock"' coupons.scad                         #   check_dock.py
//
// The hinge coupon is an 18 mm wide slice of the stand's hinge: a back stub and a stub leg, with
// the 40-degree stop. The dovetail coupon is a 40 mm groove (lead-in, gap, taper, 5 mm snug zone,
// stop) in a block as thick as the case's groove strip, and a 30 mm tongue on a thin plate.
// The gap is all in the groove, so any tongue fits any groove.

include <hinge.scad>
include <dovetail.scad>

part  = "plate";   // plate | hinge | hinge_back | hinge_leg | groove | tongue | dt_case | dt_dock
clear = 0.30;      // hinge clearance for the single-hinge parts
gap   = 0.20;      // dovetail gap for the single-groove parts

hinge_clears = [0.25, 0.30, 0.35, 0.40];
hinge_zone   = 2.0;   // (hinge.scad: 2.5) a shorter thick zone: it doesn't change the feel, and saves print time
dt_gaps      = [0.15, 0.20, 0.25];

// ---- coupon sizes (mm) ----
hc_w        = 18;     // hinge coupon width (along the axis)
hc_back_len = 9;      // back stub, axis to edge
hc_leg_len  = 17;     // stub leg, axis to end
hc_t        = 2.4;    // stub thickness (the hinge zone is 2 * hinge_r)
dc_w        = 18;     // dovetail block width
dc_len      = 40;     // groove length, mouth to stop
dc_stop     = 3;      // solid end beyond the stop
dc_case_t   = 3.6;    // groove block: groove depth (2.2 + up to 0.25) + 1.0 floor, rounded up to 0.2 layers
dc_dock_t   = 1.2;    // tongue block's plate
dc_tw       = 14;     // tongue block width
dc_tlen     = 30;     // tongue length: it reaches the snug zone and the stop with 10 mm of groove spare
label_depth = 0.4;    // two 0.2 mm layers
label_font  = "Liberation Sans:style=Bold";
labels      = true;   // false: no engraved numbers (make check measures the walls without them)

function fmt(c) = str(floor(c * 100 + 0.5) / 100);    // 0.3 -> "0.3"
function fmt2(c) = let(s = fmt(c)) len(s) == 3 ? str(s, "0") : s;   // "0.3" -> "0.30"

module label(txt, size = 4.5, rot = 0) {
    if (labels) rotate([0, 0, rot]) linear_extrude(height = label_depth + 0.01)
        text(txt, size = size, font = label_font, halign = "center", valign = "center");
}

// ---- hinge coupon, in print position: axis along X at y = 0, back toward +Y, leg toward -Y ----
module hinge_coupon(c) {
    hinge_back(hc_w, c, hc_back_len, hc_t);
    difference() {
        hinge_leg(hc_w, c, hc_leg_len, hc_t);
        translate([hc_w / 2, -(hc_leg_len + hinge_r + hinge_zone) / 2 - 0.5, hc_t - label_depth]) label(fmt2(c), 4.0);
    }
}

// ---- dovetail coupons, in print position (their mating face on the bed) ----
module groove_block(g) {
    difference() {
        translate([-dc_w / 2, 0, 0]) cube([dc_w, dc_len + dc_stop, dc_case_t]);
        dt_groove(dc_len, clear = g);
        // label on the top face, in the land beside the groove, reading along the groove
        land_x = (dt_groove_w(g) / 2 + dc_w / 2) / 2;
        translate([land_x, (dc_len + dc_stop) / 2, dc_case_t - label_depth]) label(fmt2(g), 3.0, 90);
    }
}
module tongue_block() {
    translate([-dc_tw / 2, 0, 0]) cube([dc_tw, dc_tlen, dc_dock_t]);
    translate([0, 0, dc_dock_t]) dt_tongue(dc_tlen);
}

// ---- the plate: four hinges in a row, then three grooves and three tongues ----
module plate() {
    for (i = [0 : len(hinge_clears) - 1])
        translate([i * (hc_w + 8), hc_leg_len, 0]) hinge_coupon(hinge_clears[i]);
    y2 = hc_leg_len + hc_back_len + 10;
    for (i = [0 : len(dt_gaps) - 1])
        translate([dc_w / 2 + i * (dc_w + 6), y2, 0]) groove_block(dt_gaps[i]);
    for (i = [0 : len(dt_gaps) - 1])
        translate([3 * (dc_w + 6) + dc_tw / 2 + i * (dc_tw + 6), y2, 0]) tongue_block();
}

if (part == "plate") plate();
else if (part == "hinge") hinge_coupon(clear);
else if (part == "hinge_back") hinge_back(hc_w, clear, hc_back_len, hc_t);
else if (part == "hinge_leg") hinge_leg(hc_w, clear, hc_leg_len, hc_t);
else if (part == "groove") groove_block(gap);
else if (part == "tongue") tongue_block();
// Docked: the groove block as printed (back face on z = 0), the tongue block under it with its
// plate at z -2.4..0 and the tongue reaching up into the groove; its top end at the stop.
else if (part == "dt_case") groove_block(gap);
else if (part == "dt_dock") translate([0, dc_len - dc_tlen, -dc_dock_t]) tongue_block();
else assert(false, str("coupons.scad: unknown part ", part));
