// Sliding dovetail joint between the calendar case and its wall dock (case plan §2.3).
// Used by coupons.scad (E0), calendar_case.scad and wall_dock.scad (E1). Library only: it draws
// nothing when opened on its own.
//
//   use <dovetail.scad>   (or include <dovetail.scad> to get the parameters too)
//
// Frame of every module here, in mm:
//   Y  the slide axis. y = 0 is the groove's open mouth (the case's bottom edge); y = len is the
//      closed end, the stop. The case slides DOWN (-Y) onto the dock and lifts UP (+Y) off it.
//   Z  away from the mating face. z = 0 is the face where the case's back meets the dock.
//      dt_groove() is a cavity going into +Z (subtract it from the case, back face at z = 0).
//      dt_tongue() stands on z = 0 and grows into +Z (add it to the dock, its face at z = 0).
//      Both parts print with that face on the bed, so this frame is also their print frame.
//      To assemble, mirror the dock in Z: mirror([0, 0, 1]) dt_tongue(...).
//   X  across the joint, centred on x = 0.
//
// The profile, from Sleeper Agent's dock (its case plan §3.13), widened for a part about 10x
// heavier. Across a tongue, from its root up:
//   a straight neck (dt_neck_w wide, dt_neck_h tall), 45-degree flanks widening by dt_undercut per
//   side, an optional straight band (dt_flat), then 45-degree chamfers (dt_chamfer) on its top edges.
// The groove is that profile grown by the gap all round (offset, delta), plus a 45-degree flare
// (dt_flare) at its mouth in the back face, so no edge of either part is a knife edge. Along Y:
//   a lead-in (dt_lead) that opens the groove's mouth, the gap dt_clear for most of the length,
//   a taper (dt_taper_len) and then the snug zone (dt_snug_len) at dt_snug_clear just before the stop.
//   With dt_lead_len > 0 (the case, E2a) the lead-in is an entry funnel instead: dt_lead extra per side
//   at the mouth, tapering to dt_clear over dt_lead_len, plus a 45-degree chamfer (dt_mouth_ch) round
//   the mouth's edge. dt_lead_len = 0 keeps E0's short lead-in (the coupons).
// The tongue's top end (the end that meets the stop) has a dt_tongue_lead chamfer.

// ---- Parameters (mm). Override with -D, or set them before include. ----
dt_neck_w     = 8.0;    // tongue neck width (Sleeper Agent: 4.8 inside a 5.2 waist)
dt_neck_h     = 0.8;    // straight neck height (Sleeper Agent 0.6); 0.2 more than the flare leaves a
                        // flat on the groove's lip, so its edge isn't a thin 90-degree ridge
dt_undercut   = 0.8;    // flank widening per side at 45 degrees: the hold against pulling out
dt_flat       = 0.0;    // straight band above the flanks
dt_chamfer    = 0.6;    // 45-degree chamfer on the tongue's top edges
dt_clear      = 0.20;   // gap all round, most of the length: Josh's pick from the E0 coupons (2026-12-14)
dt_snug_clear = 0.05;   // gap in the snug zone at the stop
dt_snug_len   = 5.0;    // snug zone length, ending at the stop
dt_taper_len  = 3.0;    // taper from dt_clear to dt_snug_clear, before the snug zone
dt_lead       = 0.6;    // extra opening at the groove's mouth (y = 0), tapering to 0 over dt_lead
dt_lead_len   = 0;      // > 0: the lead-in tapers over this length instead (an entry funnel, E2a)
dt_mouth_ch   = 0;      // with dt_lead_len > 0: a 45-degree chamfer this big round the mouth's edge
dt_flare      = 0.6;    // 45-degree flare where the groove meets the back face
dt_floor      = 1.0;    // solid material left above the groove's ceiling
dt_tongue_lead = 0.6;   // chamfer on the tongue's top end

function dt_tongue_h()  = dt_neck_h + dt_undercut + dt_flat + dt_chamfer;    // 2.2 with the defaults
function dt_depth(clear = dt_clear) = dt_tongue_h() + clear;                 // groove depth
function dt_strip_t(clear = dt_clear) = dt_depth(clear) + dt_floor;          // solid needed round a groove
function dt_tongue_w()  = dt_neck_w + 2 * dt_undercut;                       // widest part of the tongue
function dt_groove_w(clear = dt_clear) = dt_tongue_w() + 2 * clear;         // widest part of the groove
function dt_mouth_w(clear = dt_clear) = dt_neck_w + 2 * (clear + dt_flare);  // groove width in the back face

