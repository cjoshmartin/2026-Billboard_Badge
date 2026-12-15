// The calendar case: a thin back with a print-in-place folding stand, two dovetail grooves for
// the wall dock, and two top-edge levers (case plan §2.1, E1 brief). PLA, printed back face down.
//
//   openscad -o stl/calendar_case.stl -D 'case_part="print"' calendar_case.scad    # as printed
//   openscad -o x.stl -D 'case_part="case"' calendar_case.scad                      # badge frame
//
// Modelled in the badge frame (badge.scad): origin at the bezel's centre, X as seen from the front,
// +Y up, Z 0 = the bezel's back face, the case behind it (Z < 0). The back face is Z_OUT; printing
// only moves it down onto the bed. Seen from the back, +X is on the LEFT.
//
// case_part:
//   print            the case as printed (back face on Z 0): body + levers + leg, folded
//   case             the same, in the badge frame
//   body             the case without the leg (fixed body + levers)
//   fixed            the case without the leg and without the levers
//   leg              the leg, folded (with its TPU-foot pockets)
//   leg_open         the leg turned to the hinge stop
//   leg_play         the folded leg moved hinge_clear + 0.1 toward the dock (worst case for the dock check)
//   levers           both levers at rest;  levers_pressed: at the end of their travel
//   (-D labels=false: no engraving, for the wall-thickness check)
//   none             nothing (when another file includes this one)

include <badge.scad>
include <dovetail.scad>
include <hinge.scad>

case_part = "case";
labels    = true;

// ---------------------------------------------------------------- shell
wall        = 1.6;    // side walls (old cover 2.0; the plan's 1.6)
clear_bezel = 0.25;   // bezel edge to wall, per side
clear_pcb   = 0.40;   // PCB edge to wall, per side
cavity      = 8.5;    // bezel back (Z 0) to the inside of the back plate: J1 reaches Z -7.2
back_t      = 1.2;    // the back plate (E-D3)
lip         = 1.0;    // snap lips: reach over the bezel's front face
lip_gap     = 0.15;   //   play between the bezel's front face and the lip
lip_h       = 1.8;    //   lip height: a flat lip_flat thick, then a 45-degree lead-in
lip_flat    = 0.8;    //   (old cover 0.4: its tips were under the 0.8 mm minimum)
rib_w       = 2.0;    // seat ribs on the bezel's back border
boss_r      = 5.0;    // lanyard bosses (old cover 5.5: narrowed to let the levers pass)
post_r      = 2.0;    // PCB support posts
POSTS = [[-62, 84], [-25, 75], [-8, 80], [20, 80], [65, 80],
         [-92, 100], [-55, 100], [15, 100], [45, 100], [90, 100]];

Z_IN   = -cavity;               // inside face of the back plate
Z_OUT  = -cavity - back_t;      // back face (the print bed)
X_IN   = BEZEL_X + clear_bezel; // inside of the side walls (bezel part)
X_OUT  = X_IN + wall;
Y_BOT  = -BEZEL_Y - clear_bezel - wall;   // bottom edge, outside
Y_TOP  = PCB_Y1 + clear_pcb + wall;       // top edge, outside
Y_TOP_IN = Y_TOP - wall;
WALL_TOP = BEZEL_T + lip_gap;   // side and bottom walls wrap the bezel up to here

// ---------------------------------------------------------------- back plate pattern
hex_af   = 11.0;   // hex hole across flats
hex_web  = 2.0;    // web between holes
hex_border = 3.0;  // solid border inside the walls
hex_top  = 53.0;   // solid above this (the PCB band)

