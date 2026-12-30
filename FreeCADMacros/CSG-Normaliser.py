"""FreeCAD 1.0: select the final Part operation or primitive, then run this macro.
Creates an independent document. Dimensions and placements are evaluated once.
For use from Python: new_root = csg_to_leaves(old_root)
Only rigid placements, native solid primitives and the operations below are accepted.
A plain Part::Feature has no recoverable construction history.

Written by GPT 6.3 Astra

30 December 2026

Licence: GPL

"""
import FreeCAD as App
import Part

_DRESS = {"Part::Chamfer", "Part::Fillet"}

_BINARY = {"Part::Cut", "Part::Fuse", "Part::Common"}
_MULTI = {"Part::MultiFuse", "Part::MultiCommon"}
_SOLIDS = {"Part::" + name for name in
           ("Box", "Sphere", "Cylinder", "Cone", "Torus", "Prism", "Wedge", "Ellipsoid")}


def _check(obj):
    if obj is None or "Invalid" in obj.State:
        raise ValueError("Missing or invalid operand: " + str(obj))
    if not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.Solids:
        raise ValueError("Expected a solid at " + obj.Label + " (" + obj.TypeId + ")")


def _context(root):
    # Only the selected root needs the enclosing Part transformations.
    group = root.getParentGeoFeatureGroup()
    return group.getGlobalPlacement() if group else App.Placement()


def _moved(shape, transform):
    result = shape.copy()
    result.Placement = transform.multiply(shape.Placement)
    return result


def _same_solid(expected, actual):
    tol = max(1e-8, abs(expected.Volume) * 1e-9)  # cubic mm
    if abs(actual.Volume - expected.Volume) > tol:
        return False
    for a, b in ((expected, actual), (actual, expected)):
        diff = a.cut(b)
        if diff.isNull() or not diff.isValid() or abs(diff.Volume) > tol:
            return False
    return True


def _on_edge(samples, edge, tol):
    return all(edge.distToShape(Part.Vertex(p))[0] <= tol for p in samples)


def _remap(feature, base, transform):
    # Edge indices are 1-based and refer to the operand BEFORE dressing.
    # Compare points on the curves in both directions. This also works for
    # a closed circular edge with a different seam or reversed traversal.
    old = feature.Base.Shape.Edges
    edges = base.Shape.Edges
    lengths = [e.Length for e in edges]
    result = []
    used = set()
    for number, a, b in feature.Edges:
        if number < 1 or number > len(old):
            raise ValueError("Invalid edge index on " + feature.Label)
        ref = _moved(old[number - 1], transform)
        length = ref.Length
        tol = max(1e-6, 1e-9 * length)
        points = ref.discretize(Number=11)
        matches = []
        for n, edge in enumerate(edges, 1):
            if abs(length - lengths[n - 1]) > tol:
                continue
            if (_on_edge(points, edge, tol) and
                    _on_edge(edge.discretize(Number=11), ref, tol)):
                matches.append(n)
        if len(matches) != 1 or matches[0] in used:
            raise ValueError("%s: cannot uniquely identify Edge%d (matches %s)"
                             % (feature.Label, number, matches))
        used.add(matches[0])
        result.append((matches[0], a, b))
    if not result:
        raise ValueError("No selected edges on " + feature.Label)
    return result


