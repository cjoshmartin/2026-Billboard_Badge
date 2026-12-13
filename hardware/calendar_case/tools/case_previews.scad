view = "case_back";   // case_back | case_cover | case_front | case_inside | leg_open | stand | docked_side | docked |
                      // docked_section | dock_face | dock_wall | lever_section

// Preview scenes for E1's parts (make previews -> previews/*.png): the case, its stand and the dock.
//   openscad -o previews/x.png -D 'view="stand"' tools/case_previews.scad
include <../wall_dock.scad>
include <../tpu_feet.scad>
dock_part = "none";
feet_part = "none";
lean = 20;          // the stand's lean (check_stand.py reports the model's exact value)
wall_gap = 5;       // a mated pair of strips (about 5 mm; E2 measures it)
C_CASE = "lightsteelblue"; C_LEG = "darkorange"; C_DOCK = "mediumseagreen"; C_TPU = "dimgray";

module badge_parts() {
    color("silver") import("../reference/bezel.stl");
    color("dimgray") import("../reference/display.stl");
    color("seagreen") import("../reference/pcb.stl");
    color("gold") import("../reference/display_flex.stl");
    color("royalblue") import("../reference/battery_505060.stl");
    color("orange") import("../reference/battery_lead.stl");
    color("crimson") import("../reference/usb_plug.stl");
}
module the_case(open = false) {
    color(C_CASE) body();
    color(C_LEG) if (open) leg_open(); else leg();
    color(C_TPU) feet_in_place(open ? hinge_stop : 0);
}
// Standing on a desk: the bottom-back edge on the origin, leaning back by `lean` (world Z up, +Y back).
module on_desk() { rotate([90 - lean, 0, 0]) translate([0, -Y_BOT, -Z_OUT]) children(); }
module desk() { color("burlywood") translate([-130, -40, -2]) cube([260, 140, 2]); }
module wall(h = 230) { color("whitesmoke") translate([-150, Y_BOT - 40, Z_WALL - wall_gap - 2]) cube([300, h, 2]); }
module strips() { color("crimson", 0.8) for (x = pad_x) translate([x - strip_w / 2, PAD_Y - strip_l / 2, Z_WALL - wall_gap]) cube([strip_w, strip_l, wall_gap]); }

if (view == "case_back") the_case();
if (view == "case_front") { the_case(); }
// From the front with the bezel and the display taken out: the battery, its lead, the plug and the
// PCB's parts in the case.
if (view == "case_inside") {
    color(C_CASE) body(); color(C_LEG) leg();
    color("seagreen") import("../reference/pcb.stl");
    color("gold") import("../reference/display_flex.stl");
    color("royalblue") import("../reference/battery_505060.stl");
    color("orange") import("../reference/battery_lead.stl");
    color("crimson") import("../reference/usb_plug.stl");
}
if (view == "leg_open") { on_desk() { the_case(true); badge_parts(); } desk(); }
if (view == "stand") { on_desk() { the_case(true); badge_parts(); } desk(); }
module docked_scene() {
    the_case(); badge_parts(); color(C_DOCK) wall_dock(); strips(); wall();
    color("black") import("../build/usb_cable.stl");
}
if (view == "docked_side") docked_scene();
// Docked, seen from behind with the wall taken away: the dock (green) on the case's back, the four
// strips (red) on its wall side, and a charging cable running down its channel.
if (view == "docked") {
    the_case(); color(C_DOCK) wall_dock(); strips();
    color("black") import("../build/usb_cable.stl");
}
// A cut along the +X dovetail (x = dt_x), seen from the side: the dock's tongue in the case's groove
// from the bottom edge up to the stop.
// A plane x = const, seen from +X (Y up, the case's front to the right).
module cut_x(x) { projection(cut = true) rotate([0, -90, 0]) translate([-x, 0, 0]) children(); }
// Across the +X dovetail at y = 0, drawn 6x: the case's groove strip (blue) on the dock's tongue (green).
module cut_y(y) { projection(cut = true) rotate([90, 0, 0]) translate([0, -y, 0]) children(); }
module near_dt() { intersection() { children(); translate([dt_x - 12, -30, -30]) cube([24, 60, 60]); } }
if (view == "docked_section") scale(6) translate([-dt_x, 0]) {
    color(C_CASE) cut_y(0) near_dt() body();
    color(C_DOCK) cut_y(0) near_dt() wall_dock();
}
if (view == "dock_face") { color(C_DOCK) wall_dock(); }
if (view == "dock_wall") { color(C_DOCK) wall_dock(); strips(); }
// The update-now lever, cut through its arm (x = 98): at rest, and (ghost) at the end of its travel.
// Left: cut through the pad and arm (x = 98). Right: cut through the side arm and nub under the switch
// (x = 106.8). Orange at rest; blue at the end of its travel (drawn behind). Seen from +X: up is up.
module crop() { intersection() { children(); translate([60, 62, -12]) cube([60, 50, 20]); } }
if (view == "lever_section") {
    scale(4) for (k = [0, 1]) translate([k * 26, 0, 0]) {
        x = k == 0 ? lever_xc : SW6[0];
        color(C_CASE) cut_x(x) crop() fixed_body();
        color("seagreen") cut_x(x) crop() import("../reference/pcb.stl");
        color("royalblue") translate([0, 0, -1]) cut_x(x) crop() levers(true);
        color("darkorange") translate([0, 0, 1]) cut_x(x) crop() levers(false);
    }
}
// The back, straight on, with the badge's outlines drawn over it: the PCB band (red) and the bezel
// (black) are both inside the case's outline (E-D26: "the black part should be covered as well").
module outline_ring(w = 0.8) { difference() { offset(delta = w / 2) children(); offset(delta = -w / 2) children(); } }
if (view == "case_cover") {
    color(C_CASE) body(); color(C_LEG) leg();
    color("black") translate([0, 0, Z_OUT - 0.6]) linear_extrude(0.3) outline_ring() bezel_outline();
    color("red") translate([0, 0, Z_OUT - 1.0]) linear_extrude(0.3) outline_ring(1.2) pcb_outline();
}