// ---------------------------------------------------------------- dovetail grooves (dovetail.scad)
// Both at |x| = 95, clear of the battery (x -79.9 .. -15.3) and its lead (x -83.7 .. -68.7):
// at the plan's |x| = 78 the -X groove's strip would sit over the battery's protection board.
dt_x     = 95;     // groove centres, +/-
dt_len   = 132;    // groove length, mouth (bottom edge) to stop
dt_end   = 3.0;    // solid beyond the stop
dt_wall  = 2.0;    // strip material beside the groove
dt_strip_w = dt_groove_w() + 2 * dt_wall;
Y_STOP   = Y_BOT + dt_len;
// The groove's mouth (E2a, after the first print curled there and pinched the tongue): an entry
// funnel and a thicker, wider block round the mouth tied into the bottom wall. Inside the case only;
// the back face, the tongue and the dock are unchanged.
mouth_lead     = 0.8;   // extra gap per side at the mouth (E1: dt_lead 0.6 over 0.6 mm) ...
mouth_lead_len = 12;    //   ... tapering to dt_clear over this length
mouth_ch       = 1.0;   // 45-degree chamfer round the mouth's edge in the bottom face
mouth_len      = 16;    // the block round the mouth, from the bottom edge
mouth_t        = 6.0;   //   thickness from the back face (the strip is dt_strip_t(), 3.4)
mouth_w        = 20;    //   width (the strip is dt_strip_w, 14)
mouth_ramp     = 4;     //   45-degree-or-less ramp down to the strip

// ---------------------------------------------------------------- stand: U-shaped leg (hinge.scad)
leg_x      = 40;    // arm centres, +/-: straddle the USB window; the -X arm passes over the battery
arm_w      = 12;
arm_t      = 2.2;   // over the battery the rails top out at Z -6.58, under the keep-out's -6.32
foot_h     = 12;    // foot bar, along Y
foot_t     = 5.6;   // foot bar thickness (below the battery: room for the TPU pockets)
leg_ch     = 1.0;   // 45-degree chamfer on the leg's inner edges; the rails overhang it
leg_clear  = hinge_clear;   // every gap round the leg = the hinge's (Josh's 0.30)
rail_w     = 1.6;   // rail wall beside the slot
rail_lip   = 0.8;   // the rail's lip over the leg's chamfer is at least this thick
hinge_w    = 18;    // as the E0 coupon
hinge_y    = 34;    // hinge axis (badge Y); the leg reaches from here to the bottom wall
hinge_stop = 35;    // leg-to-back angle at the stop: 35 gives a 20.2-degree lean (E-D5) with this leg
                    // (hinge.scad's 40 assumed leg length = hinge height; the leg ends 1.9 mm short of it)
hinge_back_len = 14;
foot_bevel = hinge_stop - 20;   // the foot's end face sits flat on the desk at the stop (the leg is 15 deg off vertical)
tpu_w      = 10.0;  // TPU foot pockets, square to the bevelled end face
tpu_h      = 2.6;   //   across the face
tpu_d      = 2.5;   //   deep
Y_FOOT     = Y_BOT + wall + leg_clear;   // the folded foot's end, just inside the bottom wall
HINGE_AXIS_Z = Z_OUT + hinge_r;

// ---------------------------------------------------------------- top-edge levers
// Each is one rigid body on a flexure: a pad in the top wall (pressed down, -Y), a neck that bends
// at the top of an ear (Z_PIV), and an arm along the back to a nub under the switch's plunger.
lever_xc   = 98;    // arm and pad centre, +/-: between the lanyard boss and the power switch
lever_arm_w = 5;
lever_rib_w = 3;
lever_rib_top = -3.0;   // stiffening rib on the arm (PCB back is at -1.6)
lever_side_t = 2.3;     // side arm to the switch: Z_OUT .. -7.4
pad_w      = 8;     // pad (a section of the top wall), along X
slit       = 0.6;
ear_w      = 16;    // fixed ear round the pad, rising to Z ear_top
ear_top    = 5.0;   // = the bezel's front plane
lintel_t   = 1.2;   // ear above the neck
neck_h     = 2.0;   // the flexure: bends about X when the pad is pressed
neck_t     = 0.84;  //   two 0.42 mm perimeters
Z_PIV      = ear_top - lintel_t - neck_h / 2;    // pivot line (the neck's middle)
Y_PIV      = Y_TOP - wall / 2;
nub_r      = 1.5;
nub_gap    = 0.30;  // nub to plunger at rest (old cover's BUTTON_GAP)
sw_travel  = 0.25;  // tact switch travel
PLUNGER_Z  = PCB_BACK - TACT_H;   // -6.6
LEVERS = [[-1, SW4, "A"], [1, SW6, "U"]];   // [side, switch, label]; "U" = the update arrow

