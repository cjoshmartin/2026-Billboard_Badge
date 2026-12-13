// The wall dock (case plan §2.2): stays on the wall on four pairs of Command Large Picture Hanging
// Strips (17206); the case slides down onto its two dovetail tongues and lifts straight up off them.
// PLA, printed wall side down.
//
//   openscad -o stl/wall_dock.stl -D 'dock_part="print"' wall_dock.scad   # as printed
//   openscad -o x.stl -D 'dock_part="docked"' wall_dock.scad              # badge frame, docked
//
// Modelled in the badge frame, docked: its face (the plane the case's back rests on) is the case's
// back face, Z_OUT; it reaches back to the wall side at Z_OUT - dock_t. Printing only moves the wall
// side down onto the bed. The dock shares the joint's numbers with the case through calendar_case.scad.
//
// dock_part: print | docked | none

include <calendar_case.scad>
case_part = "none";
dock_part = "docked";

dock_t       = 8.4;    // wall side to face: the USB-C channel (7.2 deep) plus its 1.2 floor
dock_relief  = 1.0;    // everything but the tongue bars stays this far off the case's back
dock_frame_t = 3.0;    // pad bars and rails, from the wall side
dock_gap_bot = 2.0;    // the dock's bottom edge sits this far above the case's
bar_w        = 16;     // tongue bars, centred on dt_x
rail_h       = 10;     // top, middle and bottom rails (along Y)
// USB-C channel: Josh's plug is 10.04 x 5.5; the channel passes it with 3 mm a side and 1.7 above
chan_w       = 16;
chan_depth   = 7.2;    // from the face; the floor under it is dock_t - chan_depth = 1.2
chan_wall    = 1.6;
CHAN_X       = PLUG_X;
// Strip pads: 17206 strips are 19.1 x 92.7 mm (3M); upright, outlined by a shallow groove
strip_w      = 19.1;
strip_l      = 92.7;
pad_margin   = 0.6;    // round the strip, inside the outline
pad_x        = [-70, -30, 30, 70];
pad_bar_w    = 24;
outline_w    = 0.8;
outline_d    = 0.4;
level_w      = 0.6;    // level line, engraved across the face of the top rail
notch        = 2.0;    // centre notches: V in the channel floor's top and bottom edges

DOCK_Y0 = Y_BOT + dock_gap_bot;
DOCK_Y1 = Y_STOP;                    // the tongues' top ends meet the grooves' stops
DOCK_H  = DOCK_Y1 - DOCK_Y0;
DOCK_X  = dt_x + bar_w / 2;          // half width
Z_FACE  = Z_OUT;                     // contact plane
Z_WALL  = Z_OUT - dock_t;
PAD_Y   = (DOCK_Y0 + DOCK_Y1) / 2;

module dbox(x0, x1, y0, y1, z0, z1) { translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]); }

module dock_frame() {
    zr = Z_FACE - dock_relief;   // the relieved face
    zf = Z_WALL + dock_frame_t;
    // tongue bars, full thickness: the only part that touches the case (with the tongues)
    for (s = [-1, 1]) dbox(s * dt_x - bar_w / 2, s * dt_x + bar_w / 2, DOCK_Y0, DOCK_Y1, Z_WALL, Z_FACE);
    // strip pad bars
    for (x = pad_x) dbox(x - pad_bar_w / 2, x + pad_bar_w / 2, DOCK_Y0, DOCK_Y1, Z_WALL, zf);
    // rails across, interrupted by the channel
    for (y = [DOCK_Y0, PAD_Y - rail_h / 2, DOCK_Y1 - rail_h], side = [-1, 1]) {
        x0 = side < 0 ? -DOCK_X : CHAN_X + chan_w / 2;
        x1 = side < 0 ? CHAN_X - chan_w / 2 : DOCK_X;
        dbox(x0, x1, y, y + rail_h, Z_WALL, zf);
    }
    // the channel: floor and walls
    dbox(CHAN_X - chan_w / 2 - chan_wall, CHAN_X + chan_w / 2 + chan_wall, DOCK_Y0, DOCK_Y1, Z_WALL, zr);
}
module channel_cut() {
    dbox(CHAN_X - chan_w / 2, CHAN_X + chan_w / 2, DOCK_Y0 - 1, DOCK_Y1 + 1, Z_FACE - chan_depth, Z_FACE + 1);
    // centre notches at x = 0 in the floor's top and bottom edges
    for (y = [DOCK_Y0, DOCK_Y1]) translate([0, y, Z_WALL - 1])
        linear_extrude(height = dock_t) polygon([[-notch / 2, y == DOCK_Y0 ? -0.01 : 0.01], [notch / 2, y == DOCK_Y0 ? -0.01 : 0.01],
                                                  [0, y == DOCK_Y0 ? notch : -notch]]);
}
module pad_outlines() {   // grooves in the wall side round each strip
    for (x = pad_x) translate([x, PAD_Y, Z_WALL - 0.01]) linear_extrude(height = outline_d + 0.01) difference() {
        square([strip_w + 2 * pad_margin + 2 * outline_w, strip_l + 2 * pad_margin + 2 * outline_w], center = true);
        square([strip_w + 2 * pad_margin, strip_l + 2 * pad_margin], center = true);
    }
}
module level_line() {     // across the top rail's face, either side of the channel
    zf = Z_WALL + dock_frame_t;
    for (side = [-1, 1]) {
        x0 = side < 0 ? -DOCK_X + 2 : CHAN_X + chan_w / 2 + chan_wall + 1;
        x1 = side < 0 ? CHAN_X - chan_w / 2 - chan_wall - 1 : DOCK_X - 2;
        dbox(x0, x1, DOCK_Y1 - rail_h / 2 - level_w / 2, DOCK_Y1 - rail_h / 2 + level_w / 2, zf - outline_d, zf + 0.01);
    }
}
module dock_lift_label() {  // "LIFT" and an up arrow on the middle rail's face
    zf = Z_WALL + dock_frame_t;
    translate([50, PAD_Y - 2.5, zf - outline_d]) linear_extrude(height = outline_d + 0.01) scale(0.7) lift_arrow2d();
}
module tongues() {
    for (s = [-1, 1]) translate([s * dt_x, DOCK_Y0, Z_FACE]) dt_tongue(DOCK_Y1 - DOCK_Y0);
}
module wall_dock() {
    difference() {
        union() { dock_frame(); tongues(); }
        channel_cut();
        pad_outlines();
        level_line();
        if (labels) dock_lift_label();
    }
}

echo(str("DOCK_INFO={\"y0\":", DOCK_Y0, ",\"y1\":", DOCK_Y1, ",\"x\":", DOCK_X, ",\"z_face\":", Z_FACE, ",\"z_wall\":", Z_WALL,
         ",\"relief\":", dock_relief, ",\"bar_w\":", bar_w, ",\"chan\":[", CHAN_X - chan_w / 2, ",", CHAN_X + chan_w / 2, ",",
         Z_FACE - chan_depth, "],\"floor\":", dock_t - chan_depth, ",\"pads\":", pad_x, ",\"pad_y\":", PAD_Y, "}"));

if (dock_part == "print") translate([0, 0, -Z_WALL]) wall_dock();
else if (dock_part == "docked") wall_dock();
else if (dock_part == "none") { }
else assert(false, str("wall_dock.scad: unknown dock_part ", dock_part));
