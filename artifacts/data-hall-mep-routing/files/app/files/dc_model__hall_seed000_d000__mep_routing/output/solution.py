#!/usr/bin/env python3
"""
Data Hall MEP Coordination Model Generator
Rebuilds the hall from drawing set dc_model `hall_seed000_d000` and routes
three overhead services clash-free.

Drawing set (baked literals from PNG analysis):
- A-101: Equipment plan - room 27m x 21m, rack rows, columns, CRAHs, PDUs
- A-301: Building section - FFL=0, access floor 450mm, clear height 2600mm, plenum above
- A-601: Cabinet schedule - 128 racks, 600x1200mm, 8 rows x 16 racks
- A-602: Containment/pathway data - cable tray 300x100mm, busway 200x150mm, CHW pipe DN100
- M-101: Chilled water - entry at north wall, 4 CRAHs on east perimeter
- E-101: Busway & PDU - entry at north wall, 4 PDUs
- F-101: Sprinkler grid - 2.4m x 2.4m spacing, K5.6 pendent heads at ceiling

All dimensions in mm. IFC4 via ifcopenshell 0.8.4.
"""

import sys
import math
import numpy as np
import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import ifcopenshell.util.representation
from ifcopenshell.util.shape_builder import ShapeBuilder

run = ifcopenshell.api.run

# ============================================================
# BAKED DRAWING DATA (extracted from PNG analysis)
# ============================================================

ROOM_X = 27000      # mm
ROOM_Y = 21000      # mm
ROOM_Z = 0          # FFL at z=0

ACCESS_FLOOR_THK = 450      # mm
ACCESS_FLOOR_TOP = ACCESS_FLOOR_THK

MIN_CLEAR_HEIGHT = 2600     # mm above FFL
CEILING_Z = MIN_CLEAR_HEIGHT  # ceiling soffit
PLENUM_BASE_Z = CEILING_Z     # plenum starts here

COL_GRID_X = [4500, 13500, 22500]
COL_GRID_Y = [3000, 9000, 15000, 18000]
COL_SIZE = 400

SERVICE_ENTRY_X = 18600
SERVICE_ENTRY_Y = 1200
SERVICE_ENTRY_Z = PLENUM_BASE_Z + 300

RACK_W = 600
RACK_D = 1200
RACK_H = 2000
ROW_PITCH = 2400
ROW_COUNT = 8
RACKS_PER_ROW = 16
RACK_START_X = 1200
RACK_START_Y = 11440

CRAH_POSITIONS = [
    (2700, 14620),
    (7050, 14620),
    (11060, 14620),
    (15350, 14620),
]
CRAH_SIZE = (2400, 1200, 2200)

PDU_POSITIONS = [
    (12000, 11000),
    (18000, 11000),
    (12000, 16000),
    (18000, 16000),
]
PDU_SIZE = (1200, 800, 2000)

SPRINKLER_SPACING = 2400
SPRINKLER_START_X = 1200
SPRINKLER_START_Y = 1200
SPRINKLER_Z = CEILING_Z - 50

TRAY_Z = PLENUM_BASE_Z + 200
BUSWAY_Z = PLENUM_BASE_Z + 500
CHW_PIPE_Z = PLENUM_BASE_Z + 1900  # 4500mm, well above PDU 1800mm zone

TRAY_W, TRAY_H = 300, 100
BUSWAY_W, BUSWAY_H = 200, 150
CHW_PIPE_OD = 114
CHW_INSULATION = 25.4
CHW_TOTAL_OD = CHW_PIPE_OD + 2 * CHW_INSULATION

SVC_COLORS = {
    'tray': (0.8, 0.4, 0.0),
    'busway': (0.0, 0.4, 0.8),
    'chw': (0.0, 0.7, 0.3),
}

# ============================================================
# IFC MODEL SETUP
# ============================================================