// ---------------------------------------------------------------- openings
usb_win    = [-11.5, 3.5, 6.0, 57.0];   // x0 x1 y0 y1: the plug drops in here; the cable bends out
usb_win_r  = 2.5;
tube_r     = 2.6;   // RESET / BOOT guide tubes
clip_r     = 1.6;   // paper-clip hole
led_r      = 1.2;
label_depth = 0.4;
label_font = "Liberation Sans:style=Bold";

assert(hinge_clear == 0.30, "hinge_clear must be E0's pick, 0.30");
assert(dt_clear == 0.20, "dt_clear must be E0's pick, 0.20");
assert(dt_depth(dt_clear + mouth_lead + mouth_ch) + 1.0 <= mouth_t, "mouth block: under 1 mm over the funnel's mouth");
assert(dt_groove_w(dt_clear + mouth_lead + mouth_ch) + 2 * 1.0 <= mouth_w, "mouth block: walls under 1 mm beside the mouth");

_e = 0.01;
function lever_angle(sw) = atan((nub_gap + sw_travel) / (Y_PIV - sw[1]));  // end of travel, degrees

// ================================================================= helpers
module slab(z0, z1) { translate([0, 0, z0]) linear_extrude(height = z1 - z0) children(); }
module box(x0, x1, y0, y1, z0, z1) { translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]); }
module pyramid(c) { rotate([0, 0, 45]) cylinder(r1 = c * sqrt(2), r2 = 0, h = c, $fn = 4); }
// A 2-D outline extruded t tall with a 45-degree chamfer ch on its top edges.
module chamfered(t, ch) { minkowski() { linear_extrude(height = t - ch) offset(delta = -ch) children(); pyramid(ch); } }
module inner_outline(off = 0) { union() { bezel_outline(clear_bezel + off); pcb_outline(clear_pcb + off); } }
module outer_outline() inner_outline(wall);

// ================================================================= shell
module shell() {
    difference() {
        slab(Z_OUT, 0) outer_outline();
        slab(Z_IN, 1) inner_outline();
    }
    // bezel wrap: left, right and bottom walls up to WALL_TOP (not across the top: the PCB is there)
    intersection() {
        slab(0, WALL_TOP) difference() { bezel_outline(clear_bezel + wall); bezel_outline(clear_bezel); }
        box(-200, 200, -200, BEZEL_Y - BEZEL_R, -1, 50);   // up to where the corners round: no thin tip
    }
    snap_lips();
    seat_ribs();
}

// Snap lips (the old cover's): short segments so the long walls can flex. Flat underside, 45-degree lead-in.
module snap_lips() {
    intersection() {
        difference() {
            slab(WALL_TOP, WALL_TOP + lip_h) bezel_outline(clear_bezel + wall);
            slab(WALL_TOP - _e, WALL_TOP + lip_flat) bezel_outline(clear_bezel - lip);
            hull() {
                slab(WALL_TOP + lip_flat, WALL_TOP + lip_flat + _e) bezel_outline(clear_bezel - lip);
                slab(WALL_TOP + lip_h + _e, WALL_TOP + lip_h + 2 * _e) bezel_outline(clear_bezel - lip + lip_h - lip_flat + _e);
            }
        }
        union() {
            for (x = [[-95, -45], [-25, 25], [45, 95]]) box(x[0], x[1], -200, -60, -1, 50);
            for (s = [-1, 1], y = [[-65, -20], [15, 55]]) box(s < 0 ? -200 : 100, s < 0 ? -100 : 200, y[0], y[1], -1, 50);
        }
    }
}