def csg_to_leaves(root, verify=True):
    """Return the rebuilt root in a new document, expressed in world coordinates.

    verify=True additionally checks both directed differences of the two solids.
    The source must be a native CSG tree, with operands in their operator's frame.
    Part::Fillet and Part::Chamfer remain editable unary nodes.
    Ordinary single, unscaled App::Links to whole objects are expanded.
    """
    source = root.Document
    source.recompute()
    _check(root)
    outer = _context(root)
    dest = App.newDocument("CSGLeaves")
    dest.Label = root.Label + " - placements at leaves"
    active = set()
    operators = []
    leaves = []

    def visit(obj, above, use_local=True):
        # Invariant: above maps the parent's coordinates into output space.
        # For every Boolean op, T(op(A,B)) = op(T(A),T(B)).
        _check(obj)
        key = (obj.Document.Name, obj.Name)
        if key in active:
            raise ValueError("Cyclic dependency at " + obj.Label)
        active.add(key)
        try:
            typ = obj.TypeId
            local = obj.Placement if use_local else App.Placement()
            world = above.multiply(local)   # apply local first, then above
            if typ == "App::Link":
                target = obj.LinkedObject
                if (obj.ElementCount or not hasattr(target, "TypeId") or
                        (obj.ScaleVector - App.Vector(1, 1, 1)).Length > 1e-12):
                    raise ValueError("Expected a single unscaled whole-object link: " + obj.Label)
                # LinkTransform=False replaces the target's own placement.
                return visit(target, world, bool(obj.LinkTransform))

            if typ in _SOLIDS:
                # Copy evaluated geometric parameters only. No expressions,
                # attachments or links back to the old document.
                new = dest.addObject(typ, obj.Name)
                group = typ.split("::")[-1]
                for prop in new.PropertiesList:
                    if new.getGroupOfProperty(prop) == group:
                        setattr(new, prop, getattr(obj, prop))
                new.Placement = world
                leaves.append(new)
            elif typ in _DRESS:
                # Rigid motion preserves radii and setbacks. Rebuild the
                # operand first, so its actual new edge numbering is available.
                base = visit(obj.Base, world)
                dest.recompute()
                _check(base)
                specs = _remap(obj, base, world)
                new = dest.addObject(typ, obj.Name)
                new.Base = base
                new.Edges = specs
                new.Placement = App.Placement()
                dest.recompute()
                _check(new)
                # Unequal values can depend on edge or adjacent face order.
                # Try the opposite convention only if geometry confirms it.
                if any(a != b for _, a, b in specs):
                    expected = _moved(obj.Shape, world.multiply(obj.Placement.inverse()))
                    if not _same_solid(expected, new.Shape):
                        new.Edges = [(i, b, a) for i, a, b in specs]
                        dest.recompute()
                        _check(new)
                        if not _same_solid(expected, new.Shape):
                            raise ValueError("Cannot reproduce asymmetric edges on " + obj.Label)
                operators.append(new)
            elif typ in _BINARY or typ in _MULTI:
                operands = [obj.Base, obj.Tool] if typ in _BINARY else list(obj.Shapes)
                copies = [visit(child, world) for child in operands]
                new = dest.addObject(typ, obj.Name)
                if typ in _BINARY:
                    new.Base, new.Tool = copies  # preserve subtraction order
                else:
                    new.Shapes = copies
                new.Refine = obj.Refine
                new.Placement = App.Placement()
                operators.append(new)
            else:
                raise ValueError("Unsupported CSG node: %s (%s). Select the original "
                                 "Part tree, with its construction history." % (obj.Label, typ))
            new.Label = obj.Label
            return new
        finally:
            active.remove(key)

    try:
        result = visit(root, outer)
        dest.recompute()
        for item in leaves + operators:
            _check(item)
        for op in operators:
            if not op.Placement.isIdentity():
                raise RuntimeError("Unexpected placement on " + op.Label)
        if not result.Shape.isValid():
            raise RuntimeError("Recomputed shape is invalid")
        if verify and not _same_solid(_moved(root.Shape, outer), result.Shape):
            raise RuntimeError("Rebuilt solid failed the two-way volume difference check")
        if App.GuiUp:
            import FreeCADGui as Gui
            for item in dest.Objects:
                item.Visibility = (item == result)
            view = Gui.getDocument(dest.Name).activeView()
            view.viewAxonometric()
            view.fitAll()
        App.Console.PrintMessage("CSG: %d leaves, %d operators with identity placement. %s\n" %
            (len(leaves), len(operators), "Geometry verified." if verify else "Difference check skipped."))
        return result
    except Exception:
        App.closeDocument(dest.Name)
        App.setActiveDocument(source.Name)
        raise


def run_selected():
    import FreeCADGui as Gui
    selected = Gui.Selection.getSelection()
    if len(selected) != 1:
        raise ValueError("Select one final Part operation or primitive in the tree, then run again.")
    return csg_to_leaves(selected[0])


if __name__ == "__main__" and App.GuiUp:
    run_selected()
