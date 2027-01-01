# FreeCAD macros

- [FreeCAD to Python](#freecad-to-python) writes a Python program that recreates an editable model.
- [CSG Normaliser](#csg-normaliser-for-freecad) moves rotations and translations down the construction tree to the primitive solids.
- [Other FreeCAD macros](#other-freecad-macros) lists the remaining macros and supporting modules.

## FreeCAD to Python

[FreeCAD-to-Python.FCMacro](./FreeCAD-to-Python.FCMacro) takes a model you have built interactively in FreeCAD and writes a Python program that builds it for you. Run the generated program in FreeCAD and you get a new document with an editable construction tree. You can put the original `.FCStd` file away.

### Using the exporter

1. Select the final object in the model tree, or the top operation of a branch you want to reuse.
2. Run `FreeCAD-to-Python.FCMacro` and choose a filename ending in `.py` or `.FCMacro`.
3. Run the saved program in FreeCAD to recreate the model. Alternatively, import the Python file in another FreeCAD script and call its `make_model()` function. This returns the final object in a new document.

Before saving, the exporter runs the generated code in a temporary document and checks the rebuilt solid against the original using the [two-way volume test](#verification-and-troubleshooting). If the check fails, it leaves the destination file untouched.

### Why turn a model into a program?

Suppose you have drawn the drilled block in the [worked example](#a-worked-example) and now want a family of blocks to suit different screw sizes. Find the line that sets the cutting cylinder’s radius in the generated program and replace the number with half the required hole diameter. You can then make the diameter an argument to the generated `build(doc)` function and use a loop to make the whole family.

The exporter preserves the original hierarchy and placements. If you would prefer the program to position all the primitives in their final coordinates, run [CSG Normaliser](./CSG-Normaliser.py) first and export the result.

### What gets translated?

The exporter handles the [Part primitives and operations listed below](#supported-models), plus Part compounds. It preserves shared operands, so a primitive used twice is created once and referred to twice.

Dimensions and placements take their values at the time of export. The program does not reproduce spreadsheet formulae, expressions, attachments, sketches or Part Design histories. It needs the original construction tree to work from.

## CSG Normaliser for FreeCAD

Suppose you drill a hole in a block by subtracting a cylinder. You then rotate the block, move it into place and join it to something else. Where is the hole now?

Select the cylinder in the original model and its placement tells you where it was when you made the cut. Run **CSG Normaliser** and select the cylinder in the new model. Its placement tells you where it ended up.

The macro creates an independent FreeCAD document with the same solid in the same position. It moves all translations and rotations down the constructive solid geometry (CSG) tree to the primitive solids at its leaves. The Boolean operations, chamfers and fillets remain editable, each with an identity placement.

### Using the macro

1. Download [CSG-Normaliser.py](./CSG-Normaliser.py). Save the raw file in your FreeCAD macro directory. You can find the directory in **Macro → Macros…**.
2. Open your model and select **one object in the model tree**. Choose the final operation for the whole model, or the top operation of just the branch you want to convert.
3. In **Macro → Macros…**, select `CSG-Normaliser.py` and click **Execute**.
4. Expand the tree in the new document. Select a primitive and inspect **Data → Placement**. Save the new document if you want to keep it.

The source model remains available. You can carry on designing with movable subassemblies and generate a fresh copy whenever you need the absolute coordinates.

### Possible uses

- **Sharing designs.** One designer may prefer to build each subassembly at the origin and move it into place. Another may prefer to work in the coordinates of the finished object. Both can work as they please and exchange a normalised copy.
- **Checking alignment.** Do the fixing holes in a lid line up with the tapped holes in the box? If both parts are in their assembled positions, you can compare the axes of the cutting cylinders directly. For vertical holes, simply compare their X and Y coordinates.
- **Making a drilling jig.** Copy the cylinders that cut the fixing holes, extend them through a blank plate and subtract them. The jig inherits the hole pattern, even if the holes came from several independently positioned parts.
- **Adapting a repeated part.** Suppose four corners of a frame use links to the same bracket. In the normalised copy you can enlarge a hole in just one bracket without altering the other three.
- **Writing other macros.** A Python program can read the positions and orientations of the primitives without having to walk back up the tree to calculate them. It could, for example, group candidate holes by diameter and drilling direction to produce a preliminary machining schedule.

That last example still needs a little care. A cylinder subtracted from the block may make a hole, but a cylinder subtracted from the tool used to hollow out the block may leave a **boss**. Normalisation tells you where the cylinder is. Its place in the Boolean expression tells you what it does.

### A worked example

Take a 40 × 20 × 6 mm block at the origin. Cut a through-hole with a cylinder of radius 2 mm and height 10 mm, starting at (10, 5, −2) and pointing along +Z. Rotate the cut solid 90° about the Z axis at the origin, then translate it by (100, 20, 0) mm.

| Object | Original placement | Normalised placement |
| --- | --- | --- |
| Cut | (100, 20, 0), 90° about Z | Identity |
| Block | Identity | (100, 20, 0), 90° about Z |
| Cylinder | (10, 5, −2), no rotation | (95, 30, −2), 90° about Z |

The hole is at **X = 95, Y = 30 mm**. The cylinder starts 2 mm below the block and ends 2 mm above it. Its length is 10 mm, but the hole passes through only 6 mm of material.

For a hole at an arbitrary angle, select the cylinder in the new tree and enter the following in FreeCAD's Python console.

```python
import FreeCAD as App
import FreeCADGui as Gui

cylinder = Gui.Selection.getSelection()[0]
p = cylinder.Placement
print("Point on axis (mm)", p.Base)
print("Axis direction", p.Rotation.multVec(App.Vector(0, 0, 1)))
print("Diameter (mm)", 2 * cylinder.Radius.Value)
```

These coordinates are relative to the document origin. A machine tool may have a different datum.

### How it works

Let $T$ be a rigid transformation and let $\circ$ denote union, intersection or difference. In all three cases,

$$
T(A \circ B) = T(A) \circ T(B).
$$

The macro walks the tree recursively, composing each object's placement with the transformations inherited from its ancestors. Order matters. In the example above, rotating (10, 5) gives (−5, 10), and adding (100, 20) gives (95, 30).

At a primitive, the macro applies the accumulated placement. At a Boolean operation, it rebuilds the operation using the transformed operands in their original order. If two branches use the same primitive, each gets its own copy.

A rigid transformation also preserves fillet radii and chamfer distances. Recomputing a Boolean can change the edge numbers, so the macro matches edges by length and sampled points on the transformed curves. It stops if it cannot identify an edge uniquely.

### Supported models

Tested with FreeCAD 1.0 using the **Part** workbench.

| Type | Supported objects |
| --- | --- |
| Primitives | Box, cylinder, cone, sphere, torus, prism, wedge and ellipsoid |
| Booleans | Cut, Fuse, Common, MultiFuse and MultiCommon |
| Edge operations | Part fillets and chamfers, including unequal end radii or distances where the result can be verified |
| Links | Single, unscaled `App::Link` objects referring to whole objects |

The macro uses the current values of dimensions and placements. Expressions, attachments and links back to the source document are not retained. Changing one copy of a shared primitive will no longer change the others.

The original construction tree must be present. The macro cannot reconstruct it from a mesh, an imported solid or a single `Part::Feature` containing only the finished shape. Part Design histories, sketches, extrusions, scaled links and link arrays are outside its scope.

### Verification and troubleshooting

Equal volumes alone would let a misplaced hole pass unnoticed. The macro also subtracts each finished solid from the other and checks that both differences have negligible volume. The tolerance is the larger of 10⁻⁸ mm³ and 10⁻⁹ times the original volume.

If conversion fails, the macro closes the incomplete copy. Check **View → Panels → Report view** for details. For a large tree, try converting the operands of the failing operation separately to isolate the problem.

- **Unsupported CSG node** — the message names the object and its FreeCAD type. Check that you selected a supported Part operation.
- **Cannot uniquely identify an edge** — the rebuilt operand has no matching edge or more than one plausible match.
- **Rebuilt solid failed the two-way volume difference check** — the geometry differs or the modelling kernel could not verify equivalence. Try the same check on smaller branches to locate the discrepancy.

## Other FreeCAD macros

Some of these are small experiments or recordings of particular editing operations. Read them before running them, especially those that change or delete named objects. Several older macros use Python 2 or PyQt4 and may need updating for recent versions of FreeCAD.

### Mechanical parts and fasteners

- [`beam.FCMacro`](./beam.FCMacro) — Builds a polygonal space-frame beam with options for screw holes and captive nuts.
- [`custom-thread.FCMacro`](./custom-thread.FCMacro) — Sweeps a thread profile along a helix and joins it to a cylindrical core, with adjustable pitch, diameters and number of turns.
- [`divider.fcmacro`](./divider.fcmacro) — Generates one of the sectors of a large disc designed to be printed in pieces and screwed together in a staggered pattern.
- [`Gear.FCMacro`](./Gear.FCMacro) — Draws a polygonal gear or rack profile from parameters including tooth count and circular pitch.
- [`Gear-ab.FCMacro`](./Gear-ab.FCMacro) — A variant of the gear generator whose diagnostic call to `poly.len()` needs changing to `len(poly)` before it can draw the profile.
- [`old-gear.FCMacro`](./old-gear.FCMacro) — Generates a pinion or a mating rack, with an option to leave extra material at the end of the rack.
- [`M-series-nut holes.FCMacro`](./M-series-nut%20holes.FCMacro) — Makes a hexagonal solid to subtract from a part to form a recess for a metric nut.
- [`screw_maker1_2.FCMacro`](./screw_maker1_2.FCMacro) — Provides a dialogue for generating standard fasteners including screws, bolts, nuts and washers.
- [`spring.FCMacro`](./spring.FCMacro) — Draws a helical spring path whose pitch and radius can be varied from turn to turn.

### Printable objects and patterns

- [`beehive.fcmacro`](./beehive.fcmacro) — Lays out staggered rows of hexagonal prisms to form the nesting passages of a solitary bee house.
- [`gpt-dip.FCMacro`](./gpt-dip.FCMacro) — Builds a socket for an upside-down eight-pin DIP integrated circuit, with an insulating body and eight separate contacts.
- [`grid.FCMacro`](./grid.FCMacro) — Makes a rectangular grid as a single solid, with independently adjustable pitches in X and Y.
- [`GrillHoles.FCMacro`](./GrillHoles.FCMacro) — Arranges cylinders in staggered rows within a circle for cutting the holes in a grille.
- [`random-cylinder-pattern.FCMacro`](./random-cylinder-pattern.FCMacro) — Fuses cylinders with random positions, directions and lengths, placing their centres within a specified rectangular volume.
- [`screw-top-box.fcmacro`](./screw-top-box.fcmacro) — Makes a rectangular box with corner screw bosses and a separate lid with countersunk screw holes.
- [`screw-topped-box.py`](./screw-topped-box.py) — Generates the same type of screw-fastened box and lid with different default dimensions.
- [`serpentine.FCMacro`](./serpentine.FCMacro) — Joins parallel bars at alternate ends to make a continuous serpentine strip of rectangular cross-section.
- [`sieve.py`](./sieve.py) — Makes the cylindrical body of a sieve with a solid base, leaving the mesh holes to be added.

### Copying and document utilities

- [`bumpcopy.FCMacro`](./bumpcopy.FCMacro) — Makes a circular array of copies of the first selected shape about the global Z axis.
- [`linecopy.FCMacro`](./linecopy.FCMacro) — Makes equally spaced copies of the first selected shape along the Y axis.
- [`rowcopy.FCMacro`](./rowcopy.FCMacro) — Copies the first selected shape at multiples of a displacement vector, initially along the X axis.
- [`force-recompute.FCMacro`](./force-recompute.FCMacro) — Marks every object in the active document as changed and recomputes the document.
- [`leaf-transform.FCMacro`](./leaf-transform.FCMacro) — Prints the placement of each object in the active document.

### Curves, surfaces and modelling examples

- [`3D-curve.FCMacro`](./3D-curve.FCMacro) — Interpolates a 3D B-spline through four specified points.
- [`3D-curve.fcmacro`](./3D-curve.fcmacro) — Interpolates a longer 3D B-spline through a list of coordinates, with alternative point sets in the comments.
- [`sb3D-curve.fcmacro`](./sb3D-curve.fcmacro) — Draws a 3D B-spline through five specified points.
- [`spline.py`](./spline.py) — Draws a scaled B-spline profile and the straight line joining its ends.
- [`makePolygon.fcmacro`](./makePolygon.fcmacro) — Joins a series of points with straight lines and makes a planar face from the resulting outline.
- [`Cylinder.FCMacro`](./Cylinder.FCMacro) — Makes a 270° sector of a cylinder with its axis along Z.
- [`Cylinder Sector.fcmacro`](./Cylinder%20Sector.fcmacro) — Makes a 180° sector of a cylinder with its axis along Y.
- [`fractal-surface.FCMacro`](./fractal-surface.FCMacro) — Generates a rough surface by recursively subdividing a triangle and randomly displacing the new points.
- [`t.FCMacro`](./t.FCMacro) — Models a bottle with a rounded body and a cylindrical neck.
- [`TransformsToLeaves.FCMacro`](./TransformsToLeaves.FCMacro) — Fuses a cylinder and a box and translates the result to make a test shape.
- [`a.FCMacro`](./a.FCMacro) — Records the creation of a box and cylinder, their union and a subsequent change to the union’s placement.
- [`d.FCMacro`](./d.FCMacro) — **Deletes** the object `cylx10y20z` from the document named `Unnamed` and recomputes it.
- [`xtest.FCMacro`](./xtest.FCMacro) — **Removes** `Fusion001`, applies the same rotation and translation to `Box001` and `Cylinder001`, then recreates their union.
- [`SallyTest/Corner Box.FCMacro`](./SallyTest/Corner%20Box.FCMacro) — Makes a rectangular test block sized from the screw head radius, screw length and wall thickness.

### DXF support modules

- [`dxfColorMap.py`](./dxfColorMap.py) — Maps AutoCAD colour indices to RGB values.
- [`dxfImportObjects.py`](./dxfImportObjects.py) — Wraps DXF entities in Python objects for use by an importer.
- [`dxfLibrary.py`](./dxfLibrary.py) — Provides classes for constructing drawings and writing DXF files.
- [`dxfReader.py`](./dxfReader.py) — Reads a DXF file and parses its contents into a tree of Python objects.

### Legacy versions

- [`Legacy/3D-curve.fcmacro`](./Legacy/3D-curve.fcmacro) — An archived copy of the longer 3D B-spline example.
- [`Legacy/sb3D-curve.fcmacro`](./Legacy/sb3D-curve.fcmacro) — An archived copy of the five-point B-spline example.
- [`Legacy/Gear.FCMacro`](./Legacy/Gear.FCMacro) — An earlier version of the gear and rack profile generator.
- [`Legacy/old-gear.FCMacro`](./Legacy/old-gear.FCMacro) — An archived copy of the pinion and rack generator with the extra end option.
- [`Legacy/linecopy.FCMacro`](./Legacy/linecopy.FCMacro) — Makes a stepped row of copies, advancing 9 mm along X and rising 0.3 mm along Z at each step.
- [`Legacy/spring.FCMacro`](./Legacy/spring.FCMacro) — An earlier copy of the variable-pitch and variable-radius spring generator.
- [`Legacy/xtest.FCMacro`](./Legacy/xtest.FCMacro) — An archived copy of the experiment that removes and rebuilds a fusion after moving its operands.
- [`Legacy/dxfColorMap.py`](./Legacy/dxfColorMap.py) — An archived copy of the AutoCAD colour lookup table.
- [`Legacy/dxfImportObjects.py`](./Legacy/dxfImportObjects.py) — An archived copy of the DXF entity wrappers.
- [`Legacy/dxfLibrary.py`](./Legacy/dxfLibrary.py) — An archived copy of the DXF drawing and file-writing library.
- [`Legacy/dxfReader.py`](./Legacy/dxfReader.py) — An archived copy of the DXF parser.