// Seat ribs: press the bezel's back border (outside the display pocket) against the lips.
// The bottom one is cut where the folded foot bar passes.
module seat_ribs() {
    fx = leg_x + arm_w / 2 + leg_clear + 0.5;
    for (x = [[-112, -fx], [fx, 112]]) box(x[0], x[1], -81, -79, Z_IN - _e, 0);
    box(108.7, 110.7, -79, 54.5, Z_IN - _e, 0);
    box(-X_IN - _e, -112, -81, 54.5, Z_IN - _e, 0);
}

module bosses_and_posts() {
    for (p = LANYARD) {
        translate([p[0], p[1], Z_IN - _e]) cylinder(r = boss_r, h = PCB_BACK - Z_IN + _e, $fn = 48);
        translate([p[0], p[1], PCB_BACK - _e]) cylinder(r = LANYARD_R - 0.25, h = -PCB_BACK + _e, $fn = 48);
    }
    for (p = POSTS) translate([p[0], p[1], Z_IN - _e]) cylinder(r = post_r, h = PCB_BACK - Z_IN + _e, $fn = 32);
    // RESET / BOOT guide tubes, up to 0.6 short of the switches
    for (p = [SW1, SW2]) translate([p[0], p[1], Z_IN - _e])
        cylinder(r = tube_r, h = PCB_BACK - SMALL_SW_H - 0.6 - Z_IN + _e, $fn = 40);
}

// ================================================================= dovetail strips and grooves
module groove_strips() {
    for (s = [-1, 1]) translate([s * dt_x - dt_strip_w / 2, Y_BOT, Z_OUT])
        cube([dt_strip_w, dt_len + dt_end, dt_strip_t()]);
    mouth_blocks();
}
// Round each groove's mouth: a block mouth_w x mouth_len x mouth_t, merged into the bottom wall,
// ramping down to the strip. It stiffens the strip's free end against curling and leaves walls
// round the funnel (which reaches up to dt_depth(...) + mouth_lead + mouth_ch at the mouth).
module mouth_blocks() {
    for (s = [-1, 1]) hull() {
        box(s * dt_x - mouth_w / 2, s * dt_x + mouth_w / 2, Y_BOT, Y_BOT + mouth_len, Z_OUT, Z_OUT + mouth_t);
        box(s * dt_x - dt_strip_w / 2, s * dt_x + dt_strip_w / 2, Y_BOT, Y_BOT + mouth_len + mouth_ramp,
            Z_OUT, Z_OUT + dt_strip_t());
    }
}
module grooves() {
    for (s = [-1, 1]) translate([s * dt_x, Y_BOT, Z_OUT])
        dt_groove(dt_len, lead = mouth_lead, lead_len = mouth_lead_len, mouth_ch = mouth_ch);
}

// ================================================================= the leg
// The outlines reach 2 mm past the end; the bevel trims the leg, slot_end() trims the slot.
module arm_outline() { for (s = [-1, 1]) translate([s * leg_x - arm_w / 2, Y_FOOT - 2]) square([arm_w, hinge_y - 8 - Y_FOOT + 2]); }
module foot_outline() { translate([-leg_x - arm_w / 2, Y_FOOT - 2]) square([2 * leg_x + arm_w, foot_h + 2]); }
function rail_top(t) = t + leg_clear * (sqrt(2) - 1) + rail_lip;
FOOT_X = leg_x + arm_w / 2;   // the foot bar's half length
module leg_outline() { union() { arm_outline(); foot_outline(); } }
// below this the slot has rails; above it (up to the hinge) a plain box clears the hinge
function slot_top() = hinge_y - 10;

