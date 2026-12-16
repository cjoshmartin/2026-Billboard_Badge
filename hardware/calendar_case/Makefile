# Calendar case: build and check (case plan §3). Run from hardware/calendar_case/.
#   make stl        the case, wall dock and TPU feet (E1), the coupons (E0) and the button test pieces (E2b), as printed (stl/)
#   make 3mf        Bambu Studio projects for Josh's A1 (0.20 mm Standard, no supports): calendar_case_all
#                   (three plates: case with brim ears, dock, feet), calendar_case, wall_dock (Bambu PLA Basic),
#                   tpu_feet (Bambu TPU 95A HF), coupons, button_coupon (the two side-button test pieces)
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
CASE_SRC     := calendar_case.scad badge.scad $(LIBS)
DOCK_SRC     := wall_dock.scad $(CASE_SRC)
FEET_SRC     := tpu_feet.scad $(CASE_SRC)
CLEAN        := $(PY) tools/clean_mesh.py
# OpenSCAD -> .off (keeps the mesh's topology) -> clean binary STL. $(1) = output .stl, the rest = scad args.
render       = @mkdir -p $(dir $(1)) && $(SCAD) -o $(1:.stl=.off) $(2) && $(CLEAN) $(1:.stl=.off) $(1) && rm -f $(1:.stl=.off)

E1_STLS      := stl/calendar_case.stl stl/wall_dock.stl stl/tpu_feet.stl
E1_3MF       := 3mf/calendar_case_all.3mf 3mf/calendar_case.3mf 3mf/wall_dock.3mf 3mf/tpu_feet.3mf 3mf/button_coupon.3mf
BTN_STLS     := stl/button_coupon_A.stl stl/button_coupon_U.stl
CASE_PARTS   := case body fixed leg leg_open leg_play buttons
E1_CHECK     := $(foreach p,$(CASE_PARTS),build/case_$(p).stl) build/case_nolabels.stl \
                build/dock_docked.stl build/dock_nolabels.stl build/feet_in_place.stl build/usb_cable.stl \
                build/keepout/battery_keepout.stl build/keepout/lead_keepout.stl build/bad_rib.stl build/open_band.stl \
                build/case_info.json build/stand_estimate.json build/hinge_case_fixed.stl build/hinge_case_leg.stl \
                build/case_e1_mouth.stl build/case_buttons_nogap.stl build/case_fixed_nostop.stl

COUPON_STLS  := stl/coupons.stl \
                $(foreach c,$(HINGE_CLEARS),stl/coupon_hinge_$(c).stl) \
                $(foreach g,$(DT_GAPS),stl/coupon_dovetail_groove_$(g).stl) \
                stl/coupon_dovetail_tongue.stl
CHECK_STLS   := build/coupons_nolabels.stl build/trivial.stl build/fit_overlap.stl build/oversized.stl build/thin.stl \
                $(foreach c,$(HINGE_CLEARS) fused,build/hinge_back_$(c).stl build/hinge_leg_$(c).stl) \
                $(foreach g,$(DT_GAPS) nogap,build/dt_case_$(g).stl) build/dt_dock.stl
# (E1_VIEWS before PREVIEWS: := expands it here)
FLAT_VIEWS   := docked_section button_section   # 2-D cuts: preview mode keeps their colours
E1_VIEWS     := case_back case_cover case_front case_inside leg_open stand docked_side docked_section docked \
                dock_face dock_wall button_section button_side button_coupon
PREVIEWS     := previews/coupons.png previews/hinge_open.png previews/hinge_section.png \
                previews/dovetail_section.png previews/reference_overlay.png \
                $(foreach v,$(E1_VIEWS),previews/$(v).png)

.PHONY: all stl 3mf previews check reference clean openscad-version
all: stl 3mf previews check

