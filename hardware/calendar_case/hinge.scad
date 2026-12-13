// Print-in-place hinge with a hard stop, for the stand's leg (case plan §2.1, E-D4, E-D5).
// Used by coupons.scad (E0) and calendar_case.scad (E1). Library only: draws nothing on its own.
//
// Frame, in mm. Everything prints flat, outer face on the bed (z = 0):
//   X  along the hinge axis, from x = 0 to x = width.
//   Y  across it. The back is on the +Y side, the leg on the -Y side (it hangs down the case).
//   Z  up from the outer face. The axis is at (y = 0, z = hinge_r).
// The leg opens by turning about the axis so that its free end goes to -Z (out behind the case):
//   translate([0, 0, hinge_r]) rotate([a, 0, 0]) translate([0, 0, -hinge_r]) hinge_leg(...)
// At a = hinge_stop it meets the stop: two flat faces, one on the leg and one on the back, that sit
// at hinge_stop to each other (a V in the outer face) when folded and close flat at the stop.
//
// Along X the hinge is split into segments:  stop | back knuckle | leg knuckle | back knuckle | stop
//   * back knuckles: a cylinder on the back, carrying the pin
//   * leg knuckle: a cylinder on the leg, with a hole round the pin
//   * stop segments, at both ends: the two stop faces
// Every gap between the two bodies, round the knuckles, round the pin and between segments, is
// `clear`: the number the E0 coupon tests (0.25 / 0.30 / 0.35 / 0.40). Beside each knuckle the other
// body ends in a flat face `clear` from it (not a curved socket, whose edges would be knife-thin).

// ---- Parameters (mm, degrees) ----
hinge_r       = 3.0;    // knuckle radius; the hinge zone is 2 * hinge_r thick
hinge_pin_r   = 1.25;   // pin radius
hinge_stop    = 40;     // leg-to-back angle at the stop (E-D5: 40 gives the 20-degree lean)
hinge_relief  = 1.0;    // radius cleared round the axis in the stop segments
hinge_stop_w  = 3.0;    // width of each stop segment
hinge_clear   = 0.30;   // Josh's pick from the E0 coupons (2026-12-14)
hinge_zone    = 2.5;    // the full 2 * hinge_r thickness runs this far past the knuckle on each side

_he = 0.01;

// Segment layout for a hinge `w` wide: [x0, x1, type] with type "S", "B" (back knuckle), "L" (leg knuckle).
function hinge_segments(w) =
    let(s = hinge_stop_w, k = (w - 2 * s), b = k * 0.3, l = k - 2 * b)
    [[0, s, "S"], [s, s + b, "B"], [s + b, s + b + l, "L"], [s + b + l, w - s, "B"], [w - s, w, "S"]];

function hinge_near(clear) = hinge_r + clear + 0.6;   // half-width of the zone drawn per segment

// 2-D (y, z) child extruded along X from x0 to x1.
module _h_along_x(x0, x1) { translate([x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(height = x1 - x0) children(); }
module _h_circle(r) { translate([0, hinge_r]) circle(r = r, $fn = 96); }

// Near-zone profiles, (y, z), per segment type.
module _h_back_near(type, clear) {
    N = hinge_near(clear); T = 2 * hinge_r; t = tan(hinge_stop / 2);
    if (type == "B") union() { translate([clear / 2, 0]) square([N - clear / 2, T]); _h_circle(hinge_r); }
    else if (type == "L") translate([hinge_r + clear, 0]) square([N - hinge_r - clear, T]);   // flat face: no thin cusps
    else difference() {
        polygon([[N, 0], [hinge_r * t, 0], [0, hinge_r], [clear / 2, hinge_r], [clear / 2, T], [N, T]]);
        _h_circle(hinge_relief);
    }
}
module _h_leg_near(type, clear) {
    N = hinge_near(clear); T = 2 * hinge_r; t = tan(hinge_stop / 2);
    if (type == "B") translate([-N, 0]) square([N - hinge_r - clear, T]);   // flat face: no thin cusps
    else if (type == "L") difference() {
        union() { translate([-N, 0]) square([N - clear / 2, T]); _h_circle(hinge_r); }
        _h_circle(hinge_pin_r + clear);
    }
    else difference() {
        polygon([[-N, 0], [-hinge_r * t, 0], [0, hinge_r], [-clear / 2, hinge_r], [-clear / 2, T], [-N, T]]);
        _h_circle(hinge_relief);
    }
}

// The back side of the hinge: knuckles, pin, stop faces, and a stub of plate out to y = back_len,
// back_t thick (2 * hinge_r thick for hinge_zone past the knuckle).
module hinge_back(w, clear = hinge_clear, back_len = 14, back_t = 3.0) {
    segs = hinge_segments(w); N = hinge_near(clear); T = 2 * hinge_r; zt = hinge_r + hinge_zone;
    assert(back_len > zt + 1, "hinge_back: back_len too short");
    union() {
        for (i = [0 : len(segs) - 1]) {
            s = segs[i];
            x0 = s[0] + (i > 0 ? clear / 2 : 0);
            x1 = s[1] - (i < len(segs) - 1 ? clear / 2 : 0);
            _h_along_x(x0, x1) _h_back_near(s[2], clear);
        }
        _h_along_x(0, w) union() {
            translate([N - 0.1, 0]) square([zt - N + 0.1, T]);
            translate([N - 0.1, 0]) square([back_len - N + 0.1, back_t]);
        }
        // pin, through every knuckle
        translate([segs[1][0] + clear / 2, 0, hinge_r]) rotate([0, 90, 0])
            cylinder(r = hinge_pin_r, h = segs[3][1] - segs[1][0] - clear, $fn = 48);
    }
}

// The leg side: its knuckle and stop faces, and a stub of leg out to y = -leg_len, leg_t thick.
module hinge_leg(w, clear = hinge_clear, leg_len = 24, leg_t = 3.0) {
    segs = hinge_segments(w); N = hinge_near(clear); T = 2 * hinge_r; zt = hinge_r + hinge_zone;
    assert(leg_len > zt + 1, "hinge_leg: leg_len too short");
    union() {
        for (i = [0 : len(segs) - 1]) {
            s = segs[i];
            x0 = s[0] + (i > 0 ? clear / 2 : 0);
            x1 = s[1] - (i < len(segs) - 1 ? clear / 2 : 0);
            _h_along_x(x0, x1) _h_leg_near(s[2], clear);
        }
        _h_along_x(0, w) union() {
            translate([-zt, 0]) square([zt - N + 0.1, T]);
            translate([-leg_len, 0]) square([leg_len - N + 0.1, leg_t]);
        }
    }
}

// The leg turned open by `a` degrees about the axis (for checks and previews).
module hinge_leg_open(a, w, clear = hinge_clear, leg_len = 24, leg_t = 3.0) {
    translate([0, 0, hinge_r]) rotate([a, 0, 0]) translate([0, 0, -hinge_r]) hinge_leg(w, clear, leg_len, leg_t);
}
