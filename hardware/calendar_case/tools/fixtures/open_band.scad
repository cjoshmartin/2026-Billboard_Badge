// Bad fixture for check_cover.py: the case with a window cut over the PCB band (must fail).
include <../../calendar_case.scad>
case_part = "none";
difference() { case_assembly(); translate([50, 75, Z_OUT - 1]) cube([20, 10, 5]); }