openscad-version:
	@v=$$($(OPENSCAD) --version 2>&1 | awk '{print $$NF}'); \
	if [ -z "$$v" ] || [ "$$(printf '%s\n%s\n' "$(OPENSCAD_MIN)" "$$v" | sort -V | head -1)" != "$(OPENSCAD_MIN)" ]; then \
	  echo "Need OpenSCAD $(OPENSCAD_MIN) or newer (found '$$v'): brew install --cask openscad@snapshot"; exit 1; \
	else echo "OpenSCAD $$v"; fi

stl: openscad-version $(E1_STLS) $(COUPON_STLS) $(BTN_STLS)
3mf: $(E1_3MF) 3mf/coupons.3mf
previews: openscad-version $(PREVIEWS)

check: openscad-version stl/coupons.stl $(CHECK_STLS) $(E1_STLS) $(BTN_STLS) $(E1_CHECK) 3mf/calendar_case_all.3mf
	$(PY) tools/run_checks.py

# ---- E1: the case, the wall dock and the TPU feet ----
stl/calendar_case.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="print"' calendar_case.scad)
stl/wall_dock.stl: $(DOCK_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'dock_part="print"' wall_dock.scad)
stl/tpu_feet.stl: $(FEET_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'feet_part="print"' tpu_feet.scad)
# everything in one project: plate 1 the case, 2 the dock (PLA), 3 the feet (TPU)
# The case gets brim ears at its corners and groove mouths (tools/brim_ears.py, E2a); the dock and feet don't.
3mf/calendar_case_all.3mf: $(E1_STLS) build/case_info.json tools/project_all.py tools/slice_bambu.py tools/brim_ears.py
	@mkdir -p $(@D)
	$(PY) tools/project_all.py --info build/case_info.json $@
3mf/calendar_case.3mf: stl/calendar_case.stl build/case_info.json tools/slice_bambu.py tools/brim_ears.py
	@mkdir -p $(@D)
	$(PY) tools/slice_bambu.py --printer $(PRINTER) --project $@ $<
	$(PY) tools/brim_ears.py --info build/case_info.json $@
3mf/wall_dock.3mf: stl/wall_dock.stl tools/slice_bambu.py
	@mkdir -p $(@D)
	$(PY) tools/slice_bambu.py --printer $(PRINTER) --project $@ $<
# E2b: the side-button test pieces, both on one plate (PLA)
stl/button_coupon_%.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="coupon_$*"' calendar_case.scad)
3mf/button_coupon.3mf: $(BTN_STLS) tools/slice_bambu.py
	@mkdir -p $(@D)
	$(PY) tools/slice_bambu.py --printer $(PRINTER) --project $@ $(BTN_STLS)
3mf/tpu_feet.3mf: stl/tpu_feet.stl tools/slice_bambu.py
	@mkdir -p $(@D)
	$(PY) tools/slice_bambu.py --printer $(PRINTER) --filament "Bambu TPU 95A HF @BBL $(PRINTER)" --project $@ $<

# check inputs, in the badge frame
build/case_%.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="$*"' calendar_case.scad)
# bad fixture for the mouth check: E1's groove mouth (a 0.6 mm lead-in over 0.6 mm, no funnel)
build/case_e1_mouth.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="body"' -D mouth_lead=0.6 -D mouth_lead_len=0 -D mouth_ch=0 calendar_case.scad)
# bad fixtures for check_buttons.py: a nub with no pre-gap; a case with no stop block
build/case_buttons_nogap.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="buttons"' -D nub_gap=0 calendar_case.scad)
build/case_fixed_nostop.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="fixed"' -D btn_stop=false calendar_case.scad)
build/case_nolabels.stl: $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'case_part="print"' -D labels=false calendar_case.scad)
build/dock_docked.stl: $(DOCK_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'dock_part="docked"' wall_dock.scad)
build/dock_nolabels.stl: $(DOCK_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'dock_part="print"' -D labels=false wall_dock.scad)
build/feet_in_place.stl: $(FEET_SRC) tools/clean_mesh.py
	$(call render,$@,-D 'feet_part="in_place"' tpu_feet.scad)
