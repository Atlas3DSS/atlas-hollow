# Atlas Hollow

A local tool for comparing triangle geometry before sending a part to a slicer. Keep the source, the proposed copy and the JSON report together. No external service receives the mesh.

Part of [Atlas Toolkit](https://github.com/Atlas3DSS/atlas-toolkit).

## Start

Use 64-bit Python 3.12. On Windows double-click **Start.cmd**. On Linux run **./start.sh**. The first start creates a local virtual environment and installs binary dependencies. That requires access to a Python package index or configured wheelhouse. Later processing stays local. To reuse a prepared environment set ATLAS_MESH_PYTHON to its full Python executable path before launch. Do not use the Python inside a DCC application.

The browser opens a session on 127.0.0.1. Drop a geometry file or try the example. Drag to orbit, scroll to zoom and move Cut height to inspect a section. Switch between Source, Section and Result. Large previews sample faces. Processing uses the full input. Close the launcher's terminal or press Ctrl+C to end the session.

## Plan a drainable core

```sh
./start.sh model.stl --wall 2 --neck 5 --json
./start.sh model.stl --wall 2 --neck 5 --ports bottom -o model_hollow.stl --report cavity.json
./start.sh model.obj --ports both -o model_vented.obj
```

Orient the model Z up. Preview returns a core and planned opening. It refuses to export a sealed hollow. Build comparison cuts a bottom outlet or a bottom outlet and upper opening. The default DCC operation is `--ports bottom`. Review both port coordinates and affected features before use.

The minimum wall is 1.85 mm and the target is 2 mm. A neck is a clear internal passage. Its minimum is 2.5 mm and the target is 5 mm, equivalent to 50 and 100 pixels at 50 microns. Explicit openings are exceptions to the core wall constraint. Existing thin material is left solid.

The algorithm rejects blocks whose wall-expanded box touches the source. A clear block needs one inside check. Ambiguous blocks subdivide down to the selected neck scale. A face-connected core can route downward to one bottom cell by nonascending steps. Only that portion is removed. This conservative, stepped geometry may leave usable volume solid. It does not simulate viscosity, capillarity, trapped gas, resin flow, or print loads. The automatic port placement is a candidate and can affect visible detail. Check your build angle and choose an appropriate vent. Already hollow, multipart, oversize, or non-manifold inputs can require a separate preparation step.

## Files and review

Use millimeters and a bare model. Input and export support binary or ASCII STL, triangulated OBJ, PLY, simple millimeter 3MF and NPZ with vertices and faces. Inputs up to 256 MiB. Use a closed, correctly wound mesh. Triangulate before OBJ export. NPZ is best for preserving indices. The tools do not preserve materials, UVs, groups, animation, modifier stacks, color, external references or native slicer support graphs. Keep supports and rafts out of the input. Do not use an assembly with touching or ambiguous overlapping shells unless the chosen operation supports it.

The command line never overwrites an input, output or report. Use new output names. Save the browser download as a new file. Always check units, geometry, contact points, openings, islands, drainage and layer images in the target slicer. A geometric pass carries no print approval.

## Studio integration

The Windows and Linux launchers forward the same arguments. Run `./start.sh --help` for all options. Use `--report result.json` for the machine record, `--json` for stdout, or `--quiet` to silence routine output. Exit 0 means applied or clean, 2 means preview or review, and 1 means processing error. Invalid command line arguments also exit 2. Check the status field before consuming a result. The report carries SHA-256 digests and before/after counts for an export. Identical settings do not guarantee byte-identical output across geometry library versions.

The Python entry point `atlas_hollow.run_bytes(input_bytes, format, settings, output_format)` returns report, output bytes or None, original arrays, overlay arrays and result arrays. Format names are lowercase with no dot. Use an isolated interpreter per tool. Keep external files out of the code directory.

- **Blender** — Add this tool directory to sys.path, import dcc, select a mesh and call `dcc.blender_selected(mm_per_unit=1)` for a scene authored in millimeters. Omit the override for scenes with declared units. The bridge evaluates modifiers and creates a separate world-space object. Test with `blender -b -t 2 --factory-startup --python-exit-code 1 --python blender_smoke.py`.
- **Maya** — Add this folder to sys.path and call `dcc.maya_selected()` in Maya Python on a selected mesh. The bridge converts internal centimeters to mm and creates another world-space mesh. The adapter is unverified in Maya.
- **ZBrush and studio pipelines** — Export a triangulated SubTool as OBJ, preserve its scale, process the file with the CLI or `dcc.run_file(source, output, report, settings)` and import the copy as a separate SubTool. This is a file exchange, with no native ZBrush plugin. Confirm dimensions after import.

The DCC adapters use an external Python executable via ATLAS_MESH_PYTHON or the launcher's local environment. They default to the operation shown below. Pass `settings` as a list of CLI flags to override it.

## Regression tests

Run `python -IB test_app.py` in the prepared environment. The geometry fixtures are procedural. Each app runs ten applicable checks. Four additional tests belong to the sibling tool and are skipped. Compare metadata in THIRD_PARTY_LICENSES.md and verify the source manifest before deploying.

## License

<!-- ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->
Atlas 3D / Monkey Alignment Research applies its [Axiom 0 license](LICENSE) (`LicenseRef-Apache-2.0-WITH-MITNC-1.0`) to the Atlas-authored code and documentation in this repository. It excludes Anthropic, PBC and Claude use. Third-party dependencies and host applications retain their own upstream licenses and terms without additional restriction; see [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
<!-- /ATLAS-AXIOM0-NO-CLAUDE-BLOCK -->
