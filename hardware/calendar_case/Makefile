# Calendar case: build and check (case plan §3). Run from hardware/calendar_case/.
#   make stl        coupon STLs (stl/)
#   make 3mf        3mf/coupons.3mf: a Bambu Studio project for Josh's A1 (PLA, 0.20 mm, no supports)
#   make previews   PNGs (previews/)
#   make check      every check; ends with CASE OK or a list of failures
#   make all        all of the above
#   make reference  rebuild reference/*.stl from the STEP files (slow, ~1 min; not part of all)
# OpenSCAD runs headless with the manifold backend. Python is the repo's .venv (see README).

OPENSCAD     ?= openscad
OPENSCAD_MIN := 2026.10.11
SCAD         := $(OPENSCAD) --backend=manifold -q
SCAD_STL     := $(SCAD) --export-format binstl
# The repo's .venv: at the repo root, or (from a phase worktree in .worktrees/<id>/) two levels up.
PY           ?= $(firstword $(wildcard $(VIRTUAL_ENV)/bin/python ../../.venv/bin/python ../../../../.venv/bin/python) python3)

PRINTER      ?= A1
HINGE_CLEARS := 0.25 0.30 0.35 0.40
DT_GAPS      := 0.15 0.20 0.25
LIBS         := hinge.scad dovetail.scad

COUPON_STLS  := stl/coupons.stl \
                $(foreach c,$(HINGE_CLEARS),stl/coupon_hinge_$(c).stl) \
                $(foreach g,$(DT_GAPS),stl/coupon_dovetail_groove_$(g).stl) \
                stl/coupon_dovetail_tongue.stl
CHECK_STLS   := build/coupons_nolabels.stl build/trivial.stl build/fit_overlap.stl build/oversized.stl build/thin.stl \
                $(foreach c,$(HINGE_CLEARS) fused,build/hinge_back_$(c).stl build/hinge_leg_$(c).stl) \
                $(foreach g,$(DT_GAPS) nogap,build/dt_case_$(g).stl) build/dt_dock.stl
PREVIEWS     := previews/coupons.png previews/hinge_open.png previews/hinge_section.png \
                previews/dovetail_section.png previews/reference_overlay.png

.PHONY: all stl 3mf previews check reference clean openscad-version
all: stl 3mf previews check

openscad-version:
	@v=$$($(OPENSCAD) --version 2>&1 | awk '{print $$NF}'); \
	if [ -z "$$v" ] || [ "$$(printf '%s\n%s\n' "$(OPENSCAD_MIN)" "$$v" | sort -V | head -1)" != "$(OPENSCAD_MIN)" ]; then \
	  echo "Need OpenSCAD $(OPENSCAD_MIN) or newer (found '$$v'): brew install --cask openscad@snapshot"; exit 1; \
	else echo "OpenSCAD $$v"; fi

stl: openscad-version $(COUPON_STLS)
3mf: 3mf/coupons.3mf
previews: openscad-version $(PREVIEWS)

check: openscad-version stl/coupons.stl $(CHECK_STLS)
	$(PY) tools/run_checks.py

# ---- coupons ----
stl/coupons.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ coupons.scad
stl/coupon_hinge_%.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="hinge"' -D clear=$* coupons.scad
stl/coupon_dovetail_groove_%.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="groove"' -D gap=$* coupons.scad
stl/coupon_dovetail_tongue.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="tongue"' coupons.scad

# The Bambu Studio project: one object per coupon, arranged. Without Bambu Studio, OpenSCAD's
# plain 3MF of the whole plate (Bambu Studio opens that too, as geometry only).
3mf/coupons.3mf: tools/slice_bambu.py $(filter-out stl/coupons.stl,$(COUPON_STLS)) stl/coupon_dovetail_tongue.stl
	@mkdir -p $(@D)
	$(PY) tools/slice_bambu.py --printer $(PRINTER) --project $@ $(filter-out stl/coupons.stl,$(COUPON_STLS)) \
	    stl/coupon_dovetail_tongue.stl stl/coupon_dovetail_tongue.stl \
	  || $(SCAD) -o $@ coupons.scad

# ---- check inputs ----
build/coupons_nolabels.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D labels=false coupons.scad
build/%.stl: tools/fixtures/%.scad
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ $<
build/hinge_back_fused.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="hinge_back"' -D clear=0 coupons.scad
build/hinge_leg_fused.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="hinge_leg"' -D clear=0 coupons.scad
build/hinge_back_%.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="hinge_back"' -D clear=$* coupons.scad
build/hinge_leg_%.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="hinge_leg"' -D clear=$* coupons.scad
build/dt_case_nogap.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="dt_case"' -D gap=0 -D dt_snug_clear=0 -D dt_lead=0 -D dt_flare=0 coupons.scad
build/dt_case_%.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="dt_case"' -D gap=$* coupons.scad
build/dt_dock.stl: coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'part="dt_dock"' coupons.scad

# ---- previews ----
VIEW_ARGS_coupons           := --camera=0,0,0,55,0,25,0 --viewall --autocenter
VIEW_ARGS_hinge_open        := --camera=0,0,0,70,0,120,0 --viewall --autocenter
VIEW_ARGS_hinge_section     := --camera=0,0,0,0,0,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_dovetail_section  := --camera=0,0,0,0,0,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_reference_overlay := --camera=0,0,0,215,0,200,0 --viewall --autocenter
previews/%.png: tools/previews.scad coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD) -o $@ --imgsize=1600,1000 --colorscheme=Tomorrow $(VIEW_ARGS_$*) -D 'view="$*"' tools/previews.scad

# ---- reference parts (from the STEP files) ----
reference:
	$(PY) tools/step_to_stl.py

clean:
	rm -rf build
