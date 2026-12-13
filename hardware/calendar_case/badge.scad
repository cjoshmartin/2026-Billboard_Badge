// The badge as measured: positions and sizes the case is built around. Library only.
// Facts, not tunables: from hardware/back_cover/billboard_back_cover.py (the PCB and STEP files),
// E0's reference parts (reference/placement.json) and Josh's measurements (case plan §1).
//
// Badge frame, mm: origin at the bezel's centre, X as seen from the FRONT, +Y toward the lanyard
// holes, Z 0 = the bezel's back face (= the display's back and the PCB's front), +Z toward the viewer.
// Seen from the back, +X is on the LEFT.

// ---- printed bezel ----
BEZEL_X = 113.8;          // half width (227.6)
BEZEL_Y = 83.56;          // half height (167.12)
BEZEL_R = 3.0;
BEZEL_T = 5.0;            // Z 0 .. 5
POCKET  = [-111.4, 105.6, -75.76, 81.94];   // display pocket in the bezel's back (x0, x1, y0, y1)

// ---- PCB (behind the top of the display) ----
PCB_X  = 112.8;           // half width (225.6)
PCB_Y0 = 55.74;
PCB_Y1 = 105.74;
PCB_R  = 6.0;
PCB_T  = 1.6;
PCB_BACK = -PCB_T;        // Z of the PCB's back face
LANYARD = [[-106.8, 99.74], [106.8, 99.74]];   // 8 mm holes
LANYARD_R = 4.0;

// ---- parts on the PCB's back ----
TACT_H  = 5.0;            // 6 x 6 tact switches: plunger at PCB_BACK - TACT_H = -6.6
TACT_HALF = [3.3, 3.0];   // half size of the switch body, x and y
SW4 = [-106.8, 70.0];     // User A
SW5 = [-106.8, 87.0];     // Menu -   (covered)
SW6 = [ 106.8, 87.0];     // update now (GPIO15; silkscreen "Menu +")
SW7 = [ 106.8, 70.0];     // User B   (broken, covered)
SW1 = [-13.0, 96.0];      // RESET (EN)
SW2 = [-39.25, 84.0];     // BOOT (IO0)
SMALL_SW_H = 1.95;
SW3   = [-94.0, -86.3, 67.4, 76.57];    // power slide (covered), Z down to PCB_BACK - 4.6
USB1  = [-8.92, 0.92, 55.0, 62.93];     // USB-C receptacle, opens downward (-Y) at y 55
J1    = [-78.9, -70.6, 58.25, 67.45];   // battery connector, Z down to -7.2
LED_CHG  = [-71.2, 69.29];              // D4, charge LED
LED_STAT = [-38.8, 96.6];               // D6, status LED

// ---- the battery, stuck on the display's back (E0, from Josh's photo and calipers) ----
BATT_BOX  = [-79.865, -15.335, -44.427, 7.227];   // reference/battery_505060.stl bounds (x0, x1, y0, y1)
BATT_T    = 5.32;                                  // proud of the display back: Z -5.32 .. 0
LEAD_BOX  = [-83.7, -68.7, 3.2, 61.75];            // reference/battery_lead.stl bounds (the lead's lane)

// ---- Josh's USB-C plug (hard part), centred on the receptacle (reference/usb_plug.stl) ----
PLUG_W = 10.04;  PLUG_T = 5.5;  PLUG_L = 22.97;
PLUG_X = -4.0;   PLUG_Z = -2.75;                   // axis: x and Z of the receptacle's centre
PLUG_Y1 = 55.0;                                    // the plug's top end at the receptacle's mouth

// ---- outlines ----
module rrect2(x0, x1, y0, y1, r) {
    rr = max(min(r, (x1 - x0) / 2 - 0.01, (y1 - y0) / 2 - 0.01), 0.2);
    translate([x0 + rr, y0 + rr]) offset(r = rr) square([x1 - x0 - 2 * rr, y1 - y0 - 2 * rr]);
}
module bezel_outline(off = 0) rrect2(-BEZEL_X - off, BEZEL_X + off, -BEZEL_Y - off, BEZEL_Y + off, BEZEL_R + off);
module pcb_outline(off = 0)   rrect2(-PCB_X - off, PCB_X + off, PCB_Y0 - off, PCB_Y1 + off, PCB_R + off);