// The bevelled end face: through (Y_FOOT, Z_OUT + foot_land), leaning back by foot_bevel.
foot_land = 0.8;
function bevel_y(z) = Y_FOOT + max(0, z - Z_OUT - foot_land) * tan(foot_bevel);
TPU_Z = Z_OUT + (foot_land + foot_t) / 2;          // middle of the bevelled face
// Frame on the bevelled face, at its middle: +Y into the foot (square to the face), +Z up the face.
module on_bevel(x) { translate([x, bevel_y(TPU_Z), TPU_Z]) rotate([-foot_bevel, 0, 0]) children(); }
module tpu_pockets() {
    for (s = [-1, 1]) on_bevel(s * leg_x) translate([-tpu_w / 2, -1, -tpu_h / 2]) cube([tpu_w, tpu_d + 1, tpu_h]);
}
module leg() {
    difference() {
        translate([0, 0, Z_OUT]) union() {
            chamfered(arm_t, leg_ch) arm_outline();
            chamfered(foot_t, leg_ch) foot_outline();
        }
        // end face bevelled so it sits flat on the desk at the stop, above a short square land
        // (no thin wedge where it meets the bed)
        translate([0, Y_FOOT, Z_OUT + foot_land]) rotate([-foot_bevel, 0, 0]) translate([-200, -20, 0]) cube([400, 20, 20]);
        translate([-200, Y_FOOT - 20, Z_OUT - 1]) cube([400, 20, 20]);
        tpu_pockets();
    }
    for (s = [-1, 1]) translate([s * leg_x - hinge_w / 2, hinge_y, Z_OUT])
        hinge_leg(hinge_w, hinge_clear, leg_len = 9.5, leg_t = arm_t - 0.01);
}
module leg_open(a = hinge_stop) {
    translate([0, hinge_y, HINGE_AXIS_Z]) rotate([a, 0, 0]) translate([0, -hinge_y, -HINGE_AXIS_Z]) leg();
}

// The slot the leg folds into: its outline grown by leg_clear, with 45-degree walls over the
// leg's chamfers (they hold it from swinging into the case), capped at the rails' top.
module slot(t) {
    h1 = t - leg_ch + leg_clear * (sqrt(2) - 1);
    translate([0, 0, Z_OUT - 1]) intersection() {
        union() {
            minkowski() { linear_extrude(height = h1 + 1) offset(delta = leg_clear - leg_ch) children(); pyramid(leg_ch); }
            linear_extrude(height = rail_top(t) + 1 + _e) offset(delta = leg_clear - leg_ch) children();
        }
        translate([-300, -300, 0]) cube([600, 600, rail_top(t) + 1 + _e]);
    }
}
// The slot and rails run from the bottom wall's inside face up to slot_top().
module slot_clip() { translate([-300, Y_BOT + wall, 0]) square([600, slot_top() - Y_BOT - wall]); }
module ring(r_in, r_out) { difference() { offset(delta = r_out) children(); offset(delta = r_in) children(); } }
module rails() {
    intersection() {
        translate([0, 0, Z_OUT]) union() {
            linear_extrude(height = rail_top(arm_t)) ring(leg_clear - leg_ch, leg_clear + rail_w) arm_outline();
            linear_extrude(height = rail_top(foot_t)) difference() {
                ring(leg_clear - leg_ch, leg_clear + rail_w) foot_outline();
                offset(delta = leg_clear + rail_w + _e) arm_outline();
            }
        }
        translate([0, 0, -50]) linear_extrude(height = 100) intersection() { slot_clip(); inner_outline(); }
    }
}
module leg_clearance() {
    intersection() {
        union() {
            slot(arm_t) arm_outline();
            slot(foot_t) foot_outline();
        }
        translate([0, 0, -50]) linear_extrude(height = 100) slot_clip();
    }
    // round each hinge: a plain box, refilled by hinge_back()
    for (s = [-1, 1]) translate([s * leg_x - hinge_w / 2 - leg_clear, slot_top(), Z_OUT - 1])
        cube([hinge_w + 2 * leg_clear, hinge_y + hinge_near(hinge_clear) - slot_top(), 2 * hinge_r + 4]);
}
module hinge_backs() {
    for (s = [-1, 1]) translate([s * leg_x - hinge_w / 2, hinge_y, Z_OUT])
        hinge_back(hinge_w, hinge_clear, back_len = hinge_back_len, back_t = back_t);
}