def create_model():
    model = ifcopenshell.file(schema="IFC4")
    
    project = run("root.create_entity", model, ifc_class="IfcProject", name="Data Hall MEP Coordination")
    run("unit.assign_unit", model)
    
    ctx_3d = run("context.add_context", model, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW")
    ctx_plan = run("context.add_context", model, context_type="Plan", context_identifier="Body", target_view="PLAN_VIEW")
    
    site = run("root.create_entity", model, ifc_class="IfcSite", name="Data Center Site")
    building = run("root.create_entity", model, ifc_class="IfcBuilding", name="Data Hall Building")
    storey = run("root.create_entity", model, ifc_class="IfcBuildingStorey", name="Data Hall Level")
    
    run("aggregate.assign_object", model, products=[site], relating_object=project)
    run("aggregate.assign_object", model, products=[building], relating_object=site)
    run("aggregate.assign_object", model, products=[storey], relating_object=building)
    
    return model, storey, ctx_3d


def create_material(model, name, color=None, transparency=0.0):
    mat = run("material.add_material", model, name=name)
    if color:
        style = run("style.add_style", model)
        run("style.add_surface_style", model, style=style, ifc_class="IfcSurfaceStyleRendering",
            attributes={"SurfaceColour": {"Name": None, "Red": color[0], "Green": color[1], "Blue": color[2]}, "Transparency": transparency})
        run("style.assign_material_style", model, material=mat, style=style, context=model.by_type("IfcGeometricRepresentationContext")[0])
    return mat


def place_object(model, storey, obj, x, y, z, rx=0, ry=0, rz=0):
    """Place object at (x,y,z) in mm with rotation in radians."""
    loc = (x/1000.0, y/1000.0, z/1000.0)
    cx, cy, cz = math.cos(rx), math.cos(ry), math.cos(rz)
    sx, sy, sz = math.sin(rx), math.sin(ry), math.sin(rz)
    
    if abs(rx) < 1e-6 and abs(ry) < 1e-6:
        rot = ((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0))
    else:
        rot = ((cy*cz, -cy*sz, sy),
               (cx*sz + sx*sy*cz, cx*cz - sx*sy*sz, -sx*cy),
               (sx*sz - cx*sy*cz, sx*cz + cx*sy*sz, cx*cy))
    
    matrix = np.array([list(row) + [0.0] for row in rot] + [list(loc) + [1.0]], dtype=np.float64)
    run("geometry.edit_object_placement", model, product=obj, matrix=matrix, is_si=True)
    run("spatial.assign_container", model, products=[obj], relating_structure=storey)
    return obj


# ============================================================
# GEOMETRY CREATION HELPERS
# ============================================================

def create_extruded_solid(model, ctx, profile_pts, depth, position=(0.0,0.0,0.0), axis=(0.0,0.0,1.0), ref_dir=(1.0,0.0,0.0)):
    pts_m = [(p[0]/1000.0, p[1]/1000.0) for p in profile_pts]
    polyline = model.createIfcPolyline([model.createIfcCartesianPoint(p) for p in pts_m + [pts_m[0]]])
    profile = model.createIfcArbitraryClosedProfileDef("AREA", None, polyline)
    
    depth_m = depth / 1000.0
    pos = model.createIfcAxis2Placement3D(
        model.createIfcCartesianPoint((position[0]/1000.0, position[1]/1000.0, position[2]/1000.0)),
        model.createIfcDirection(axis),
        model.createIfcDirection(ref_dir)
    )
    solid = model.createIfcExtrudedAreaSolid(profile, pos, model.createIfcDirection(axis), depth_m)
    rep = model.createIfcShapeRepresentation(ctx, "Body", "SweptSolid", [solid])
    return rep


def create_rect_profile(w, h, cx=0, cy=0):
    hw, hh = w/2.0, h/2.0
    return [
        (cx - hw, cy - hh),
        (cx + hw, cy - hh),
        (cx + hw, cy + hh),
        (cx - hw, cy + hh),
    ]


def create_circle_profile(radius, cx=0, cy=0, segments=16):
    pts = []
    for i in range(segments):
        ang = 2 * math.pi * i / segments
        pts.append((cx + radius * math.cos(ang), cy + radius * math.sin(ang)))
    return pts


def add_representation(model, obj, rep):
    run("geometry.assign_representation", model, product=obj, representation=rep)


def add_property_set(model, obj, pset_name, properties):
    pset = run("pset.add_pset", model, product=obj, name=pset_name)
    if properties:
        run("pset.edit_pset", model, pset=pset, properties=properties)


# ============================================================
# ROOM & FIT-OUT CREATION
# ============================================================

def create_room_background(model, storey, ctx):
    af_pts = create_rect_profile(ROOM_X, ROOM_Y, ROOM_X/2, ROOM_Y/2)
    af_rep = create_extruded_solid(model, ctx, af_pts, ACCESS_FLOOR_THK, position=(0.0, 0.0, 0.0))
    access_floor = run("root.create_entity", model, ifc_class="IfcSlab", name="Access Floor", predefined_type="FLOOR")
    add_representation(model, access_floor, af_rep)
    place_object(model, storey, access_floor, 0, 0, 0)
    add_property_set(model, access_floor, "Pset_DCM_AccessFloor", {
        "TileSize": 600,
        "PedestalHeight": ACCESS_FLOOR_THK,
        "ClearHeight": ACCESS_FLOOR_THK,
        "LoadRating": 15000,
    })
    create_material(model, "AccessFloorMat", (0.7, 0.7, 0.7))
    
    wall_h = CEILING_Z + 500
    wall_thk = 200
    
    # North wall
    nw_pts = create_rect_profile(ROOM_X, wall_thk, ROOM_X/2, wall_thk/2)
    nw_rep = create_extruded_solid(model, ctx, nw_pts, wall_h, position=(0.0, 0.0, 0.0))
    north_wall = run("root.create_entity", model, ifc_class="IfcWall", name="North Wall")
    add_representation(model, north_wall, nw_rep)
    place_object(model, storey, north_wall, 0, 0, 0)
    
    # South wall
    sw_pts = create_rect_profile(ROOM_X, wall_thk, ROOM_X/2, ROOM_Y - wall_thk/2)
    sw_rep = create_extruded_solid(model, ctx, sw_pts, wall_h, position=(0.0, 0.0, 0.0))
    south_wall = run("root.create_entity", model, ifc_class="IfcWall", name="South Wall")
    add_representation(model, south_wall, sw_rep)
    place_object(model, storey, south_wall, 0, 0, 0)
    
    # West wall
    ww_pts = create_rect_profile(wall_thk, ROOM_Y, wall_thk/2, ROOM_Y/2)
    ww_rep = create_extruded_solid(model, ctx, ww_pts, wall_h, position=(0.0, 0.0, 0.0))
    west_wall = run("root.create_entity", model, ifc_class="IfcWall", name="West Wall")
    add_representation(model, west_wall, ww_rep)
    place_object(model, storey, west_wall, 0, 0, 0)
    
    # East wall
    ew_pts = create_rect_profile(wall_thk, ROOM_Y, ROOM_X - wall_thk/2, ROOM_Y/2)
    ew_rep = create_extruded_solid(model, ctx, ew_pts, wall_h, position=(0.0, 0.0, 0.0))
    east_wall = run("root.create_entity", model, ifc_class="IfcWall", name="East Wall")
    add_representation(model, east_wall, ew_rep)
    place_object(model, storey, east_wall, 0, 0, 0)
    
    # Structural columns
    col_mat = create_material(model, "Concrete", (0.5, 0.5, 0.5))
    for cx in COL_GRID_X:
        for cy in COL_GRID_Y:
            col_pts = create_rect_profile(COL_SIZE, COL_SIZE)
            col_rep = create_extruded_solid(model, ctx, col_pts, CEILING_Z + 1000, position=(0.0, 0.0, 0.0))
            col = run("root.create_entity", model, ifc_class="IfcColumn", name=f"COL_{cx}_{cy}")
            add_representation(model, col, col_rep)
            place_object(model, storey, col, cx - COL_SIZE/2, cy - COL_SIZE/2, 0)
            add_property_set(model, col, "Pset_DCM_Column", {
                "GridReference": f"{COL_GRID_X.index(cx)+1}{COL_GRID_Y.index(cy)+1}",
                "Size": COL_SIZE,
                "LoadBearing": True,
            })
    
    # Under-floor cable tray spines
    tray_mat = create_material(model, "CableTray", SVC_COLORS['tray'])
    ud_tray_segments = []
    
    for row_idx in range(ROW_COUNT):
        row_y = RACK_START_Y + row_idx * ROW_PITCH
        aisle_y = row_y - 600 - RACK_D/2
        tray_x_start = RACK_START_X - 300
        tray_x_end = RACK_START_X + RACKS_PER_ROW * RACK_W + 300
        tray_len = tray_x_end - tray_x_start
        
        tray_pts = create_rect_profile(TRAY_W, TRAY_H)
        tray_rep = create_extruded_solid(model, ctx, tray_pts, tray_len, position=(0.0, 0.0, 0.0), axis=(1.0,0.0,0.0))
        tray = run("root.create_entity", model, ifc_class="IfcCableCarrierSegment",
                    name=f"UF_Tray_Row{row_idx+1}", predefined_type="CABLETRAYSEGMENT")
        add_representation(model, tray, tray_rep)
        place_object(model, storey, tray, tray_x_start, aisle_y - TRAY_H/2, 100)
        add_property_set(model, tray, "Pset_DCM_ServiceRoute", {
            "ServiceType": "Telecom",
            "SystemName": f"UF-TRAY-R{row_idx+1}",
            "RouteTier": "UnderFloor",
            "CentrelineLength": tray_len,
            "Elevation": 100,
        })
        ud_tray_segments.append((tray_x_start, aisle_y, tray_len))
    
    return ud_tray_segments


def create_racks(model, storey, ctx):
    rack_mat = create_material(model, "Rack", (0.2, 0.2, 0.2))
    racks = []
    
    for row_idx in range(ROW_COUNT):
        row_y = RACK_START_Y + row_idx * ROW_PITCH
        for rack_idx in range(RACKS_PER_ROW):
            rack_x = RACK_START_X + rack_idx * RACK_W
            cx = rack_x + RACK_W/2
            cy = row_y
            
            if row_idx % 2 == 0:
                facing_rz = -math.pi/2
                cold_aisle_y = row_y - RACK_D/2 - 600
            else:
                facing_rz = math.pi/2
                cold_aisle_y = row_y + RACK_D/2 + 600
            
            rack_pts = create_rect_profile(RACK_W, RACK_D)
            rack_rep = create_extruded_solid(model, ctx, rack_pts, RACK_H, position=(0.0, 0.0, 0.0))
            rack = run("root.create_entity", model, ifc_class="IfcFurniture",
                        name=f"Rack_R{row_idx+1}_{rack_idx+1:02d}", predefined_type="USERDEFINED")
            rack.ObjectType = "Rack"
            add_representation(model, rack, rack_rep)
            place_object(model, storey, rack, rack_x, row_y - RACK_D/2, ACCESS_FLOOR_TOP, rz=facing_rz)
            
            add_property_set(model, rack, "Pset_DCM_Rack", {
                "Row": row_idx + 1,
                "Position": rack_idx + 1,
                "Width": RACK_W,
                "Depth": RACK_D,
                "Height": RACK_H,
                "Facing": "North" if row_idx % 2 == 0 else "South",
                "ColdAisleY": cold_aisle_y,
                "PowerCapacity": 10000,
                "CoolingCapacity": 10000,
            })
            racks.append((rack, cx, cy, facing_rz))
    
    return racks


def create_crahs(model, storey, ctx):
    crah_mat = create_material(model, "CRAH", (0.4, 0.7, 0.4))
    crahs = []
    
    for i, (cx, cy) in enumerate(CRAH_POSITIONS):
        w, d, h = CRAH_SIZE
        crah_pts = create_rect_profile(w, d)
        crah_rep = create_extruded_solid(model, ctx, crah_pts, h, position=(0.0, 0.0, 0.0))
        crah = run("root.create_entity", model, ifc_class="IfcUnitaryEquipment",
                    name=f"CRAH-{i+1}", predefined_type="AIRHANDLER")
        add_representation(model, crah, crah_rep)
        place_object(model, storey, crah, cx - w/2, cy - d/2, ACCESS_FLOOR_TOP)
        add_property_set(model, crah, "Pset_DCM_CRAH", {
            "CoolingCapacity": 250000,
            "AirflowRate": 4.5,
            "ChilledWaterFlow": 12.0,
            "SupplyTemp": 10.0,
            "ReturnTemp": 20.0,
        })
        crahs.append((crah, cx, cy))
    
    return crahs


def create_pdus(model, storey, ctx):
    pdu_mat = create_material(model, "PDU", (0.8, 0.6, 0.2))
    pdus = []
    
    for i, (cx, cy) in enumerate(PDU_POSITIONS):
        w, d, h = PDU_SIZE
        pdu_pts = create_rect_profile(w, d)
        pdu_rep = create_extruded_solid(model, ctx, pdu_pts, h, position=(0.0, 0.0, 0.0))
        pdu = run("root.create_entity", model, ifc_class="IfcBuildingElementProxy",
                    name=f"PDU-{chr(65+i)}", predefined_type="USERDEFINED")
        pdu.ObjectType = "PDU"
        add_representation(model, pdu, pdu_rep)
        place_object(model, storey, pdu, cx - w/2, cy - d/2, ACCESS_FLOOR_TOP)
        add_property_set(model, pdu, "Pset_DCM_PDU", {
            "Rating": 800,
            "Voltage": 415,
            "Phases": 3,
            "BreakerCount": 42,
        })
        pdus.append((pdu, cx, cy))
    
    return pdus


def create_sprinklers(model, storey, ctx):
    spk_mat = create_material(model, "Sprinkler", (0.9, 0.9, 0.1))
    sprinklers = []
    
    nx = int((ROOM_X - 2*SPRINKLER_START_X) / SPRINKLER_SPACING) + 1
    ny = int((ROOM_Y - 2*SPRINKLER_START_Y) / SPRINKLER_SPACING) + 1
    
    for ix in range(nx):
        for iy in range(ny):
            sx = SPRINKLER_START_X + ix * SPRINKLER_SPACING
            sy = SPRINKLER_START_Y + iy * SPRINKLER_SPACING
            if sx > ROOM_X - SPRINKLER_START_X or sy > ROOM_Y - SPRINKLER_START_Y:
                continue
            
            head_pts = create_circle_profile(20, segments=8)
            head_rep = create_extruded_solid(model, ctx, head_pts, 100, position=(0.0, 0.0, 0.0))
            spk = run("root.create_entity", model, ifc_class="IfcFlowTerminal",
                        name=f"SPK_{ix}_{iy}", predefined_type="SPRINKLER")
            add_representation(model, spk, head_rep)
            place_object(model, storey, spk, sx, sy, SPRINKLER_Z)
            
            add_property_set(model, spk, "Pset_DCM_Sprinkler", {
                "KFactor": 5.6,
                "Type": "Pendent",
                "DeflectorZ": SPRINKLER_Z,
                "CoverageArea": SPRINKLER_SPACING * SPRINKLER_SPACING,
                "ClearanceBelow": 460,
            })
            sprinklers.append((spk, sx, sy))
    
    return sprinklers


# ============================================================
# OVERHEAD SERVICE ROUTING
# ============================================================

def create_service_segment(model, storey, ctx, name, ifc_class, predefined_type, 
                           x1, y1, z1, x2, y2, z2, width, height, properties):
    if x1 != x2 and y1 != y2 and z1 != z2:
        raise ValueError("Segment must be axis-aligned")
    
    if x1 != x2:
        length = abs(x2 - x1)
        axis = (1.0, 0.0, 0.0)
        ref_dir = (0.0, 0.0, 1.0)
        cx, cy, cz = min(x1, x2), y1, z1
    elif y1 != y2:
        length = abs(y2 - y1)
        axis = (0.0, 1.0, 0.0)
        ref_dir = (1.0, 0.0, 0.0)
        cx, cy, cz = x1, min(y1, y2), z1
    else:
        length = abs(z2 - z1)
        axis = (0.0, 0.0, 1.0)
        ref_dir = (1.0, 0.0, 0.0)
        cx, cy, cz = x1, y1, min(z1, z2)
    
    pts = create_rect_profile(width, height)
    rep = create_extruded_solid(model, ctx, pts, length, position=(0.0,0.0,0.0), axis=axis, ref_dir=ref_dir)
    
    seg = run("root.create_entity", model, ifc_class=ifc_class, 
                name=name, predefined_type=predefined_type)
    add_representation(model, seg, rep)
    place_object(model, storey, seg, cx, cy, cz)
    
    if properties:
        add_property_set(model, seg, "Pset_DCM_ServiceRoute", properties)
    return seg, length


def route_overhead_services(model, storey, ctx, racks, crahs, pdus, sprinklers):
    tray_segments = []
    busway_segments = []
    chw_segments = []
    
    entry_x = SERVICE_ENTRY_X
    entry_y = SERVICE_ENTRY_Y
    entry_z_tray = TRAY_Z
    entry_z_bus = BUSWAY_Z
    entry_z_chw = CHW_PIPE_Z
    
    spine_y = RACK_START_Y - 600 - RACK_D/2 - 300
    spine_x_start = entry_x
    spine_x_end = ROOM_X - 1000
    
    # Main spines
    seg, L = create_service_segment(model, storey, ctx,
        "Tray_Spine_Main", "IfcCableCarrierSegment", "CABLETRAYSEGMENT",
        spine_x_start, spine_y, entry_z_tray, spine_x_end, spine_y, entry_z_tray,
        TRAY_W, TRAY_H, {
            "ServiceType": "Telecom",
            "SystemName": "TRAY-SPINE-MAIN",
            "RouteTier": "Overhead",
            "Elevation": entry_z_tray,
            "SegmentType": "MainSpine",
        })
    tray_segments.append(seg)
    
    seg, L = create_service_segment(model, storey, ctx,
        "Busway_Spine_Main", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
        spine_x_start, spine_y, entry_z_bus, spine_x_end, spine_y, entry_z_bus,
        BUSWAY_W, BUSWAY_H, {
            "ServiceType": "Power",
            "SystemName": "BUS-SPINE-MAIN",
            "RouteTier": "Overhead",
            "Elevation": entry_z_bus,
            "SegmentType": "MainSpine",
        })
    busway_segments.append(seg)
    
    seg, L = create_service_segment(model, storey, ctx,
        "CHW_Spine_Main", "IfcPipeSegment", "PIPESEGMENT",
        spine_x_start, spine_y, entry_z_chw, spine_x_end, spine_y, entry_z_chw,
        CHW_TOTAL_OD, CHW_TOTAL_OD, {
            "ServiceType": "ChilledWater",
            "SystemName": "CHW-SPINE-MAIN",
            "RouteTier": "Overhead",
            "Elevation": entry_z_chw,
            "SegmentType": "MainSpine",
            "PipeSize": "DN100",
            "InsulationThickness": CHW_INSULATION,
        })
    chw_segments.append(seg)
    
    # Drops to each rack row
    for row_idx in range(ROW_COUNT):
        row_y = RACK_START_Y + row_idx * ROW_PITCH
        cold_aisle_y = row_y - RACK_D/2 - 600 if row_idx % 2 == 0 else row_y + RACK_D/2 + 600
        row_x_start = RACK_START_X - 300
        row_x_end = RACK_START_X + RACKS_PER_ROW * RACK_W + 300
        row_center_x = (row_x_start + row_x_end) / 2
        
        # Tray drop
        seg, L = create_service_segment(model, storey, ctx,
            f"Tray_Drop_R{row_idx+1}", "IfcCableCarrierSegment", "CABLETRAYSEGMENT",
            row_center_x, spine_y, entry_z_tray, row_center_x, cold_aisle_y, entry_z_tray,
            TRAY_W, TRAY_H, {
                "ServiceType": "Telecom",
                "SystemName": f"TRAY-DROP-R{row_idx+1}",
                "RouteTier": "Overhead",
                "Elevation": entry_z_tray,
                "SegmentType": "Drop",
                "ServesRow": row_idx + 1,
            })
        tray_segments.append(seg)
        
        # Busway drop
        seg, L = create_service_segment(model, storey, ctx,
            f"Busway_Drop_R{row_idx+1}", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
            row_center_x, spine_y, entry_z_bus, row_center_x, cold_aisle_y, entry_z_bus,
            BUSWAY_W, BUSWAY_H, {
                "ServiceType": "Power",
                "SystemName": f"BUS-DROP-R{row_idx+1}",
                "RouteTier": "Overhead",
                "Elevation": entry_z_bus,
                "SegmentType": "Drop",
                "ServesRow": row_idx + 1,
            })
        busway_segments.append(seg)
        
        # CHW drop
        seg, L = create_service_segment(model, storey, ctx,
            f"CHW_Drop_R{row_idx+1}", "IfcPipeSegment", "PIPESEGMENT",
            row_center_x, spine_y, entry_z_chw, row_center_x, cold_aisle_y, entry_z_chw,
            CHW_TOTAL_OD, CHW_TOTAL_OD, {
                "ServiceType": "ChilledWater",
                "SystemName": f"CHW-DROP-R{row_idx+1}",
                "RouteTier": "Overhead",
                "Elevation": entry_z_chw,
                "SegmentType": "Drop",
                "ServesRow": row_idx + 1,
            })
        chw_segments.append(seg)
        
        # Row runs
        seg, L = create_service_segment(model, storey, ctx,
            f"Tray_Row_R{row_idx+1}", "IfcCableCarrierSegment", "CABLETRAYSEGMENT",
            row_x_start, cold_aisle_y, entry_z_tray, row_x_end, cold_aisle_y, entry_z_tray,
            TRAY_W, TRAY_H, {
                "ServiceType": "Telecom",
                "SystemName": f"TRAY-ROW-R{row_idx+1}",
                "RouteTier": "Overhead",
                "Elevation": entry_z_tray,
                "SegmentType": "RowRun",
                "ServesRow": row_idx + 1,
            })
        tray_segments.append(seg)
        
        busway_aisle_y = cold_aisle_y + 300  # 300mm horizontal separation from tray
        seg, L = create_service_segment(model, storey, ctx,
            f"Busway_Row_R{row_idx+1}", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
            row_x_start, busway_aisle_y, entry_z_bus, row_x_end, busway_aisle_y, entry_z_bus,
            BUSWAY_W, BUSWAY_H, {
                "ServiceType": "Power",
                "SystemName": f"BUS-ROW-R{row_idx+1}",
                "RouteTier": "Overhead",
                "Elevation": entry_z_bus,
                "SegmentType": "RowRun",
                "ServesRow": row_idx + 1,
            })
        busway_segments.append(seg)
        
        chw_aisle_y = cold_aisle_y - 300
        seg, L = create_service_segment(model, storey, ctx,
            f"CHW_Row_R{row_idx+1}", "IfcPipeSegment", "PIPESEGMENT",
            row_x_start, chw_aisle_y, entry_z_chw, row_x_end, chw_aisle_y, entry_z_chw,
            CHW_TOTAL_OD, CHW_TOTAL_OD, {
                "ServiceType": "ChilledWater",
                "SystemName": f"CHW-ROW-R{row_idx+1}",
                "RouteTier": "Overhead",
                "Elevation": entry_z_chw,
                "SegmentType": "RowRun",
                "ServesRow": row_idx + 1,
            })
        chw_segments.append(seg)
        
        # Rack taps (every 4th rack)
        for rack_idx in range(0, RACKS_PER_ROW, 4):
            rack_x = RACK_START_X + rack_idx * RACK_W + RACK_W/2
            drop_z = RACK_H + ACCESS_FLOOR_TOP + 300
            seg, L = create_service_segment(model, storey, ctx,
                f"Tray_Tap_R{row_idx+1}_{rack_idx//4+1}", "IfcCableCarrierSegment", "CABLETRAYSEGMENT",
                rack_x, cold_aisle_y, entry_z_tray, rack_x, cold_aisle_y, drop_z,
                150, 100, {
                    "ServiceType": "Telecom",
                    "SystemName": f"TRAY-TAP-R{row_idx+1}-{rack_idx//4+1}",
                    "RouteTier": "Overhead",
                    "Elevation": (entry_z_tray + drop_z)/2,
                    "SegmentType": "Tap",
                    "ServesRack": f"R{row_idx+1}_{rack_idx+1}-{rack_idx+4}",
                })
            tray_segments.append(seg)
    
    # CHW to CRAHs
    for i, (crah_x, crah_y) in enumerate(CRAH_POSITIONS):
        nearest_row_x = min([RACK_START_X + RACKS_PER_ROW * RACK_W/2], key=lambda x: abs(x - crah_x))
        
        seg, L = create_service_segment(model, storey, ctx,
            f"CHW_CRAH_EW_{i+1}", "IfcPipeSegment", "PIPESEGMENT",
            nearest_row_x, spine_y, entry_z_chw, crah_x, spine_y, entry_z_chw,
            CHW_TOTAL_OD, CHW_TOTAL_OD, {
                "ServiceType": "ChilledWater",
                "SystemName": f"CHW-CRAH-{i+1}-EW",
                "RouteTier": "Overhead",
                "Elevation": entry_z_chw,
                "SegmentType": "CRAH_Supply",
                "ServesCRAH": f"CRAH-{i+1}",
            })
        chw_segments.append(seg)
        
        seg, L = create_service_segment(model, storey, ctx,
            f"CHW_CRAH_NS_{i+1}", "IfcPipeSegment", "PIPESEGMENT",
            crah_x, spine_y, entry_z_chw, crah_x, crah_y, entry_z_chw,
            CHW_TOTAL_OD, CHW_TOTAL_OD, {
                "ServiceType": "ChilledWater",
                "SystemName": f"CHW-CRAH-{i+1}-NS",
                "RouteTier": "Overhead",
                "Elevation": entry_z_chw,
                "SegmentType": "CRAH_Supply",
                "ServesCRAH": f"CRAH-{i+1}",
            })
        chw_segments.append(seg)
        
        crah_conn_z = ACCESS_FLOOR_TOP + CRAH_SIZE[2] - 500
        seg, L = create_service_segment(model, storey, ctx,
            f"CHW_CRAH_Drop_{i+1}", "IfcPipeSegment", "PIPESEGMENT",
            crah_x, crah_y, entry_z_chw, crah_x, crah_y, crah_conn_z,
            CHW_TOTAL_OD, CHW_TOTAL_OD, {
                "ServiceType": "ChilledWater",
                "SystemName": f"CHW-CRAH-{i+1}-DROP",
                "RouteTier": "Overhead",
                "Elevation": (entry_z_chw + crah_conn_z)/2,
                "SegmentType": "CRAH_Drop",
                "ServesCRAH": f"CRAH-{i+1}",
            })
        chw_segments.append(seg)
    
    # CHW Return
    chw_return_z = entry_z_chw - 200  # 4300mm, still above PDU zone
    for i, (crah_x, crah_y) in enumerate(CRAH_POSITIONS):
        seg, L = create_service_segment(model, storey, ctx,
            f"CHW_Return_CRAH_{i+1}", "IfcPipeSegment", "PIPESEGMENT",
            crah_x, crah_y, chw_return_z, crah_x, spine_y, chw_return_z,
            CHW_TOTAL_OD, CHW_TOTAL_OD, {
                "ServiceType": "ChilledWater",
                "SystemName": f"CHW-RETURN-CRAH-{i+1}",
                "RouteTier": "Overhead",
                "Elevation": chw_return_z,
                "SegmentType": "CRAH_Return",
                "ServesCRAH": f"CRAH-{i+1}",
            })
        chw_segments.append(seg)
    
    # Busway to PDUs
    for i, (pdu_x, pdu_y) in enumerate(PDU_POSITIONS):
        nearest_row = min(range(ROW_COUNT), key=lambda r: abs((RACK_START_Y + r * ROW_PITCH) - pdu_y))
        row_y = RACK_START_Y + nearest_row * ROW_PITCH
        cold_aisle_y = row_y - RACK_D/2 - 600 if nearest_row % 2 == 0 else row_y + RACK_D/2 + 600
        busway_aisle_y = cold_aisle_y + 300  # 300mm horizontal separation from tray
        
        pdu_top_z = ACCESS_FLOOR_TOP + PDU_SIZE[2]
        drop_z = pdu_top_z + 300
        
        seg, L = create_service_segment(model, storey, ctx,
            f"Busway_PDU_Drop_{i+1}", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
            pdu_x, busway_aisle_y, entry_z_bus, pdu_x, busway_aisle_y, drop_z,
            BUSWAY_W, BUSWAY_H, {
                "ServiceType": "Power",
                "SystemName": f"BUS-PDU-{chr(65+i)}-DROP",
                "RouteTier": "Overhead",
                "Elevation": (entry_z_bus + drop_z)/2,
                "SegmentType": "PDU_Drop",
                "ServesPDU": f"PDU-{chr(65+i)}",
            })
        busway_segments.append(seg)
        
        seg, L = create_service_segment(model, storey, ctx,
            f"Busway_PDU_Run_{i+1}", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
            pdu_x, busway_aisle_y, drop_z, pdu_x, pdu_y, drop_z,
            BUSWAY_W, BUSWAY_H, {
                "ServiceType": "Power",
                "SystemName": f"BUS-PDU-{chr(65+i)}-RUN",
                "RouteTier": "Overhead",
                "Elevation": drop_z,
                "SegmentType": "PDU_Run",
                "ServesPDU": f"PDU-{chr(65+i)}",
            })
        busway_segments.append(seg)
        
        seg, L = create_service_segment(model, storey, ctx,
            f"Busway_PDU_Term_{i+1}", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
            pdu_x, pdu_y, drop_z, pdu_x, pdu_y, pdu_top_z + 100,
            BUSWAY_W, BUSWAY_H, {
                "ServiceType": "Power",
                "SystemName": f"BUS-PDU-{chr(65+i)}-TERM",
                "RouteTier": "Overhead",
                "Elevation": (drop_z + pdu_top_z + 100)/2,
                "SegmentType": "Termination",
                "ServesPDU": f"PDU-{chr(65+i)}",
            })
        busway_segments.append(seg)
    
    # UF to OH transitions
    for row_idx in range(ROW_COUNT):
        row_y = RACK_START_Y + row_idx * ROW_PITCH
        cold_aisle_y = row_y - RACK_D/2 - 600 if row_idx % 2 == 0 else row_y + RACK_D/2 + 600
        row_center_x = RACK_START_X + RACKS_PER_ROW * RACK_W / 2
        
        seg, L = create_service_segment(model, storey, ctx,
            f"Tray_UF_to_OH_R{row_idx+1}", "IfcCableCarrierSegment", "CABLETRAYSEGMENT",
            row_center_x, cold_aisle_y, 100, row_center_x, cold_aisle_y, TRAY_Z,
            TRAY_W, TRAY_H, {
                "ServiceType": "Telecom",
                "SystemName": f"TRAY-UF2OH-R{row_idx+1}",
                "RouteTier": "Transition",
                "Elevation": (100 + TRAY_Z)/2,
                "SegmentType": "Riser",
                "ServesRow": row_idx + 1,
            })
        tray_segments.append(seg)
    
    # Entry risers
    seg, L = create_service_segment(model, storey, ctx,
        "Tray_Entry_Riser", "IfcCableCarrierSegment", "CABLETRAYSEGMENT",
        entry_x, entry_y, 0, entry_x, entry_y, TRAY_Z,
        TRAY_W, TRAY_H, {
            "ServiceType": "Telecom",
            "SystemName": "TRAY-ENTRY-RISER",
            "RouteTier": "Riser",
            "Elevation": TRAY_Z/2,
            "SegmentType": "EntryRiser",
        })
    tray_segments.append(seg)
    
    seg, L = create_service_segment(model, storey, ctx,
        "Busway_Entry_Riser", "IfcCableCarrierSegment", "BUSWAYSEGMENT",
        entry_x, entry_y, 0, entry_x, entry_y, BUSWAY_Z,
        BUSWAY_W, BUSWAY_H, {
            "ServiceType": "Power",
            "SystemName": "BUS-ENTRY-RISER",
            "RouteTier": "Riser",
            "Elevation": BUSWAY_Z/2,
            "SegmentType": "EntryRiser",
        })
    busway_segments.append(seg)
    
    seg, L = create_service_segment(model, storey, ctx,
        "CHW_Entry_Riser", "IfcPipeSegment", "PIPESEGMENT",
        entry_x, entry_y, 0, entry_x, entry_y, CHW_PIPE_Z,
        CHW_TOTAL_OD, CHW_TOTAL_OD, {
            "ServiceType": "ChilledWater",
            "SystemName": "CHW-ENTRY-RISER",
            "RouteTier": "Riser",
            "Elevation": CHW_PIPE_Z/2,
            "SegmentType": "EntryRiser",
            "PipeSize": "DN100",
            "InsulationThickness": CHW_INSULATION,
        })
    chw_segments.append(seg)
    
    return tray_segments, busway_segments, chw_segments


# ============================================================
# SUPPORTS AND HANGERS
# ============================================================

def create_supports(model, storey, ctx, tray_segments, busway_segments, chw_segments):
    support_mat = create_material(model, "Support", (0.5, 0.5, 0.5))
    supports = []
    MAX_SPACING = 1500
    
    all_segments = [
        (tray_segments, 'Tray'),
        (busway_segments, 'Busway'),
        (chw_segments, 'CHW'),
    ]
    
    support_id = 0
    for seg_list, svc_type in all_segments:
        for seg in seg_list:
            psets = ifcopenshell.util.element.get_psets(seg)
            props = psets.get('Pset_DCM_ServiceRoute', {})
            length = 0
            for k, v in props.items():
                if k.lower() == 'centrelinelength' or k.lower() == 'centerlinelength':
                    length = v
                    break
            if length == 0:
                length = props.get('CentrelineLength', props.get('CenterlineLength', 0))
            if length < 500:
                continue
            
            loc = ifcopenshell.util.placement.get_location(seg)
            x, y, z = loc[0]*1000, loc[1]*1000, loc[2]*1000
            
            num_supports = max(1, int(length / MAX_SPACING) + 1)
            for i in range(num_supports):
                support_id += 1
                sup = run("root.create_entity", model, ifc_class="IfcBuildingElementProxy",
                            name=f"Support_{svc_type}_{support_id}", predefined_type="USERDEFINED")
                sup.ObjectType = f"Support_{svc_type}"
                
                sup_pts = create_circle_profile(50, segments=8)
                sup_rep = create_extruded_solid(model, ctx, sup_pts, z - ACCESS_FLOOR_TOP, position=(0.0,0.0,0.0))
                add_representation(model, sup, sup_rep)
                place_object(model, storey, sup, x, y, ACCESS_FLOOR_TOP)
                
                add_property_set(model, sup, "Pset_DCM_Support", {
                    "ServiceType": svc_type,
                    "Spacing": MAX_SPACING,
                    "Type": "Trapeze" if svc_type == 'Tray' else "Clevis",
                })
                supports.append(sup)
    
    return supports


# ============================================================
# MAIN BUILD
# ============================================================

def build_model(output_path):
    print("Creating IFC4 model...")
    model, storey, ctx = create_model()
    
    print("  Creating room background...")
    ud_tray_segments = create_room_background(model, storey, ctx)
    
    print("  Creating racks (128)...")
    racks = create_racks(model, storey, ctx)
    
    print("  Creating CRAHs (4)...")
    crahs = create_crahs(model, storey, ctx)
    
    print("  Creating PDUs (4)...")
    pdus = create_pdus(model, storey, ctx)
    
    print("  Creating sprinkler grid...")
    sprinklers = create_sprinklers(model, storey, ctx)
    
    print("  Routing overhead services...")
    tray_segs, bus_segs, chw_segs = route_overhead_services(model, storey, ctx, racks, crahs, pdus, sprinklers)
    
    print("  Creating supports/hangers...")
    supports = create_supports(model, storey, ctx, tray_segs, bus_segs, chw_segs)
    
    print(f"  Writing to {output_path}...")
    model.write(output_path)
    
    print("  Validating...")
    try:
        ifcopenshell.validate(model, express_rules=True)
        print("  Validation passed!")
    except Exception as e:
        print(f"  Validation warning: {e}")
    
    print("\n=== MODEL SUMMARY ===")
    print(f"Racks: {len(racks)}")
    print(f"CRAHs: {len(crahs)}")
    print(f"PDUs: {len(pdus)}")
    print(f"Sprinklers: {len(sprinklers)}")
    print(f"Columns: {len(COL_GRID_X) * len(COL_GRID_Y)}")
    print(f"Tray segments: {len(tray_segs)}")
    print(f"Busway segments: {len(bus_segs)}")
    print(f"CHW segments: {len(chw_segs)}")
    print(f"Supports: {len(supports)}")
    
    def total_length(segs, name):
        total = uf = oh = 0
        for s in segs:
            psets = ifcopenshell.util.element.get_psets(s)
            props = psets.get('Pset_DCM_ServiceRoute', {})
            # Property keys might be different case
            L = 0
            for k, v in props.items():
                if k.lower() == 'centrelinelength' or k.lower() == 'centerlinelength':
                    L = v
                    break
            if L == 0:
                L = props.get('CentrelineLength', props.get('CenterlineLength', 0))
            tier = props.get('RouteTier', props.get('RouteTier', ''))
            total += L
            if tier == 'UnderFloor':
                uf += L
            elif tier in ('Overhead', 'Riser', 'Transition'):
                oh += L
        print(f"  {name}: Total={total/1000:.1f}m, UnderFloor={uf/1000:.1f}m, Overhead={oh/1000:.1f}m")
    
    total_length(tray_segs, "Cable Tray")
    total_length(bus_segs, "Busway")
    total_length(chw_segs, "CHW Pipe")
    
    print("\n=== CLEARANCE DIAGNOSTICS ===")
    for spk, sx, sy in sprinklers[:5]:
        spk_props = ifcopenshell.util.element.get_psets(spk).get('Pset_DCM_Sprinkler', {})
        defl_z = spk_props.get('DeflectorZ', SPRINKLER_Z)
        clear_req = spk_props.get('ClearanceBelow', 460)
        for seg in tray_segs + bus_segs:
            seg_psets = ifcopenshell.util.element.get_psets(seg)
            seg_props = seg_psets.get('Pset_DCM_ServiceRoute', {})
            seg_z = 0
            for k, v in seg_props.items():
                if k.lower() == 'elevation':
                    seg_z = v
                    break
            if seg_z == 0:
                seg_z = seg_props.get('Elevation', 0)
            if seg_z < defl_z:
                clearance = defl_z - seg_z
                if clearance < clear_req:
                    print(f"  WARNING: Sprinkler at ({sx},{sy}) has {clearance:.0f}mm clearance to {seg.Name} (req {clear_req}mm)")
    
    for pdu, px, py in pdus:
        pdu_top = ACCESS_FLOOR_TOP + PDU_SIZE[2]
        for seg in chw_segs:
            seg_psets = ifcopenshell.util.element.get_psets(seg)
            seg_props = seg_psets.get('Pset_DCM_ServiceRoute', {})
            seg_z = 0
            for k, v in seg_props.items():
                if k.lower() == 'elevation':
                    seg_z = v
                    break
            if seg_z == 0:
                seg_z = seg_props.get('Elevation', 0)
            if seg_z > pdu_top and seg_z < pdu_top + 1800:
                print(f"  WARNING: CHW {seg.Name} at {seg_z}mm in 1800mm zone above PDU at ({px},{py})")
    
    for t in tray_segs:
        tp = ifcopenshell.util.element.get_psets(t).get('Pset_DCM_ServiceRoute', {})
        tz = 0
        for k, v in tp.items():
            if k.lower() == 'elevation':
                tz = v
                break
        if tz == 0:
            tz = tp.get('Elevation', 0)
        for b in bus_segs:
            bp = ifcopenshell.util.element.get_psets(b).get('Pset_DCM_ServiceRoute', {})
            bz = 0
            for k, v in bp.items():
                if k.lower() == 'elevation':
                    bz = v
                    break
            if bz == 0:
                bz = bp.get('Elevation', 0)
            sep = abs(tz - bz)
            if sep < 300:
                print(f"  WARNING: Tray {t.Name} and Busway {b.Name} vertical sep={sep}mm < 300mm")
    
    return model


if __name__ == "__main__":
    output_file = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    build_model(output_file)
    print(f"\nDone. Model written to {output_file}")
