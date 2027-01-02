# SPDX-License-Identifier: GPL-3.0-or-later

"""
Verdant Lite — Procedural 3D Surface-Crawling Vine & Moss Engine (Blender 4.2 - 5.3+).
Self-contained BVHTree solver + 3D sculpted leaf/moss builders + translucent PBR shaders + Geometry Nodes.
"""

import math
import random
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

GN_NAME = "VerdantLite_Foliage_GN"
MOD_NAME = "VerdantLite_Growth"


def build_target_bvh(target_obj, depsgraph):
    return build_multi_target_bvh([target_obj], depsgraph)


def build_multi_target_bvh(target_objs, depsgraph):
    all_verts = []
    all_polys = []
    voff = 0
    for obj in target_objs:
        if not obj or obj.type != "MESH":
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
        try:
            mesh.transform(obj.matrix_world)
            all_verts.extend(v.co.copy() for v in mesh.vertices)
            for p in mesh.polygons:
                all_polys.append(tuple(vi + voff for vi in p.vertices))
            voff += len(mesh.vertices)
        finally:
            eval_obj.to_mesh_clear()
    if not all_verts or not all_polys:
        return None
    return BVHTree.FromPolygons(all_verts, all_polys)


def compute_auto_scale_factor(target_objs):
    pts = []
    for obj in target_objs:
        if obj and obj.type == "MESH":
            mw = obj.matrix_world
            pts.extend(mw @ Vector(c) for c in obj.bound_box)
    if not pts:
        return 1.0
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    diag = Vector((max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))).length
    return max(0.45, min(2.8, (diag / 2.2) ** 0.52))


