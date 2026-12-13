// Check fixture: Josh's USB-C plug in the badge's receptacle, with its cable bending out through
// the case's USB window into the dock's channel and down out of the dock's bottom edge (charging
// docked: plug in, then slide the case down onto the dock). Badge frame. Used by check_dock.py,
// which moves it with the case while the case slides on and off.
include <../../wall_dock.scad>
dock_part = "none";

cable_d   = 4.5;    // round cable just behind the plug's hard part (typical USB-C: 3.5-4.5)
cable_gap = 0.75;   // above the channel floor
s_len     = 26;     // the S-bend's length along Y (bend radius about 16 mm for an 11 mm offset)

z0 = PLUG_Z;                                            // leaves the plug on its axis
z1 = Z_FACE - chan_depth + cable_gap + cable_d / 2;     // runs down the channel
y0 = PLUG_Y1 - PLUG_L;                                  // the plug's tail
function zc(t) = z0 + (z1 - z0) * (1 - cos(180 * t)) / 2;
module node(y, z) translate([CHAN_X, y, z]) sphere(d = cable_d, $fn = 24);

import("../../reference/usb_plug.stl");
for (i = [0 : 15]) hull() { node(y0 - s_len * i / 16 + 0.01, zc(i / 16)); node(y0 - s_len * (i + 1) / 16, zc((i + 1) / 16)); }
hull() { node(y0 - s_len, z1); node(Y_BOT - 12, z1); }