_e = 0.01;   // overlap so cuts and unions are clean

// ---- 2-D profile pieces, in (x, z). Each is convex, so hull() between two of them tapers cleanly.
// The union of the pieces is the tongue (clear = 0) or the groove cavity (clear = gap).
module _dt_neck(clear) {
    a = dt_neck_w / 2;
    offset(delta = clear) polygon([[-a, -1], [a, -1], [a, dt_neck_h + _e], [-a, dt_neck_h + _e]]);
}
module _dt_body(clear) {
    a = dt_neck_w / 2; u = dt_undercut; n = dt_neck_h; f = dt_flat; c = dt_chamfer; h = dt_tongue_h();
    offset(delta = clear) polygon([
        [-a, n], [a, n], [a + u, n + u], [a + u, n + u + f], [a + u - c, h],
        [-a - u + c, h], [-a - u, n + u + f], [-a - u, n + u]]);
}
module _dt_flare(clear) {   // the 45-degree flare at the mouth, in the back face (groove only)
    a = dt_neck_w / 2 + clear; fl = dt_flare;
    polygon([[-a - fl, -1], [a + fl, -1], [a + fl, 0], [a, fl], [-a, fl], [-a - fl, 0]]);
}
module _dt_piece(i, clear, groove) {
    if (i == 0) _dt_neck(clear);
    else if (i == 1) _dt_body(clear);
    else if (groove) _dt_flare(clear);
}

// Extrude a 2-D (x, z) child along +Y from y0 to y1.
module _dt_along(y0, y1) {
    translate([0, y1, 0]) rotate([90, 0, 0]) linear_extrude(height = y1 - y0) children();
}
// Hull of one piece between two Y stations with different offsets: a straight taper.
module _dt_taper(i, y0, c0, y1, c1, groove) {
    hull() {
        _dt_along(y0, y0 + _e) _dt_piece(i, c0, groove);
        _dt_along(y1 - _e, y1) _dt_piece(i, c1, groove);
    }
}

// ---- The groove: a cavity to subtract from the case. Mouth at y = 0, stop at y = len.
// clear / snug_clear default to the parameters above; pass them to make coupons at other gaps.
// lead_len > 0: an entry funnel (lead extra per side at the mouth, tapering to clear over lead_len)
// with a 45-degree mouth_ch chamfer round the mouth's edge; lead_len = 0: E0's short lead-in.
module dt_groove(len, clear = dt_clear, snug_clear = dt_snug_clear,
                 snug_len = dt_snug_len, taper_len = dt_taper_len, lead = dt_lead,
                 lead_len = dt_lead_len, mouth_ch = dt_mouth_ch) {
    y_taper = len - snug_len - taper_len;
    y_main = lead_len > 0 ? lead_len : lead;                                       // where the plain gap starts
    assert(y_taper > y_main, "dt_groove: too short for its lead-in, taper and snug zone");
    assert(lead_len == 0 || lead_len > mouth_ch, "dt_groove: the funnel must be longer than the mouth chamfer");
    for (i = [0 : 2]) {
        if (lead_len > 0) {
            _dt_along(-1, _e) _dt_piece(i, clear + lead + mouth_ch, true);              // outside the part
            if (mouth_ch > 0) _dt_taper(i, 0, clear + lead + mouth_ch, mouth_ch, clear + lead, true);  // 45-degree chamfer
            _dt_taper(i, mouth_ch, clear + lead, lead_len, clear, true);                // the funnel
        } else
            _dt_taper(i, -1, clear + lead, lead, clear, true);                     // lead-in (starts outside the part)
        _dt_along(y_main - _e, y_taper + _e) _dt_piece(i, clear, true);            // main length
        _dt_taper(i, y_taper, clear, len - snug_len, snug_clear, true);            // taper
        _dt_along(len - snug_len - _e, len) _dt_piece(i, snug_clear, true);        // snug zone, up to the stop
    }
}

// ---- The tongue: a solid to add to the dock. Root on z = 0, from y = 0 to its top end at y = len.
module dt_tongue(len, end_lead = dt_tongue_lead) {
    for (i = [0 : 1]) {
        _dt_along(0, len - end_lead + _e) _dt_piece(i, 0, false);
        _dt_taper(i, len - end_lead, 0, len, -end_lead, false);
    }
}

// ---- 2-D cross-sections, for previews and the docs.
module dt_tongue_profile() { union() { _dt_neck(0); _dt_body(0); } }
module dt_groove_profile(clear = dt_clear) { union() { _dt_neck(clear); _dt_body(clear); _dt_flare(clear); } }