// ================================================================= levers
module lever_arm2d(side, sw) {   // footprint in the back plate: arm + side arm to the switch
    xc = side * lever_xc;
    translate([xc - lever_arm_w / 2, sw[1] - 3]) square([lever_arm_w, Y_TOP_IN - sw[1] + 3 + _e]);
    translate([min(xc, sw[0] + side * nub_r), sw[1] - 3]) square([abs(sw[0] - xc) + nub_r, 6]);
}
module lever(side, sw, txt) {
    xc = side * lever_xc;
    union() {
        // arm in the back plate, its rib, the side arm and the nub
        slab(Z_OUT, Z_IN) lever_arm2d(side, sw);
        box(xc - lever_rib_w / 2, xc + lever_rib_w / 2, sw[1] + 3, Y_TOP_IN + _e, Z_IN - _e, lever_rib_top);
        slab(Z_IN - _e, Z_OUT + lever_side_t) lever_arm2d(side, sw);
        translate([sw[0], sw[1], Z_IN]) cylinder(r = nub_r, h = PLUNGER_Z - nub_gap - Z_IN, $fn = 32);
        // the pad: a section of the top wall, then the neck up to the lintel
        difference() {
            box(xc - pad_w / 2, xc + pad_w / 2, Y_TOP_IN, Y_TOP, Z_OUT, Z_PIV - neck_h / 2);
            if (labels) pad_label(xc, txt);
        }
        box(xc - pad_w / 2, xc + pad_w / 2, Y_PIV - neck_t / 2, Y_PIV + neck_t / 2, Z_PIV - neck_h / 2 - _e, Z_PIV + neck_h / 2 + _e);
    }
}
module lever_cut(side, sw) {     // frees the lever from the case body
    xc = side * lever_xc;
    slab(Z_OUT - 1, Z_IN + _e) offset(delta = slit) lever_arm2d(side, sw);
    box(xc - pad_w / 2 - slit, xc + pad_w / 2 + slit, Y_TOP_IN - slit, Y_TOP + 1, Z_OUT - 1, Z_PIV + neck_h / 2);
}
module ear(side) {
    xc = side * lever_xc;
    hull() {
        box(xc - ear_w / 2, xc + ear_w / 2, Y_TOP_IN, Y_TOP, -_e, _e);
        box(xc - ear_w / 2 + 3, xc + ear_w / 2 - 3, Y_TOP_IN, Y_TOP, ear_top - _e, ear_top);
    }
}
module levers(pressed = false) {
    for (l = LEVERS) {
        a = pressed ? lever_angle(l[1]) : 0;
        translate([0, Y_PIV, Z_PIV]) rotate([-a, 0, 0]) translate([0, -Y_PIV, -Z_PIV]) lever(l[0], l[1], l[2]);
    }
}

// ================================================================= labels
module back_text(x, y, txt, size = 3.2) {   // engraved in the back face, reads from behind
    translate([x, y, Z_OUT - _e]) mirror([1, 0, 0]) linear_extrude(height = label_depth + _e)
        text(txt, size = size, font = label_font, halign = "center", valign = "center");
}
module update_arrow(r = 2.2, w = 0.8) {   // the "update now" mark: an open circle with an arrowhead
    difference() { circle(r = r + w / 2, $fn = 48); circle(r = r - w / 2, $fn = 48); polygon([[0, 0], [5, 3], [5, -1]]); }
    translate([r * cos(31), r * sin(31)]) rotate(121) polygon([[-1.3, 0], [1.3, 0], [0, 1.6]]);
}
module pad_label(xc, txt) {   // on the pad's top face (+Y), upright for someone looking down at the top edge
    translate([xc, Y_TOP + _e, -5.5]) rotate([90, 0, 0]) rotate([0, 0, 180]) mirror([1, 0, 0])
        linear_extrude(height = label_depth + _e)
            if (txt == "U") update_arrow(); else text(txt, size = 4.5, font = label_font, halign = "center", valign = "center");
}
module lift_arrow2d() {
    text("LIFT", size = 5, font = label_font, halign = "center", valign = "center");
    translate([0, 6]) polygon([[-2.5, 0], [2.5, 0], [0, 4]]);
    translate([-0.6, 3.6]) square([1.2, 2.6]);
}
module case_labels() {
    back_text(SW1[0], SW1[1] + 5.2, "RESET");
    back_text(SW2[0], SW2[1] - 5.2, "BOOT");
    translate([LIFT_AT[0], LIFT_AT[1], Z_OUT - _e]) mirror([1, 0, 0]) linear_extrude(height = label_depth + _e) lift_arrow2d();
}
LIFT_AT = [67, -76];

