// Preview scenes for `make previews` (rendered to previews/*.png by the Makefile).
//   openscad -o previews/x.png -D 'view="hinge_open"' tools/previews.scad
include <../hinge.scad>
include <../dovetail.scad>
use <../coupons.scad>
hinge_zone = 2.0;   // as coupons.scad

view = "coupons";   // coupons | hinge_open | hinge_section | dovetail_section | reference_overlay

if (view == "coupons") plate();

// One hinge coupon (0.30), leg turned to the stop. The back stub lies flat; the leg points down-out.
if (view == "hinge_open") {
    color("steelblue") hinge_back(18, 0.30, 9, 2.4);
    color("orange") hinge_leg_open(40, 18, 0.30, 17, 2.4);
}

// Cross-sections of the 0.30 hinge, side by side: through a stop segment (left, folded and at the
// stop) and through the leg knuckle (right). Seen along the axis; the bed is at the bottom.
if (view == "hinge_section") {
    for (k = [0 : 2]) translate([k * 34, 0, 0]) {
        x = [1.5, 1.5, 9][k];
        a = [0, 40, 0][k];
        color("steelblue") projection(cut = true) _sec(x) hinge_back(18, 0.30, 9, 2.4);
        color("orange") projection(cut = true) _sec(x) hinge_leg_open(a, 18, 0.30, 17, 2.4);
    }
}
// Move the plane x = x0 to z = 0 and lay (y, z) flat as (x, y).
module _sec(x0) { rotate([-90, 0, 0]) rotate([0, 0, -90]) translate([-x0, 0, 0]) children(); }

// Docked dovetail (0.20 groove), cut across at y = 20 and drawn 6x so the 0.2 mm gap shows.
if (view == "dovetail_section") scale(6) {
    color("steelblue") projection(cut = true) rotate([90, 0, 0]) translate([0, -20, 0]) groove_block(0.20);
    color("orange") projection(cut = true) rotate([90, 0, 0]) translate([0, -20, -1.2]) tongue_block();
}

// The old back cover (see-through) over the badge's reference parts, seen from behind.
if (view == "reference_overlay") {
    color("silver") import("../reference/bezel.stl");
    color("dimgray") import("../reference/display.stl");
    color("seagreen") import("../reference/pcb.stl");
    color("gold") import("../reference/display_flex.stl");
    color("royalblue") import("../reference/battery_505060.stl");
    color("orange") import("../reference/battery_lead.stl");
    color("crimson") import("../reference/usb_plug.stl");
    %import("../../back_cover/billboard_back_cover.stl");
}
