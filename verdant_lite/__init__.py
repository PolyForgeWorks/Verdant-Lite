# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "Verdant Lite",
    "author": "PolyForgeWorks",
    "version": (2, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar (N) > Verdant",
    "description": "Free Procedural 3D Ivy & Moss (Multi-Mesh Crawl, Auto-Fit Target Scale, Live Growth & Wind)",
    "category": "Add Mesh",
}

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup
from bpy_extras import view3d_utils
from mathutils import Vector

from . import engine, presets

VERDANT_LITE_TAG = "verdant_lite_vine"
_SYNCING = False


def _get_active_vine(context):
    obj = context.active_object
    return obj if (obj and obj.get(VERDANT_LITE_TAG)) else None


def _ensure_col(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _on_species_change(self, context):
    global _SYNCING
    if _SYNCING:
        return
    pdata = presets.SPECIES_PRESETS[self.species_key]
    _SYNCING = True
    try:
        self.vine_count = pdata["vine_count"]
        self.steps = pdata["steps"]
        self.step_size = pdata["step_size"]
        self.stem_radius = pdata["stem_radius"]
        self.leaf_density = pdata["leaf_density"]
        self.leaf_scale = pdata["leaf_scale"]
        self.wind_speed = pdata["wind_speed"]
    finally:
        _SYNCING = False


def _on_live_change(self, context):
    if _SYNCING:
        return
    vine = _get_active_vine(context)
    if not vine:
        return
    engine.update_param(vine, "Growth", float(self.growth))
    engine.update_param(vine, "Stem Radius", float(self.stem_radius))
    engine.update_param(vine, "Leaf Spacing", max(0.008, float(self.leaf_density)))
    engine.update_param(vine, "Leaf Scale", max(0.01, float(self.leaf_scale)))
    engine.update_param(vine, "Wind Strength", 0.30 if self.animate_wind else 0.0)
    engine.update_param(vine, "Wind Speed", float(self.wind_speed))
    engine.update_param(vine, "Seed", int(self.seed))


def _spawn(context, target_obj, root_world, props):
    pdata = presets.SPECIES_PRESETS[props.species_key]
    targets = [o for o in context.selected_objects if o.type == "MESH" and not o.get(VERDANT_LITE_TAG)]
    if target_obj and target_obj not in targets:
        targets.append(target_obj)
    bvh = engine.build_multi_target_bvh(targets, context.evaluated_depsgraph_get())
    if bvh is None:
        return None
    sc = engine.compute_auto_scale_factor(targets) if props.auto_scale else 1.0
    splines = engine.trace_vine_network(
        bvh,
        root_world,
        vine_count=props.vine_count,
        steps=props.steps,
        step_size=props.step_size * sc,
        adhesion=pdata["adhesion"],
        upward_bias=pdata["upward_bias"],
        gravity=pdata["gravity"],
        branch_prob=pdata["branch_prob"],
        surface_offset=props.surface_offset * sc,
        seed=props.seed,
    )
    if not splines:
        return None

    col = _ensure_col("VerdantLite_Vines")
    stem_mat = engine.get_stem_material(props.species_key, pdata)
    leaf_mat = engine.get_leaf_material(props.species_key, pdata)
    leaf_obj = engine.get_foliage_mesh_object(pdata["leaf_shape"], leaf_mat)
    vine = engine.create_vine_curve(f"VerdantLite_{pdata['label'].replace(' ', '_')}", splines, collection=col, parent=target_obj)
    vine[VERDANT_LITE_TAG] = True
    vine["vl_target"] = target_obj.name
    vine["vl_root"] = (root_world.x, root_world.y, root_world.z)

    engine.attach_modifier(
        vine,
        leaf_obj,
        stem_mat,
        growth=props.growth,
        stem_radius=props.stem_radius * sc,
        leaf_spacing=max(0.008, props.leaf_density * sc),
        leaf_scale=props.leaf_scale * sc,
        wind_strength=0.30 if props.animate_wind else 0.0,
        wind_speed=props.wind_speed,
        seed=props.seed,
    )
    return vine


class VerdantLiteProps(PropertyGroup):
    species_key: EnumProperty(name="Free Species", items=presets.SPECIES_ITEMS, default="ENGLISH_IVY", update=_on_species_change)
    auto_scale: BoolProperty(name="Auto-Fit Target Scale", description="Automatically calibrate vine & leaf size to target bounding box", default=True)
    vine_count: IntProperty(name="Primary Vines", default=7, min=1, max=24)
    steps: IntProperty(name="Vine Length", default=48, min=10, max=140)
    step_size: FloatProperty(name="Step Size", default=0.045, min=0.008, max=0.5, precision=3)
    surface_offset: FloatProperty(name="Surface Offset", default=0.008, min=0.001, max=0.1, precision=4)
    seed: IntProperty(name="Random Seed", default=42, min=0, max=9999, update=_on_live_change)

    growth: FloatProperty(name="Growth Progress", default=1.0, min=0.0, max=1.0, subtype="FACTOR", update=_on_live_change)
    stem_radius: FloatProperty(name="Stem Thickness", default=0.011, min=0.001, max=0.12, precision=4, update=_on_live_change)
    leaf_density: FloatProperty(name="Leaf Spacing", default=0.036, min=0.010, max=0.25, precision=3, update=_on_live_change)
    leaf_scale: FloatProperty(name="Leaf Scale", default=0.095, min=0.015, max=0.60, precision=3, update=_on_live_change)
    animate_wind: BoolProperty(name="Animate Wind Sway", default=False, update=_on_live_change)
    wind_speed: FloatProperty(name="Wind Speed", default=0.55, min=0.0, max=3.0, update=_on_live_change)
    status_text: StringProperty(name="Status", default="Select a mesh & click Grow or Click-to-Plant")


class VERDANTLITE_OT_grow_cursor(Operator):
    bl_idname = "verdantlite.grow_cursor"
    bl_label = "Grow at 3D Cursor"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        props = context.scene.verdant_lite
        target = context.active_object
        if target and target.get(VERDANT_LITE_TAG):
            target = bpy.data.objects.get(target.get("vl_target", "")) or target.parent
        if not target or target.type != "MESH":
            self.report({"WARNING"}, "Select a target mesh object first")
            return {"CANCELLED"}
        vine = _spawn(context, target, context.scene.cursor.location.copy(), props)
        if not vine:
            self.report({"WARNING"}, "No surface found near 3D Cursor")
            return {"CANCELLED"}
        bpy.ops.object.select_all(action="DESELECT")
        vine.select_set(True)
        context.view_layer.objects.active = vine
        props.status_text = f"Grew {presets.SPECIES_PRESETS[props.species_key]['label']} on {target.name}"
        return {"FINISHED"}


class VERDANTLITE_OT_click_grow(Operator):
    bl_idname = "verdantlite.click_grow"
    bl_label = "Click-to-Plant on Mesh"
    bl_options = {"REGISTER", "UNDO"}

    def modal(self, context, event):
        if event.type in {"RIGHTMOUSE", "ESC"}:
            context.area.header_text_set(None)
            context.scene.verdant_lite.status_text = "Click-to-Plant finished"
            return {"FINISHED"}
        if event.type == "LEFTMOUSE" and event.value == "PRESS":
            region, rv3d = context.region, context.region_data
            coord = (event.mouse_region_x, event.mouse_region_y)
            ro = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
            rd = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
            hit, loc, _, _, obj, _ = context.scene.ray_cast(context.evaluated_depsgraph_get(), ro, rd)
            if hit and obj and obj.type == "MESH" and not obj.get(VERDANT_LITE_TAG):
                props = context.scene.verdant_lite
                props.seed = (props.seed + 7) % 9999
                if _spawn(context, obj, loc, props):
                    props.status_text = f"Planted {presets.SPECIES_PRESETS[props.species_key]['label']} on {obj.name}"
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}

    def invoke(self, context, event):
        if context.area.type != "VIEW_3D":
            self.report({"WARNING"}, "Run from 3D Viewport")
            return {"CANCELLED"}
        context.area.header_text_set("Verdant Lite: LEFT-CLICK mesh to grow ivy/moss | RIGHT-CLICK / ESC to exit")
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}