// ================================================================= openings and the back pattern
module openings() {
    slab(Z_OUT - 1, Z_IN + 0.5) rrect2(usb_win[0], usb_win[1], usb_win[2], usb_win[3], usb_win_r);
    for (p = [SW1, SW2]) translate([p[0], p[1], Z_OUT - 1]) cylinder(r = clip_r, h = 20, $fn = 32);
    for (p = LANYARD) translate([p[0], p[1], Z_OUT - 1]) cylinder(r = 2.4, h = 20, $fn = 32);
    for (p = [LED_CHG, LED_STAT]) translate([p[0], p[1], Z_OUT - 1]) cylinder(r = led_r, h = Z_IN - Z_OUT + 1.5, $fn = 24);
}

// Solid zones of the back plate, [x0, x1, y0, y1]: no hex hole comes within hex_web of them.
function solid_zones() = concat(
    [for (s = [-1, 1]) [s * dt_x - dt_strip_w / 2 - 1, s * dt_x + dt_strip_w / 2 + 1, -200, 200]],       // groove strips
    [for (s = [-1, 1]) [s * dt_x - mouth_w / 2 - 1, s * dt_x + mouth_w / 2 + 1, -200, Y_BOT + mouth_len + 1]],  // mouth blocks
    [for (s = [-1, 1]) let(x0 = s * leg_x - arm_w / 2 - leg_clear - rail_w, x1 = x0 + arm_w + 2 * (leg_clear + rail_w))
        [x0, x1, -200, hinge_y + hinge_back_len + 1]],                                                    // arms, hinges
    [for (s = [-1, 1]) [s * leg_x - hinge_w / 2 - 1.5, s * leg_x + hinge_w / 2 + 1.5, slot_top() - 1, hinge_y + hinge_back_len + 1]],
    [[-leg_x - arm_w / 2 - 2, leg_x + arm_w / 2 + 2, -200, Y_FOOT + foot_h + leg_clear + rail_w]],       // foot bar
    [[usb_win[0] - 2, usb_win[1] + 2, usb_win[2] - 2, 200]],                                            // USB window
    [[-112, 112, -82, -78], [107.7, 112, -200, 200], [-200, -111, -200, 200]],                           // seat ribs
    [[LIFT_AT[0] - 13, LIFT_AT[0] + 13, LIFT_AT[1] - 6, LIFT_AT[1] + 12]]                                // LIFT label
);
function rect_dist(p, r) = let(dx = max(r[0] - p[0], 0, p[0] - r[1]), dy = max(r[2] - p[1], 0, p[1] - r[3])) sqrt(dx * dx + dy * dy);
function hex_ok(p, R) =
    p[0] - R >= -X_IN + hex_border && p[0] + R <= X_IN - hex_border &&
    p[1] - R >= Y_BOT + wall + hex_border && p[1] + R <= hex_top &&
    min([for (z = solid_zones()) rect_dist(p, z)]) >= R + hex_web;
module hex_holes() {
    R  = hex_af / sqrt(3);                 // circumradius (flat-topped: vertices on +/-X)
    P  = (hex_af + hex_web) / sqrt(3);     // pitch circumradius
    dx = 1.5 * P;  dy = hex_af + hex_web;
    for (i = [-12 : 12], j = [-9 : 6]) {
        p = [i * dx, j * dy + (i % 2 == 0 ? 0 : dy / 2)];
        if (hex_ok(p, R)) translate([p[0], p[1], Z_OUT - 1]) cylinder(r = R, h = back_t + 1 + _e, $fn = 6);
    }
}


