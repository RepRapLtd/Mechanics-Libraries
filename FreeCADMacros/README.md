# CSG Normaliser for FreeCAD

Suppose you drill a hole in a block by subtracting a cylinder. You then rotate the block, move it into place and join it to something else. Where is the hole now?

Select the cylinder in the original model and its placement tells you where it was when you made the cut. Run **CSG Normaliser** and select the cylinder in the new model. Its placement tells you where it ended up.

The macro creates an independent FreeCAD document with the same solid in the same position. It moves all translations and rotations down the constructive solid geometry (CSG) tree to the primitive solids at its leaves. The Boolean operations, chamfers and fillets remain editable, each with an identity placement.

## Using the macro

1. Download [CSGToLeaves-v2.FCMacro](./CSGToLeaves-v2.FCMacro). Save the raw file in your FreeCAD macro directory. You can find the directory in **Macro → Macros…**.
2. Open your model and select **one object in the model tree**. Choose the final operation for the whole model, or the top operation of just the branch you want to convert.
3. In **Macro → Macros…**, select `CSGToLeaves-v2.FCMacro` and click **Execute**.
4. Expand the tree in the new document. Select a primitive and inspect **Data → Placement**. Save the new document if you want to keep it.

The source model remains available. You can carry on designing with movable subassemblies and generate a fresh copy whenever you need the absolute coordinates.

## A worked example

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

## How it works

Let $T$ be a rigid transformation and let $\circ$ denote union, intersection or difference. In all three cases,

$$
T(A \circ B) = T(A) \circ T(B).
$$

The macro walks the tree recursively, composing each object's placement with the transformations inherited from its ancestors. Order matters. In the example above, rotating (10, 5) gives (−5, 10), and adding (100, 20) gives (95, 30).

At a primitive, the macro applies the accumulated placement. At a Boolean operation, it rebuilds the operation using the transformed operands in their original order. If two branches use the same primitive, each gets its own copy.

A rigid transformation also preserves fillet radii and chamfer distances. Recomputing a Boolean can change the edge numbers, so the macro matches edges by length and sampled points on the transformed curves. It stops if it cannot identify an edge uniquely.

## Supported models

Tested with FreeCAD 1.0 using the **Part** workbench.

| Type | Supported objects |
| --- | --- |
| Primitives | Box, cylinder, cone, sphere, torus, prism, wedge and ellipsoid |
| Booleans | Cut, Fuse, Common, MultiFuse and MultiCommon |
| Edge operations | Part fillets and chamfers, including unequal end radii or distances where the result can be verified |
| Links | Single, unscaled `App::Link` objects referring to whole objects |

The macro uses the current values of dimensions and placements. Expressions, attachments and links back to the source document are not retained. Changing one copy of a shared primitive will no longer change the others.

The original construction tree must be present. The macro cannot reconstruct it from a mesh, an imported solid or a single `Part::Feature` containing only the finished shape. Part Design histories, sketches, extrusions, scaled links and link arrays are outside its scope.

## Verification and troubleshooting

Equal volumes alone would let a misplaced hole pass unnoticed. The macro also subtracts each finished solid from the other and checks that both differences have negligible volume. The tolerance is the larger of 10⁻⁸ mm³ and 10⁻⁹ times the original volume.

If conversion fails, the macro closes the incomplete copy. Check **View → Panels → Report view** for details. For a large tree, try converting the operands of the failing operation separately to isolate the problem.

- **Unsupported CSG node** — the message names the object and its FreeCAD type. Check that you selected a supported Part operation.
- **Cannot uniquely identify an edge** — the rebuilt operand has no matching edge or more than one plausible match.
- **Rebuilt solid failed the two-way volume difference check** — the geometry differs or the modelling kernel could not verify equivalence. Try the same check on smaller branches to locate the discrepancy.
