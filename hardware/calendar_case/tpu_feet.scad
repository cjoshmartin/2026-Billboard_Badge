// The stand's two TPU feet (E-D13): small blocks pressed straight into the pockets in the leg's
// bevelled end face, their outer face flush with it, so the foot grips the desk. Print in TPU
// (95A), as they come, no supports.
//
//   openscad -o stl/tpu_feet.stl -D 'feet_part="print"' tpu_feet.scad    # both feet, as printed
//   openscad -o x.stl -D 'feet_part="in_place"' tpu_feet.scad           # pressed in, badge frame, leg folded

include <calendar_case.scad>
case_part = "none";
feet_part = "print";

tpu_press   = 0.10;   // oversize on width and thickness: the press fit (E2 tunes it)
tpu_lead_in = 0.4;    // chamfer round the end that goes in first
tpu_gap     = 6;      // between the two feet on the plate

// One foot, in place in the pocket at x = 0 (badge frame, leg folded): its outer face on the
// bevelled end face, flush; the end that goes in first is chamfered.
module tpu_foot() {
    w = tpu_w + tpu_press;  h = tpu_h + tpu_press;  l = tpu_lead_in;
    on_bevel(0) hull() {
        translate([-w / 2, 0, -h / 2]) cube([w, tpu_d - l, h]);
        translate([-w / 2 + l, tpu_d - l, -h / 2 + l]) cube([w - 2 * l, l, h - 2 * l]);
    }
}
module feet_in_place(a = 0) {   // a = the leg's angle (0 folded, hinge_stop open)
    translate([0, hinge_y, HINGE_AXIS_Z]) rotate([a, 0, 0]) translate([0, -hinge_y, -HINGE_AXIS_Z])
        for (s = [-1, 1]) translate([s * leg_x, 0, 0]) tpu_foot();
}
module feet_print() {   // standing on their outer face, side by side
    w = tpu_w + tpu_press;  h = tpu_h + tpu_press;  l = tpu_lead_in;
    for (i = [0, 1]) translate([i * (w + tpu_gap), 0, 0]) rotate([90, 0, 0]) hull() {
        translate([-w / 2, 0, -h / 2]) cube([w, tpu_d - l, h]);
        translate([-w / 2 + l, tpu_d - l, -h / 2 + l]) cube([w - 2 * l, l, h - 2 * l]);
    }
}

if (feet_part == "print") feet_print();
else if (feet_part == "in_place") feet_in_place(0);
else if (feet_part == "in_place_open") feet_in_place(hinge_stop);
else if (feet_part == "none") { }
else assert(false, str("tpu_feet.scad: unknown feet_part ", feet_part));