// ================================================================= the case
module fixed_body() {
    difference() {
        union() {
            shell();
            bosses_and_posts();
            groove_strips();
            rails();
            for (l = LEVERS) ear(l[0]);
        }
        grooves();
        leg_clearance();
        openings();
        hex_holes();
        for (l = LEVERS) lever_cut(l[0], l[1]);
        if (labels) case_labels();
    }
    hinge_backs();
}
module body(pressed = false) { fixed_body(); levers(pressed); }
module case_assembly() { body(); leg(); }

// ================================================================= info for the checks (make: build/case_info.json)
echo(str("CASE_INFO={",
    "\"Z_OUT\":", Z_OUT, ",\"Z_IN\":", Z_IN, ",\"Y_BOT\":", Y_BOT, ",\"Y_TOP\":", Y_TOP, ",\"X_OUT\":", X_OUT,
    ",\"front_z\":", WALL_TOP + lip_h,
    ",\"hinge_y\":", hinge_y, ",\"hinge_axis_z\":", HINGE_AXIS_Z, ",\"hinge_stop\":", hinge_stop,
    ",\"hinge_clear\":", hinge_clear, ",\"dt_clear\":", dt_clear, ",\"dt_snug_clear\":", dt_snug_clear,
    ",\"dt_x\":", dt_x, ",\"mouth_lead\":", mouth_lead, ",\"mouth_lead_len\":", mouth_lead_len, ",\"mouth_ch\":", mouth_ch, ",\"mouth_roof\":", dt_depth(dt_clear + mouth_lead + mouth_ch), ",\"mouth_half\":", dt_mouth_w(dt_clear + mouth_lead + mouth_ch) / 2, ",\"dt_len\":", dt_len, ",\"dt_snug_len\":", dt_snug_len, ",\"dt_taper_len\":", dt_taper_len,
    ",\"y_stop\":", Y_STOP, ",\"y_foot\":", Y_FOOT, ",\"foot_t\":", foot_t, ",\"foot_land\":", foot_land, ",\"foot_bevel\":", foot_bevel,
    ",\"leg_x\":", leg_x, ",\"arm_w\":", arm_w,
    ",\"usb_win\":", usb_win,
    ",\"piv\":[", Y_PIV, ",", Z_PIV, "]",
    ",\"plunger_z\":", PLUNGER_Z, ",\"nub_gap\":", nub_gap, ",\"sw_travel\":", sw_travel,
    ",\"holes\":{\"RESET\":", SW1, ",\"BOOT\":", SW2, "}",
    "}"));
for (l = LEVERS) echo(str("LEVER={\"label\":\"", l[2], "\",\"sw\":", l[1], ",\"angle\":", lever_angle(l[1]),
    ",\"xc\":", l[0] * lever_xc, ",\"lift\":", nub_gap + sw_travel, ",\"neck\":[", l[0] * lever_xc - pad_w / 2, ",",
    l[0] * lever_xc + pad_w / 2, ",", Y_PIV - 1, ",", Y_PIV + 1, ",", Z_PIV, ",", Z_PIV + neck_h, "]}"));

// ================================================================= parts
if (case_part == "print") translate([0, 0, -Z_OUT]) case_assembly();
else if (case_part == "case") case_assembly();
else if (case_part == "body") body();
else if (case_part == "fixed") fixed_body();
else if (case_part == "leg") leg();
else if (case_part == "leg_open") leg_open();
else if (case_part == "leg_play") translate([0, 0, -(hinge_clear + 0.1)]) leg();
else if (case_part == "levers") levers(false);
else if (case_part == "levers_pressed") levers(true);
else if (case_part == "none") { }
else assert(false, str("calendar_case.scad: unknown case_part ", case_part));