def _perp_tangent(normal, rng):
    ref = Vector((0.0, 0.0, 1.0)) if abs(normal.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    t1 = normal.cross(ref).normalized()
    t2 = normal.cross(t1).normalized()
    ang = rng.uniform(0.0, 2.0 * math.pi)
    return (t1 * math.cos(ang) + t2 * math.sin(ang)).normalized()


def _proj_tangent(vec, normal):
    proj = vec - normal * vec.dot(normal)
    return proj.normalized() if proj.length >= 1e-5 else Vector((0.0, 0.0, 0.0))


def trace_vine_network(
    bvh,
    root_world,
    *,
    vine_count=7,
    steps=48,
    step_size=0.045,
    adhesion=0.88,
    upward_bias=0.52,
    gravity=0.06,
    branch_prob=0.14,
    surface_offset=0.008,
    seed=42,
):
    rng = random.Random(seed)
    hit_loc, hit_norm, _, _ = bvh.find_nearest(root_world)
    if hit_loc is None:
        return []

    start_pos = hit_loc + hit_norm * surface_offset
    start_norm = hit_norm.normalized()
    splines = []
    queue = []

    base_ref = Vector((0.0, 0.0, 1.0)) if abs(start_norm.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    t1 = start_norm.cross(base_ref).normalized()
    t2 = start_norm.cross(t1).normalized()

    for i in range(max(1, vine_count)):
        ang = (2.0 * math.pi * i / max(1, vine_count)) + rng.uniform(-0.35, 0.35)
        init_dir = (t1 * math.cos(ang) + t2 * math.sin(ang)).normalized()
        up_p = _proj_tangent(Vector((0.0, 0.0, 1.0)), start_norm)
        if up_p.length > 1e-4:
            init_dir = (init_dir * 0.72 + up_p * (upward_bias * 0.55)).normalized()
        s_len = max(8, int(steps * rng.uniform(0.75, 1.18)))
        queue.append((start_pos.copy(), init_dir, start_norm.copy(), s_len, 0, rng.uniform(0.85, 1.15)))

    max_splines = max(44, vine_count * 8)
    up_vec = Vector((0.0, 0.0, 1.0))
    down_vec = Vector((0.0, 0.0, -1.0))

    while queue and len(splines) < max_splines:
        pos, direction, norm, rem_steps, depth, rad_mult = queue.pop(0)
        pts = [pos.copy()]
        radii = [rad_mult * (0.72 ** depth)]
        cur_pos = pos.copy()
        cur_dir = direction.normalized()
        cur_norm = norm.normalized()

        for s in range(1, rem_steps + 1):
            frac = s / float(rem_steps)
            jitter = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if jitter.length > 1e-5:
                jitter.normalize()

            desired = (
                cur_dir * 0.74
                + _proj_tangent(up_vec, cur_norm) * (max(0.0, upward_bias) * 0.36)
                + _proj_tangent(down_vec, cur_norm) * (max(0.0, -upward_bias) * 0.36 + gravity * 0.30)
                + _proj_tangent(jitter, cur_norm) * 0.30
            )
            desired = _perp_tangent(cur_norm, rng) if desired.length < 1e-5 else desired.normalized()

            cand = cur_pos + desired * step_size
            loc, nrm, _, _ = bvh.find_nearest(cand)
            if loc is None:
                break

            ripple = surface_offset * (1.0 + 0.35 * math.sin(s * 0.85))
            snapped = loc + nrm * ripple
            new_pos = cand.lerp(snapped, min(1.0, max(0.35, adhesion)))
            move = new_pos - cur_pos
            if move.length < step_size * 0.15:
                cur_dir = _perp_tangent(nrm, rng)
                cur_pos = snapped + cur_dir * (step_size * 0.5)
            else:
                cur_dir = move.normalized()
                cur_pos = new_pos
            cur_norm = nrm.normalized()

            pts.append(cur_pos.copy())
            taper = max(0.18, 1.0 - 0.78 * (frac ** 1.25))
            radii.append(rad_mult * (0.72 ** depth) * taper)

            if (
                depth < 2
                and 4 <= s <= rem_steps - 6
                and len(splines) + len(queue) < max_splines
                and rng.random() < branch_prob
            ):
                side_sign = 1.0 if rng.random() < 0.5 else -1.0
                side_vec = cur_norm.cross(cur_dir)
                if side_vec.length > 1e-4:
                    side_vec.normalize()
                    b_dir = (cur_dir * 0.58 + side_vec * (side_sign * 0.72)).normalized()
                    b_steps = max(7, int((rem_steps - s) * rng.uniform(0.55, 0.88)))
                    queue.append((cur_pos.copy(), b_dir, cur_norm.copy(), b_steps, depth + 1, rad_mult * taper))

        if len(pts) >= 4:
            splines.append({"points": pts, "radii": radii})

    return splines


def create_vine_curve(name, splines, collection=None, parent=None):
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 4
    for sp in splines:
        pts, radii = sp["points"], sp["radii"]
        spline = curve_data.splines.new(type="POLY")
        spline.points.add(len(pts) - 1)
        for i, (pt, rad) in enumerate(zip(pts, radii)):
            spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
            spline.points[i].radius = max(0.05, rad)
    obj = bpy.data.objects.new(name, curve_data)
    (collection or bpy.context.scene.collection).objects.link(obj)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def _build_ivy_leaf(bm):
    uv_layer = bm.loops.layers.uv.new("UVMap")
    profile = [
        (0.00, 0.00, 0.000, 0.000),
        (0.18, 0.04, 0.015, 0.025),
        (0.42, 0.16, 0.036, 0.048),
        (0.54, 0.30, 0.048, 0.062),
        (0.44, 0.44, 0.046, 0.050),
        (0.32, 0.54, 0.038, 0.044),
        (0.38, 0.68, 0.024, 0.036),
        (0.28, 0.84, -0.010, 0.022),
        (0.13, 0.96, -0.048, 0.010),
        (0.00, 1.08, -0.085, 0.000),
    ]
    rows = []
    for xw, y, zm, zl in profile:
        if xw <= 1e-4:
            rows.append((bm.verts.new((0.0, y, zm)),))
        else:
            rows.append((
                bm.verts.new((-xw, y, zm + zl)),
                bm.verts.new((-xw * 0.50, y, zm + zl * 0.68 + 0.012)),
                bm.verts.new((0.0, y, zm)),
                bm.verts.new((xw * 0.50, y, zm + zl * 0.68 + 0.012)),
                bm.verts.new((xw, y, zm + zl)),
            ))
    v0, r1 = rows[0][0], rows[1]
    bm.faces.new((v0, r1[2], r1[1], r1[0]))
    bm.faces.new((v0, r1[4], r1[3], r1[2]))
    for i in range(1, len(rows) - 2):
        a, b = rows[i], rows[i + 1]
        for j in range(4):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    rl, vt = rows[-2], rows[-1][0]
    bm.faces.new((rl[0], rl[1], rl[2], vt))
    bm.faces.new((rl[2], rl[3], rl[4], vt))
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (0.5 + co.x * 0.85, max(0.0, min(1.0, co.y / 1.08)))


def _build_moss_tuft(bm):
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for count, phase, length, height, width in ((6, 0.0, 0.56, 0.22, 0.13), (4, 0.38, 0.38, 0.34, 0.10)):
        for i in range(count):
            ang = (2.0 * math.pi * i) / count + phase
            ca, sa = math.cos(ang), math.sin(ang)

            def pt(lx, ly, lz):
                return bm.verts.new((lx * ca - ly * sa, lx * sa + ly * ca, lz))

            v0 = pt(0.0, 0.0, 0.0)
            v1l, v1r = pt(-width, length * 0.40, height * 0.55), pt(width, length * 0.40, height * 0.55)
            v2l, v2r = pt(-width * 0.65, length * 0.78, height * 0.92), pt(width * 0.65, length * 0.78, height * 0.92)
            v3 = pt(0.0, length, height * 0.85)
            for fv, uv_y in (((v0, v1r, v1l), 0.25), ((v1l, v1r, v2r, v2l), 0.65), ((v2l, v2r, v3), 0.95)):
                f = bm.faces.new(fv)
                for loop in f.loops:
                    loop[uv_layer].uv = (0.5, uv_y if loop.vert != v0 else 0.05)


def get_foliage_mesh_object(shape_key, material):
    base = "VerdantLite_Leaf_Moss_v2" if shape_key == "MOSS" else "VerdantLite_Leaf_Ivy_v2"
    name = f"{base}_{material.name}"
    mesh = bpy.data.meshes.get(name)
    if mesh is None:
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        (_build_moss_tuft if shape_key == "MOSS" else _build_ivy_leaf)(bm)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.get(name) or bpy.data.objects.new(name, mesh)
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def _set_in(node, name, val):
    inp = node.inputs.get(name)
    if inp is not None:
        inp.default_value = val


def get_stem_material(species_key, pdata):
    mat_name = f"VerdantLite_Stem_{species_key}"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 24.0
    noise.inputs["Detail"].default_value = 5.0
    base = pdata["stem_color"]
    cmix = nt.nodes.new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    cmix.inputs[6].default_value = (base[0] * 0.45, base[1] * 0.45, base[2] * 0.45, 1.0)
    cmix.inputs[7].default_value = base
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.32
    _set_in(bsdf, "Roughness", min(0.95, pdata["roughness"] + 0.32))
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], cmix.inputs[0])
    nt.links.new(cmix.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def get_leaf_material(species_key, pdata):
    mat_name = f"VerdantLite_Leaf_{species_key}"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.8
    sum_n = nt.nodes.new("ShaderNodeMath")
    sum_n.operation = "ADD"
    pp = nt.nodes.new("ShaderNodeMath")
    pp.operation = "PINGPONG"
    pp.inputs[1].default_value = 1.0
    cmix = nt.nodes.new("ShaderNodeMix")
    cmix.data_type = "RGBA"
    cmix.inputs[6].default_value = pdata["leaf_color_a"]
    cmix.inputs[7].default_value = pdata["leaf_color_b"]
    uv = nt.nodes.new("ShaderNodeTexCoord")
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    tip_mix = nt.nodes.new("ShaderNodeMix")
    tip_mix.data_type = "RGBA"
    tip_mix.inputs[6].default_value = pdata.get("core_color", (0.01, 0.065, 0.01, 1.0))
    cell = nt.nodes.new("ShaderNodeTexNoise")
    cell.inputs["Scale"].default_value = 38.0
    cell.inputs["Detail"].default_value = 6.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.09
    bump.inputs["Distance"].default_value = 0.003
    _set_in(bsdf, "Roughness", pdata["roughness"])
    _set_in(bsdf, "Coat Weight", 0.18 if pdata["roughness"] < 0.4 else 0.0)
    _set_in(bsdf, "Coat Roughness", 0.22)
    _set_in(bsdf, "Subsurface Weight", pdata["subsurface"])
    _set_in(bsdf, "Subsurface Scale", 0.018)
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], sum_n.inputs[0])
    nt.links.new(obj_info.outputs["Random"], sum_n.inputs[1])
    nt.links.new(sum_n.outputs["Value"], pp.inputs[0])
    nt.links.new(pp.outputs["Value"], cmix.inputs[0])
    nt.links.new(uv.outputs["UV"], sep_uv.inputs["Vector"])
    nt.links.new(sep_uv.outputs["Y"], tip_mix.inputs[0])
    nt.links.new(cmix.outputs[2], tip_mix.inputs[7])
    nt.links.new(tip_mix.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(uv.outputs["UV"], cell.inputs["Vector"])
    nt.links.new(cell.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _add_sock(ng, name, io, stype, default=None, mn=None, mx=None):
    s = ng.interface.new_socket(name=name, in_out=io, socket_type=stype)
    if default is not None and hasattr(s, "default_value"):
        s.default_value = default
    if mn is not None and hasattr(s, "min_value"):
        s.min_value = mn
    if mx is not None and hasattr(s, "max_value"):
        s.max_value = mx
    return s


def ensure_gn():
    ng = bpy.data.node_groups.get(GN_NAME)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(GN_NAME, "GeometryNodeTree")
    _add_sock(ng, "Geometry", "INPUT", "NodeSocketGeometry")
    _add_sock(ng, "Leaf Object", "INPUT", "NodeSocketObject")
    _add_sock(ng, "Stem Material", "INPUT", "NodeSocketMaterial")
    _add_sock(ng, "Growth", "INPUT", "NodeSocketFloat", 1.0, 0.0, 1.0)
    _add_sock(ng, "Stem Radius", "INPUT", "NodeSocketFloat", 0.011, 0.001, 0.2)
    _add_sock(ng, "Leaf Spacing", "INPUT", "NodeSocketFloat", 0.036, 0.008, 0.5)
    _add_sock(ng, "Leaf Scale", "INPUT", "NodeSocketFloat", 0.095, 0.01, 1.5)
    _add_sock(ng, "Wind Strength", "INPUT", "NodeSocketFloat", 0.0, 0.0, 2.0)
    _add_sock(ng, "Wind Speed", "INPUT", "NodeSocketFloat", 0.55, 0.0, 5.0)
    _add_sock(ng, "Seed", "INPUT", "NodeSocketInt", 42, 0, 9999)
    _add_sock(ng, "Geometry", "OUTPUT", "NodeSocketGeometry")

    n, l = ng.nodes, ng.links
    gi = n.new("NodeGroupInput")
    go = n.new("NodeGroupOutput")

    trim = n.new("GeometryNodeTrimCurve")
    trim.mode = "FACTOR"
    l.new(gi.outputs["Geometry"], trim.inputs["Curve"])
    l.new(gi.outputs["Growth"], trim.inputs["End"])

    prof = n.new("GeometryNodeCurvePrimitiveCircle")
    prof.inputs["Resolution"].default_value = 6
    l.new(gi.outputs["Stem Radius"], prof.inputs["Radius"])

    c2m = n.new("GeometryNodeCurveToMesh")
    c2m.inputs["Fill Caps"].default_value = True
    l.new(trim.outputs["Curve"], c2m.inputs["Curve"])
    l.new(prof.outputs["Curve"], c2m.inputs["Profile Curve"])

    sm = n.new("GeometryNodeSetShadeSmooth")
    sm.inputs["Shade Smooth"].default_value = True
    l.new(c2m.outputs["Mesh"], sm.inputs["Geometry"])

    smat = n.new("GeometryNodeSetMaterial")
    l.new(sm.outputs["Geometry"], smat.inputs["Geometry"])
    l.new(gi.outputs["Stem Material"], smat.inputs["Material"])

    res = n.new("GeometryNodeResampleCurve")
    if hasattr(res, "mode"):
        res.mode = "LENGTH"
    elif "Mode" in res.inputs:
        res.inputs["Mode"].default_value = "Length"
    l.new(trim.outputs["Curve"], res.inputs["Curve"])
    l.new(gi.outputs["Leaf Spacing"], res.inputs["Length"])

    ct = n.new("GeometryNodeInputTangent")
    al = n.new("FunctionNodeAlignEulerToVector")
    al.axis = "Y"
    l.new(ct.outputs["Tangent"], al.inputs["Vector"])

    rr = n.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value = (-0.65, -0.75, -2.4)
    rr.inputs["Max"].default_value = (0.65, 0.75, 2.4)
    l.new(gi.outputs["Seed"], rr.inputs["Seed"])

    ar = n.new("ShaderNodeVectorMath")
    ar.operation = "ADD"
    l.new(al.outputs["Rotation"], ar.inputs[0])
    l.new(rr.outputs["Value"], ar.inputs[1])

    rs = n.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    rs.inputs["Min"].default_value = 0.68
    rs.inputs["Max"].default_value = 1.32
    l.new(gi.outputs["Seed"], rs.inputs["Seed"])

    sp_p = n.new("GeometryNodeSplineParameter")
    tm = n.new("ShaderNodeMapRange")
    tm.inputs["To Min"].default_value = 1.15
    tm.inputs["To Max"].default_value = 0.42
    l.new(sp_p.outputs["Factor"], tm.inputs["Value"])

    mtap = n.new("ShaderNodeMath")
    mtap.operation = "MULTIPLY"
    l.new(rs.outputs["Value"], mtap.inputs[0])
    l.new(tm.outputs["Result"], mtap.inputs[1])

    ms = n.new("ShaderNodeMath")
    ms.operation = "MULTIPLY"
    l.new(mtap.outputs["Value"], ms.inputs[0])
    l.new(gi.outputs["Leaf Scale"], ms.inputs[1])

    oi = n.new("GeometryNodeObjectInfo")
    oi.transform_space = "ORIGINAL"
    l.new(gi.outputs["Leaf Object"], oi.inputs["Object"])

    inst = n.new("GeometryNodeInstanceOnPoints")
    l.new(res.outputs["Curve"], inst.inputs["Points"])
    l.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    l.new(ar.outputs["Vector"], inst.inputs["Rotation"])
    l.new(ms.outputs["Value"], inst.inputs["Scale"])

    st = n.new("GeometryNodeInputSceneTime")
    mt = n.new("ShaderNodeMath")
    mt.operation = "MULTIPLY"
    l.new(st.outputs["Seconds"], mt.inputs[0])
    l.new(gi.outputs["Wind Speed"], mt.inputs[1])

    pi = n.new("GeometryNodeInputPosition")
    wn = n.new("ShaderNodeTexNoise")
    wn.noise_dimensions = "4D"
    wn.inputs["Scale"].default_value = 1.6
    wn.inputs["Detail"].default_value = 2.0
    l.new(pi.outputs["Position"], wn.inputs["Vector"])
    l.new(mt.outputs["Value"], wn.inputs["W"])

    sn = n.new("ShaderNodeVectorMath")
    sn.operation = "SUBTRACT"
    sn.inputs[1].default_value = (0.5, 0.5, 0.5)
    l.new(wn.outputs["Color"], sn.inputs[0])

    sw = n.new("ShaderNodeVectorMath")
    sw.operation = "SCALE"
    l.new(sn.outputs["Vector"], sw.inputs[0])
    l.new(gi.outputs["Wind Strength"], sw.inputs["Scale"])

    ri = n.new("GeometryNodeRotateInstances")
    ri.inputs["Local Space"].default_value = True
    l.new(inst.outputs["Instances"], ri.inputs["Instances"])
    l.new(sw.outputs["Vector"], ri.inputs["Rotation"])

    jn = n.new("GeometryNodeJoinGeometry")
    l.new(smat.outputs["Geometry"], jn.inputs["Geometry"])
    l.new(ri.outputs["Instances"], jn.inputs["Geometry"])
    l.new(jn.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def _sock_id(ng, name):
    for item in ng.interface.items_tree:
        if item.in_out == "INPUT" and item.name == name:
            return item.identifier
    return None


def _set_mod_socket(mod, sid, val):
    if hasattr(mod, "properties") and hasattr(mod.properties, "inputs"):
        grp = mod.properties.inputs.get(sid)
        if grp is not None:
            grp["value"] = val
            return
    mod[sid] = val


def attach_modifier(vine_obj, leaf_obj, stem_mat, **kwargs):
    ng = ensure_gn()
    mod = vine_obj.modifiers.get(MOD_NAME) or vine_obj.modifiers.new(name=MOD_NAME, type="NODES")
    mod.node_group = ng
    vals = {
        "Leaf Object": leaf_obj,
        "Stem Material": stem_mat,
        "Growth": float(kwargs.get("growth", 1.0)),
        "Stem Radius": float(kwargs.get("stem_radius", 0.011)),
        "Leaf Spacing": max(0.008, float(kwargs.get("leaf_spacing", 0.036))),
        "Leaf Scale": max(0.01, float(kwargs.get("leaf_scale", 0.095))),
        "Wind Strength": float(kwargs.get("wind_strength", 0.0)),
        "Wind Speed": float(kwargs.get("wind_speed", 0.55)),
        "Seed": int(kwargs.get("seed", 42)),
    }
    for k, v in vals.items():
        sid = _sock_id(ng, k)
        if sid is not None:
            _set_mod_socket(mod, sid, v)
    vine_obj.update_tag()
    return mod


def update_param(vine_obj, name, value):
    mod = vine_obj.modifiers.get(MOD_NAME)
    if not mod or not mod.node_group:
        return
    sid = _sock_id(mod.node_group, name)
    if sid is not None:
        _set_mod_socket(mod, sid, value)
        vine_obj.update_tag()