build/usb_cable.stl: tools/fixtures/usb_cable.scad $(DOCK_SRC) reference/usb_plug.stl tools/clean_mesh.py
	$(call render,$@,tools/fixtures/usb_cable.scad)
build/keepout/%_keepout.stl: tools/fixtures/keepout.scad reference/battery_505060.stl reference/battery_lead.stl tools/clean_mesh.py
	$(call render,$@,-D 'which="$*"' tools/fixtures/keepout.scad)
build/open_band.stl: tools/fixtures/open_band.scad $(CASE_SRC) tools/clean_mesh.py
	$(call render,$@,tools/fixtures/open_band.scad)
build/bad_rib.stl: tools/fixtures/keepout.scad
	@mkdir -p $(@D)
	$(SCAD_STL) -o $@ -D 'which="bad_rib"' $<
build/info.echo: $(DOCK_SRC)
	@mkdir -p $(@D)
	$(OPENSCAD) --backend=manifold -o $@ -D 'dock_part="none"' wall_dock.scad 2>/dev/null
build/case_info.json: build/info.echo tools/case_info.py
	$(PY) tools/case_info.py $< $@
build/stand_estimate.json: build/case_info.json build/case_case.stl tools/stand_json.py
	$(PY) tools/stand_json.py --info build/case_info.json --case build/case_case.stl --out-dir build
# the case and its leg moved into hinge.scad's frame (axis on y 0, z hinge_r) for check_hinge.py
build/hinge_case_%.stl: build/case_%.stl build/case_info.json
	$(PY) -c "import json,trimesh; c=json.load(open('build/case_info.json'))['case']; m=trimesh.load('$<'); \
	m.apply_translation([0,-c['hinge_y'],-c['Z_OUT']]); m.export('$@')"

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
VIEW_ARGS_case_back       := --camera=0,0,0,213,0,200,0 --viewall --autocenter
VIEW_ARGS_case_cover      := --camera=0,0,0,0,180,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_case_front      := --camera=0,0,0,35,0,20,0 --viewall --autocenter
VIEW_ARGS_case_inside     := --camera=0,0,0,0,0,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_leg_open        := --camera=0,0,0,90,0,90,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_stand           := --camera=0,0,0,65,0,150,0 --viewall --autocenter
VIEW_ARGS_docked_side     := --camera=0,0,0,0,90,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_docked_section  := --camera=0,0,0,0,0,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_docked          := --camera=0,0,0,213,0,160,0 --viewall --autocenter
VIEW_ARGS_dock_face       := --camera=0,0,0,40,0,20,0 --viewall --autocenter
VIEW_ARGS_dock_wall       := --camera=0,0,0,0,180,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_button_section  := --camera=0,0,0,0,0,0,0 --viewall --autocenter --projection=ortho
VIEW_ARGS_button_side     := --camera=0,0,0,70,0,120,0 --viewall --autocenter
VIEW_ARGS_button_coupon   := --camera=0,0,0,50,0,200,0 --viewall --autocenter
$(foreach v,$(E1_VIEWS),previews/$(v).png): previews/%.png: tools/case_previews.scad $(DOCK_SRC) tpu_feet.scad build/usb_cable.stl
	@mkdir -p $(@D)
	$(SCAD) -o $@ $(if $(filter $*,$(FLAT_VIEWS)),,--render) --imgsize=1600,1000 --colorscheme=Tomorrow $(VIEW_ARGS_$*) \
	    -D 'view="$*"' tools/case_previews.scad
previews/%.png: tools/previews.scad coupons.scad $(LIBS)
	@mkdir -p $(@D)
	$(SCAD) -o $@ --imgsize=1600,1000 --colorscheme=Tomorrow $(VIEW_ARGS_$*) -D 'view="$*"' tools/previews.scad

# ---- reference parts (from the STEP files) ----
reference:
	$(PY) tools/step_to_stl.py

clean:
	rm -rf build