class VERDANTLITE_OT_regenerate(Operator):
    bl_idname = "verdantlite.regenerate"
    bl_label = "Regenerate Vine"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        vine = _get_active_vine(context)
        if not vine:
            return {"CANCELLED"}
        target = bpy.data.objects.get(vine.get("vl_target", "")) or vine.parent
        root_co = vine.get("vl_root")
        if not target or root_co is None:
            return {"CANCELLED"}
        props = context.scene.verdant_lite
        rv = Vector((root_co[0], root_co[1], root_co[2]))
        bpy.data.objects.remove(vine, do_unlink=True)
        nv = _spawn(context, target, rv, props)
        if nv:
            bpy.ops.object.select_all(action="DESELECT")
            nv.select_set(True)
            context.view_layer.objects.active = nv
        return {"FINISHED"}


class VERDANTLITE_PT_main(Panel):
    bl_label = "Verdant Lite v2.0"
    bl_idname = "VERDANTLITE_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Verdant"

    def draw(self, context):
        layout = self.layout
        props = context.scene.verdant_lite

        box = layout.box()
        box.label(text="1. Free Botanical Species (2 Built-In)", icon="OUTLINER_OB_CURVES")
        box.prop(props, "species_key", text="")
        box.prop(props, "auto_scale")
        r1 = box.row(align=True)
        r1.scale_y = 1.3
        r1.operator("verdantlite.grow_cursor", text="Grow at Cursor", icon="PIVOT_CURSOR")
        r2 = box.row(align=True)
        r2.scale_y = 1.25
        r2.operator("verdantlite.click_grow", text="Click-to-Plant on Mesh", icon="BRUSH_DATA")

        lbox = layout.box()
        lbox.label(text="2. Live Growth, Leaves & Wind", icon="MOD_NODES")
        col = lbox.column(align=True)
        col.prop(props, "growth", slider=True)
        col.prop(props, "leaf_scale")
        col.prop(props, "leaf_density")
        col.prop(props, "stem_radius")
        wrow = lbox.row(align=True)
        wrow.prop(props, "animate_wind", toggle=True, icon="FORCE_WIND")
        if props.animate_wind:
            wrow.prop(props, "wind_speed", text="Speed")

        sbox = layout.box()
        sbox.label(text="3. Growth Solver", icon="OUTLINER_DATA_CURVE")
        scol = sbox.column(align=True)
        scol.prop(props, "vine_count")
        scol.prop(props, "steps")
        scol.prop(props, "step_size")
        scol.prop(props, "surface_offset")
        scol.prop(props, "seed")
        if _get_active_vine(context):
            sbox.operator("verdantlite.regenerate", text="Regenerate Selected Vine", icon="FILE_REFRESH")

        if props.status_text:
            layout.label(text=props.status_text, icon="INFO")

        pbox = layout.box()
        pbox.label(text="Pro v2.0 Unlocks Edge Curtains + 10 Species:", icon="SOLO_ON")
        pbox.label(text="• 1-Click Edit-Mode Edge-Loop Vine Curtains")
        pbox.label(text="• Solarpunk Wisteria, Golden Pothos, Sakura & Biolum")
        pbox.label(text="• Live GPU Reticle + Season Shift + UE5 Freeze")
        prow = pbox.row()
        prow.scale_y = 1.25
        op = prow.operator("wm.url_open", text="Unlock Pro — $14.25 (25% OFF)", icon="URL")
        op.url = "https://polyforgeworks.gumroad.com/l/verdant-pro/VERDANT25"

        fbox = layout.box()
        fbox.label(text="Need Help or Feature Request?", icon="HELP")
        fbox.label(text="Email: codesummer369@gmail.com")
        frow = fbox.row(align=True)
        eop = frow.operator("wm.url_open", text="Email Support", icon="GREASEPENCIL")
        eop.url = "mailto:codesummer369@gmail.com?subject=Verdant%20Lite%20Feedback"
        gop = frow.operator("wm.url_open", text="GitHub Issues", icon="URL")
        gop.url = "https://github.com/PolyForgeWorks/Verdant-Lite/issues"


CLASSES = (
    VerdantLiteProps,
    VERDANTLITE_OT_grow_cursor,
    VERDANTLITE_OT_click_grow,
    VERDANTLITE_OT_regenerate,
    VERDANTLITE_PT_main,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.verdant_lite = bpy.props.PointerProperty(type=VerdantLiteProps)


def unregister():
    if hasattr(bpy.types.Scene, "verdant_lite"):
        del bpy.types.Scene.verdant_lite
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
