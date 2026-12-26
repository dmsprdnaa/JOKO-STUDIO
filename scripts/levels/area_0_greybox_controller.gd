extends Node3D
## Area 0 Crash Site Greybox Controller v2:
## - Expanded ~48x52m crash site + ~21m winding north forest trail + procedural outer vista
## - Organic invisible perimeter borders + natural cues + cooldown edge-push feedback
## - After-crash injury vignette & limp speed cured only by using Medkit ([2] / [Q])
## - Quick-Slot bar ([1] Revolver+Ammo, [2]/[Q] Medkit, [3] Note)
## - Crouch + procedural tween animations for Looting (~0.7s) & Medkit (~2.0s, roll-cancelable)

const PLAYER_SCENE: PackedScene = preload("res://entities/player/Player16.tscn")
const JUNGLE_TREE_A_SCENE: PackedScene = preload("res://assets/models/env_tropical_jungle/jungle_tree_tall_a.glb")
const JUNGLE_TREE_B_SCENE: PackedScene = preload("res://assets/models/env_tropical_jungle/jungle_tree_tall_b.glb")
const JUNGLE_PALM_SCENE: PackedScene = preload("res://assets/models/env_tropical_jungle/jungle_tree_palm_canopy.glb")
const JUNGLE_BUSH_SCENE: PackedScene = preload("res://assets/models/env_tropical_jungle/jungle_broadleaf_bush.glb")
const JUNGLE_FERN_SCENE: PackedScene = preload("res://assets/models/env_tropical_jungle/jungle_fern_cluster.glb")

enum ItemKind { MEDKIT, WEAPON_REVOLVER, AMMO, NOTE_MANIFEST }
enum ActionState { NONE, LOOTING, USING_MEDKIT }

const LOOT_DURATION: float = 0.70
const MEDKIT_DURATION: float = 2.00
const INJURED_SPEED_MULT: float = 0.78
const EDGE_PUSH_COOLDOWN: float = 3.8

@onready var player_spawn: Marker3D = $Zona0A_BadanPesawat/PlayerSpawn
@onready var outer_vista_root: Node3D = $OuterVistaTrees
@onready var organic_borders: StaticBody3D = $OrganicBorders
@onready var zone_labels_root: Node3D = $ZoneLabels
@onready var center_fire_light: OmniLight3D = $ZonaTengah_PuingApi/CenterFireLight
@onready var cockpit_beacon_light: OmniLight3D = $Zona0B_Kokpit/CockpitBeaconLight
@onready var cabin_jump_light_south: OmniLight3D = $Zona0A_BadanPesawat/CabinJumpLight_South
@onready var cabin_jump_light_north: OmniLight3D = $Zona0A_BadanPesawat/CabinJumpLight_North
@onready var cable_spark_light: OmniLight3D = $Zona0A_BadanPesawat/CableSparkLight
@onready var cable_spark_particles: GPUParticles3D = $Zona0A_BadanPesawat/MedkitCableSparkParticles
@onready var teaser_point: Marker3D = $Zona0D_TransisiUtara/TeaserSpineBrutePoint
@onready var teaser_trigger: Area3D = $Zona0D_TransisiUtara/TeaserTrigger
@onready var exit_trigger: Area3D = $Zona0D_TransisiUtara/ExitToArea1Trigger

@onready var injury_vignette: ColorRect = $DebugHUD/InjuryVignette
@onready var crosshair_hud: Control = $DebugHUD/CrosshairHUD
@onready var checklist_label: Label = $DebugHUD/ChecklistPanel/Margin/VBox/ChecklistLabel
@onready var status_label: Label = $DebugHUD/ChecklistPanel/Margin/VBox/StatusLabel
@onready var action_bar_panel: PanelContainer = $DebugHUD/ActionBarPanel
@onready var action_label: Label = $DebugHUD/ActionBarPanel/Margin/VBox/ActionLabel
@onready var action_progress: ProgressBar = $DebugHUD/ActionBarPanel/Margin/VBox/ActionProgress
@onready var interact_prompt: Label = $DebugHUD/InteractPrompt
@onready var slot1_panel: PanelContainer = $DebugHUD/QuickSlotBar/Slot1
@onready var slot1_label: Label = $DebugHUD/QuickSlotBar/Slot1/Margin/Label
@onready var slot2_panel: PanelContainer = $DebugHUD/QuickSlotBar/Slot2
@onready var slot2_label: Label = $DebugHUD/QuickSlotBar/Slot2/Margin/Label
@onready var slot3_panel: PanelContainer = $DebugHUD/QuickSlotBar/Slot3
@onready var slot3_label: Label = $DebugHUD/QuickSlotBar/Slot3/Margin/Label
@onready var note_lore_panel: PanelContainer = $DebugHUD/NoteLorePanel
@onready var toast_panel: PanelContainer = $DebugHUD/ToastPanel
@onready var toast_label: Label = $DebugHUD/ToastPanel/Margin/ToastLabel

var player: CharacterBody3D
var _t: float = 0.0
var _toast_timer: float = 0.0
var _teaser_fired: bool = false
var _labels_visible: bool = true

var _is_injured: bool = true
var _base_move_speed: float = 6.2
var _base_crouch_mult: float = 0.50
var _injury_intensity: float = 0.72
var _startup_blackout: float = 0.88

var _action_state: int = ActionState.NONE
var _action_timer: float = 0.0
var _action_duration: float = 0.0
var _pending_loot_area: Area3D = null

var _edge_push_accum: float = 0.0
var _edge_toast_cd: float = 0.0

var _counts := {
	"medkit": 0,
	"revolver": 0,
	"ammo": 0,
	"note": 0,
}
var _medkit_bag_count: int = 0
var _ammo_looted_total: int = 0

var _pickups: Dictionary = {}
var _overlapping_pickups: Array[Area3D] = []


func _ready() -> void:
	_setup_environment_mesh_colliders()
	_populate_outer_vista_trees()
	_spawn_player()
	_register_pickups()
	_connect_triggers()
	_play_startup_crash_blink()
	_refresh_checklist_hud()
	_refresh_quick_slots()
	_refresh_interact_prompt()
	toast_panel.visible = false
	note_lore_panel.visible = false
	action_bar_panel.visible = false
	if AudioManager and AudioManager.has_method("play_ambience"):
		AudioManager.play_ambience(2, 0.0)
	_show_toast("Terluka setelah benturan — Ambil Medkit [E], lalu tekan [2]/[Q] untuk mengobati", 5.0)


func _setup_environment_mesh_colliders() -> void:
	# 1. CrashSkidTrail terrain mud mounds (exact walkable trimesh so feet track the 0.42m dirt ridges)
	var skid := get_node_or_null("TerrainAndTrail/CrashSkidTrail")
	if is_instance_valid(skid):
		_attach_mesh_trimesh_colliders(skid, false, -1.0)

	# 2. C-130 Hero Wrecks & all CrashScatterProps (CargoPallets, ParachutePacks, WreckDebris)
	for np in [
		"Zona0A_BadanPesawat/C130FuselageCargo",
		"ZonaTengah_PuingApi/C130TurbopropEngineDebris",
		"Zona0B_Kokpit/C130CockpitNose",
		"Zona0C_SayapKargo/C130WingHighBroken",
	]:
		var wreck := get_node_or_null(np)
		if is_instance_valid(wreck):
			_attach_mesh_trimesh_colliders(wreck, false, -1.0)

	var scatter := get_node_or_null("CrashScatterProps")
	if is_instance_valid(scatter):
		for ch in scatter.get_children():
			if ch is Area3D:
				continue
			_attach_mesh_trimesh_colliders(ch, false, -1.0)

	# 3. Jungle obstacles inside & flanking the playable area / trail (skip non-solid leaf cards)
	var env_jungle := get_node_or_null("EnvironmentJungle")
	if is_instance_valid(env_jungle):
		for ch in env_jungle.get_children():
			if ch.name.begins_with("TrailTree_"):
				_attach_mesh_trimesh_colliders(ch, true, 3.5)
			elif ch.name.begins_with("FallenLog_"):
				_attach_mesh_trimesh_colliders(ch, true, -1.0)
			else:
				_attach_mesh_trimesh_colliders(ch, false, -1.0)


func _attach_mesh_trimesh_colliders(root_node: Node, solid_bark_only: bool, max_y_cutoff: float) -> void:
	for mi in _collect_mesh_instances(root_node):
		if not solid_bark_only and max_y_cutoff < 0.0:
			mi.create_trimesh_collision()
			for ch in mi.get_children():
				if ch is StaticBody3D:
					(ch as StaticBody3D).collision_layer = 1
					(ch as StaticBody3D).collision_mask = 0
		else:
			var mesh_res := mi.mesh
			if mesh_res == null:
				continue
			var faces := PackedVector3Array()
			for s in range(mesh_res.get_surface_count()):
				var mat := mesh_res.surface_get_material(s)
				var mat_name := mat.resource_name if mat != null else ""
				if solid_bark_only and mat_name.contains("Leaf"):
					continue
				var arrays := mesh_res.surface_get_arrays(s)
				if arrays.is_empty():
					continue
				var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
				var tri_count := (idx.size() / 3) if idx.size() > 0 else (verts.size() / 3)
				for t in range(tri_count):
					var va := verts[idx[t * 3]] if idx.size() > 0 else verts[t * 3]
					var vb := verts[idx[t * 3 + 1]] if idx.size() > 0 else verts[t * 3 + 1]
					var vc := verts[idx[t * 3 + 2]] if idx.size() > 0 else verts[t * 3 + 2]
					if max_y_cutoff > 0.0 and minf(va.y, minf(vb.y, vc.y)) > max_y_cutoff:
						continue
					faces.append(va)
					faces.append(vb)
					faces.append(vc)
			if faces.is_empty():
				continue
			var shape := ConcavePolygonShape3D.new()
			shape.set_faces(faces)
			var sb := StaticBody3D.new()
			sb.name = mi.name + "_TrunkCol"
			sb.collision_layer = 1
			sb.collision_mask = 0
			var cs := CollisionShape3D.new()
			cs.shape = shape
			sb.add_child(cs)
			mi.add_child(sb)


func _collect_mesh_instances(n: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if n is MeshInstance3D:
		out.append(n as MeshInstance3D)
	for ch in n.get_children():
		out.append_array(_collect_mesh_instances(ch))
	return out


func _extract_glb_mesh(scene: PackedScene) -> Mesh:
	if scene == null:
		return null
	var inst := scene.instantiate()
	var mi := inst.find_child("*", true, false) as MeshInstance3D
	if mi == null and inst is MeshInstance3D:
		mi = inst as MeshInstance3D
	var mesh_res: Mesh = mi.mesh if is_instance_valid(mi) else null
	inst.free()
	return mesh_res


func _add_multimesh_batch(batch_name: String, mesh_res: Mesh, transforms: Array[Transform3D]) -> void:
	if mesh_res == null or transforms.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh_res
	mm.instance_count = transforms.size()
	for i in range(transforms.size()):
		mm.set_instance_transform(i, transforms[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = batch_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	outer_vista_root.add_child(mmi)


func _populate_outer_vista_trees() -> void:
	if outer_vista_root == null:
		return
	var rng := RandomNumberGenerator.new()
	rng.seed = 20261227

	var xfs_tree_a: Array[Transform3D] = []
	var xfs_tree_b: Array[Transform3D] = []
	var xfs_palm: Array[Transform3D] = []
	var xfs_bush: Array[Transform3D] = []
	var xfs_fern: Array[Transform3D] = []

	# 1. Dense 3-layer Outer Vista Forest (25-44m outside West, North & East borders — zero horizon gap!)
	var ring_spots: Array[Vector2] = [
		# Perimeter Layer 1 (hugging outside OrganicBorders)
		Vector2(-25.8, 17.5), Vector2(-26.5, 9.5), Vector2(-26.2, 1.5), Vector2(-25.8, -6.5), Vector2(-23.8, -14.5),
		Vector2(-18.5, -20.5), Vector2(-12.5, -21.5), Vector2(-7.8, -22.2),
		Vector2(25.8, 17.5), Vector2(26.5, 9.5), Vector2(26.2, 1.5), Vector2(25.8, -6.5), Vector2(23.8, -14.5),
		Vector2(18.5, -20.5), Vector2(12.5, -21.5), Vector2(6.8, -22.2),
		# Trail outer flanks (behind inner TrailTrees)
		Vector2(-9.2, -26.5), Vector2(-9.8, -33.5), Vector2(-8.6, -40.5),
		Vector2(6.2, -26.5), Vector2(7.0, -33.5), Vector2(7.2, -40.5),
		Vector2(-3.2, -47.2), Vector2(1.4, -47.8), Vector2(5.6, -46.8),
	]
	for sp in ring_spots:
		var sc := rng.randf_range(0.90, 1.18)
		var xf := Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc, sc)), Vector3(sp.x, 0.0, sp.y))
		var pick := rng.randi_range(0, 2)
		if pick == 0:
			xfs_tree_a.append(xf)
		elif pick == 1:
			xfs_tree_b.append(xf)
		else:
			xfs_palm.append(xf)

	# Layers 2 & 3 dense deep jungle filling out to +/- 56m West/East and -72m North
	for i in range(96):
		var px := rng.randf_range(-56.0, 56.0)
		var pz := rng.randf_range(-72.0, 24.0)
		if pz >= -23.0 and pz <= 27.5 and absf(px) <= 26.8:
			continue
		if pz < -22.0 and pz >= -47.5 and absf(px - (-0.8)) <= 6.2:
			continue
		# Keep South camera view corridor completely clear of tall trees
		if pz > 18.5 and absf(px) <= 26.0:
			continue
		var sc := rng.randf_range(0.86, 1.22)
		var xf := Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc, sc)), Vector3(px, 0.0, pz))
		var roll := rng.randf()
		if roll < 0.38:
			xfs_tree_a.append(xf)
		elif roll < 0.74:
			xfs_tree_b.append(xf)
		else:
			xfs_palm.append(xf)

	# 2. Dense Broadleaf Bushes lining organic borders & trail shoulders (impassable jungle wall cue)
	var bush_spots: Array[Vector2] = [
		Vector2(-24.0, 16.5), Vector2(-25.2, 10.5), Vector2(-25.4, 3.5), Vector2(-25.0, -3.5), Vector2(-23.2, -10.5),
		Vector2(-20.2, -16.8), Vector2(-14.5, -19.8), Vector2(-9.5, -20.8),
		Vector2(24.0, 16.5), Vector2(25.2, 10.5), Vector2(25.4, 3.5), Vector2(25.0, -3.5), Vector2(23.2, -10.5),
		Vector2(20.2, -16.8), Vector2(14.5, -19.8), Vector2(9.2, -20.8),
		Vector2(-5.4, -24.2), Vector2(-5.8, -29.2), Vector2(-5.6, -34.2), Vector2(-5.2, -40.5),
		Vector2(2.6, -24.2), Vector2(3.0, -29.2), Vector2(3.4, -34.2), Vector2(3.6, -40.5),
		Vector2(-18.6, 24.4), Vector2(18.6, 24.4), Vector2(-23.2, 20.5), Vector2(23.2, 20.5),
	]
	var perim_col_body := StaticBody3D.new()
	perim_col_body.name = "OuterPerimeterColliders"
	perim_col_body.collision_layer = 1
	perim_col_body.collision_mask = 0
	outer_vista_root.add_child(perim_col_body)
	var bush_col_shape := SphereShape3D.new()
	bush_col_shape.radius = 1.05
	var tree_col_shape := CylinderShape3D.new()
	tree_col_shape.radius = 0.85
	tree_col_shape.height = 3.6
	for sp in ring_spots:
		var tcol := CollisionShape3D.new()
		tcol.shape = tree_col_shape
		tcol.position = Vector3(sp.x, 1.8, sp.y)
		perim_col_body.add_child(tcol)
	for bp in bush_spots:
		var sc := rng.randf_range(0.88, 1.22)
		xfs_bush.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc, sc)), Vector3(bp.x, 0.0, bp.y)))
		var bcol := CollisionShape3D.new()
		bcol.shape = bush_col_shape
		bcol.position = Vector3(bp.x, 0.65, bp.y)
		perim_col_body.add_child(bcol)
	for i in range(40):
		var px := rng.randf_range(-38.0, 38.0)
		var pz := rng.randf_range(-56.0, 18.0)
		if pz >= -22.0 and pz <= 27.0 and absf(px) <= 23.5:
			continue
		if pz < -21.0 and pz >= -46.0 and absf(px - (-0.8)) <= 4.8:
			continue
		var sc := rng.randf_range(0.90, 1.28)
		xfs_bush.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc, sc)), Vector3(px, 0.0, pz)))

	# 3. Ferns scattered around tree bases, rocks, logs, wreck edges & south flanks (< 0.7m high!)
	var fern_spots: Array[Vector2] = [
		Vector2(-8.2, 12.2), Vector2(-9.2, 14.0), Vector2(8.6, 12.0), Vector2(7.8, 14.2),
		Vector2(-9.0, 7.6), Vector2(-7.4, 9.4), Vector2(-6.2, 3.8), Vector2(7.8, -4.4),
		Vector2(8.8, -9.8), Vector2(-10.2, -10.8), Vector2(-11.2, -14.0), Vector2(9.4, -14.2),
		Vector2(-18.2, -9.6), Vector2(18.2, -9.4), Vector2(-5.2, -14.0), Vector2(-15.5, 4.5),
		Vector2(-16.2, -5.8), Vector2(16.2, 2.8), Vector2(11.2, -3.5), Vector2(-3.8, -22.2),
		Vector2(2.8, -22.2), Vector2(-4.4, -27.2), Vector2(2.0, -28.0), Vector2(-4.2, -33.8),
		Vector2(2.2, -34.2), Vector2(-4.0, -39.5), Vector2(2.4, -39.5), Vector2(-7.8, 25.2),
		Vector2(7.8, 25.2), Vector2(-13.5, 24.0), Vector2(13.5, 24.0),
	]
	for fp in fern_spots:
		var sc := rng.randf_range(0.85, 1.20)
		xfs_fern.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc, sc)), Vector3(fp.x, 0.0, fp.y)))
	for i in range(60):
		var px := rng.randf_range(-28.0, 28.0)
		var pz := rng.randf_range(-46.0, 26.5)
		if absf(px) <= 6.5 and pz >= 11.0 and pz <= 26.0:
			continue
		if absf(px) <= 3.6 and pz >= -19.0 and pz <= 11.5:
			continue
		if pz < -20.0 and absf(px - (-0.8)) <= 2.4:
			continue
		if absf(px - 14.2) <= 4.5 and absf(pz - (-0.5)) <= 3.2:
			continue
		if absf(px - (-14.8)) <= 4.8 and absf(pz - (-0.8)) <= 3.2:
			continue
		var near_key_spot := false
		for keep_clear in [
			Vector2(0.0, 18.8),
			Vector2(-4.25, 10.45),
			Vector2(3.75, 11.2),
			Vector2(5.25, 11.35),
			Vector2(9.8, 1.5),
			Vector2(-9.4, -3.2),
		]:
			if Vector2(px, pz).distance_to(keep_clear) < 2.2:
				near_key_spot = true
				break
		if near_key_spot:
			continue
		var sc := rng.randf_range(0.75, 1.15)
		xfs_fern.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc, sc)), Vector3(px, 0.0, pz)))

	_add_multimesh_batch("MM_OuterTreeTallA", _extract_glb_mesh(JUNGLE_TREE_A_SCENE), xfs_tree_a)
	_add_multimesh_batch("MM_OuterTreeTallB", _extract_glb_mesh(JUNGLE_TREE_B_SCENE), xfs_tree_b)
	_add_multimesh_batch("MM_OuterPalmCanopy", _extract_glb_mesh(JUNGLE_PALM_SCENE), xfs_palm)
	_add_multimesh_batch("MM_OuterBroadleafBush", _extract_glb_mesh(JUNGLE_BUSH_SCENE), xfs_bush)
	_add_multimesh_batch("MM_OuterFernCluster", _extract_glb_mesh(JUNGLE_FERN_SCENE), xfs_fern)


func _spawn_player() -> void:
	if player_spawn == null:
		push_error("Area0Greybox: PlayerSpawn Marker3D missing.")
		return
	player = PLAYER_SCENE.instantiate() as CharacterBody3D
	player.name = "Player16"
	add_child(player)
	_base_move_speed = float(player.get("move_speed"))
	_base_crouch_mult = float(player.get("crouch_speed_mult"))

	if player.has_method("set_atmosphere_mood"):
		player.set_atmosphere_mood(2, true)
	if player.has_method("set_night_fill_active"):
		player.set_night_fill_active(true)
	if player.has_method("reset_for_gameplay"):
		player.reset_for_gameplay()

	# After-crash injured start: lower HP + ~78% walk speed until healed via Medkit
	var hc := player.get_node_or_null("HealthComponent")
	if is_instance_valid(hc) and hc.has_method("take_damage"):
		hc.take_damage(35)
	else:
		player.set("hp", 65)
	player.set("move_speed", _base_move_speed * INJURED_SPEED_MULT)
	player.global_position = player_spawn.global_position
	var fl := player.find_child("*Flashlight*", true, false) as SpotLight3D
	if fl == null:
		for ch in player.find_children("*", "SpotLight3D", true, false):
			fl = ch as SpotLight3D
			break
	if is_instance_valid(fl):
		fl.shadow_enabled = true

	var cam_rig: Node = player.get("camera_rig")
	if is_instance_valid(cam_rig):
		if cam_rig.has_method("set_orbit_enabled"):
			cam_rig.set_orbit_enabled(true)
		# Disable CameraRig Q/E yaw so [Q] Medkit and [E] Loot never spin camera while keeping RMB orbit + follow active
		cam_rig.set("yaw_speed", 0.0)
		if cam_rig.has_method("snap_to_target"):
			cam_rig.snap_to_target()
		var cam: Camera3D = cam_rig.get("camera") as Camera3D
		if is_instance_valid(cam):
			cam.make_current()
			_tune_camera_dof(cam)
	call_deferred("_orient_player_north_after_spawn")
	_sync_crosshair_mode()


func _tune_camera_dof(cam: Camera3D) -> void:
	var attrs := cam.attributes as CameraAttributesPractical
	if attrs == null:
		return
	# Keep v3 bark, mud & foliage textures razor crisp in Forward+ (rely on height/volumetric mist instead of DoF blur)
	attrs.dof_blur_far_enabled = false
	attrs.dof_blur_amount = 0.0


func _orient_player_north_after_spawn() -> void:
	if not is_instance_valid(player):
		return
	player.global_position = player_spawn.global_position
	player.set("_aim_dir_xz", Vector2.UP)
	player.set("_body_facing_xz", Vector2.UP)
	player.set("_aim_world_point", player.global_position + Vector3(0.0, 0.85, -4.0))
	var cam_rig: Node = player.get("camera_rig")
	if is_instance_valid(cam_rig):
		if cam_rig.has_method("set_aim_hint"):
			cam_rig.set_aim_hint(Vector2.UP)
		if cam_rig.has_method("snap_to_target"):
			cam_rig.snap_to_target()
		var cam: Camera3D = cam_rig.get("camera") as Camera3D
		if is_instance_valid(cam):
			_tune_camera_dof(cam)
	if player.has_method("_update_procedural_anim"):
		player.call("_update_procedural_anim", 0.016)


func _play_startup_crash_blink() -> void:
	_startup_blackout = 0.90
	var tw := create_tween()
	tw.tween_property(self, "_startup_blackout", 0.10, 0.45)
	tw.tween_property(self, "_startup_blackout", 0.52, 0.18)
	tw.tween_property(self, "_startup_blackout", 0.0, 0.75)


func _sync_crosshair_mode() -> void:
	var desktop_active := not OS.has_feature("mobile")
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN if desktop_active else Input.MOUSE_MODE_VISIBLE
	if is_instance_valid(crosshair_hud) and crosshair_hud.has_method("set_crosshair_active"):
		crosshair_hud.set_crosshair_active(desktop_active)


func _register_pickups() -> void:
	var defs: Array[Dictionary] = [
		{"node": $Zona0A_BadanPesawat/Pickup_Medkit_1, "kind": ItemKind.MEDKIT, "title": "Medkit", "zone": "Kiri Depan Kargo"},
		{"node": $Zona0B_Kokpit/Pickup_Weapon_Revolver, "kind": ItemKind.WEAPON_REVOLVER, "title": "Revolver .38", "zone": "Kokpit Timur"},
		{"node": $CrashScatterProps/Pickup_Ammo_1, "kind": ItemKind.AMMO, "title": "Amunisi (+6)", "zone": "Palet Kargo"},
		{"node": $CrashScatterProps/Pickup_Ammo_2, "kind": ItemKind.AMMO, "title": "Amunisi (+6)", "zone": "Palet Kargo"},
		{"node": $Zona0C_SayapKargo/Pickup_Note_Manifest, "kind": ItemKind.NOTE_MANIFEST, "title": "Catatan Manifes", "zone": "Kargo Barat"},
	]
	for d in defs:
		var area := d["node"] as Area3D
		if area == null:
			continue
		d["collected"] = false
		_pickups[area] = d
		area.body_entered.connect(_on_pickup_body_entered.bind(area))
		area.body_exited.connect(_on_pickup_body_exited.bind(area))


func _connect_triggers() -> void:
	if exit_trigger != null:
		exit_trigger.body_entered.connect(_on_exit_trigger_entered)
	if teaser_trigger != null:
		teaser_trigger.body_entered.connect(_on_teaser_trigger_entered)


func _process(delta: float) -> void:
	_t += delta
	_animate_lights()
	_animate_pickups()
	_update_injury_effects(delta)
	_update_timed_action(delta)
	_check_border_push_feedback(delta)

	if _toast_timer > 0.0:
		_toast_timer -= delta
		if _toast_timer <= 0.0:
			toast_panel.visible = false

	if is_instance_valid(crosshair_hud) and crosshair_hud.visible and is_instance_valid(player) and player.has_method("get_crosshair_aim_info"):
		var aim_info: Dictionary = player.get_crosshair_aim_info()
		crosshair_hud.update_crosshair_state(
			get_viewport().get_mouse_position(),
			bool(aim_info.get("is_enemy", false)),
			float(aim_info.get("move_ratio", 0.0)),
			bool(aim_info.get("is_crouching", false)),
			bool(aim_info.get("is_reloading", false)),
			float(aim_info.get("reload_progress", 0.0))
		)


func _animate_lights() -> void:
	if is_instance_valid(center_fire_light):
		var flicker := sin(_t * 10.4) * 0.24 + sin(_t * 18.7) * 0.14 + sin(_t * 3.7) * 0.12
		center_fire_light.light_energy = 2.35 + flicker
	if is_instance_valid(cockpit_beacon_light):
		var pulse := pow(maxf(0.0, sin(_t * 3.4)), 4.0)
		cockpit_beacon_light.light_energy = 0.08 + pulse * 2.45
	# Broken electrical circuit flicker for red cargo jump lights
	var sputter_wave := sin(_t * 19.3) * sin(_t * 7.1) + 0.55 * sin(_t * 31.7)
	var black_dip := 0.12 if (fmod(_t * 1.37, 4.1) > 3.88 or sputter_wave < -0.82) else 1.0
	var red_energy := (1.45 + 0.38 * sin(_t * 13.0) + 0.22 * sputter_wave) * black_dip
	if is_instance_valid(cabin_jump_light_south):
		cabin_jump_light_south.light_energy = maxf(0.10, red_energy)
	if is_instance_valid(cabin_jump_light_north):
		var lag_dip := 0.18 if (fmod(_t * 1.37 + 0.65, 4.7) > 4.46) else 1.0
		cabin_jump_light_north.light_energy = maxf(0.08, (red_energy * 0.88 + 0.18 * cos(_t * 11.2)) * lag_dip)
	# Intermittent electrical wire spark glow beside Pickup_Medkit_1
	var spark_burst := maxf(0.0, sin(_t * 2.9) * sin(_t * 23.0))
	if is_instance_valid(cable_spark_light):
		cable_spark_light.light_energy = 0.12 + pow(spark_burst, 2.0) * 1.35
	if is_instance_valid(cable_spark_particles):
		cable_spark_particles.emitting = spark_burst > 0.22


func _animate_pickups() -> void:
	for area_var in _pickups.keys():
		var area := area_var as Area3D
		var data: Dictionary = _pickups[area]
		if bool(data.get("collected", false)):
			continue
		var kind := int(data.get("kind", -1))
		# All 4 pickups now use grounded 3D Blender GLB models; softly pulse EmberLight without sinking/spinning
		var item_light := area.get_node_or_null("EmberLight") as OmniLight3D
		if is_instance_valid(item_light):
			var base_e := 0.72
			if kind == ItemKind.AMMO:
				base_e = 0.68 if area.name == "Pickup_Ammo_1" else 0.52
			elif kind == ItemKind.WEAPON_REVOLVER:
				base_e = 0.65
			elif kind == ItemKind.NOTE_MANIFEST:
				base_e = 0.58
			item_light.light_energy = base_e * (0.85 + 0.15 * sin(_t * 3.1 + area.position.x))


func _update_injury_effects(delta: float) -> void:
	var mat := injury_vignette.material as ShaderMaterial
	if mat != null:
		var pulse := 0.5 + 0.5 * sin(_t * 3.1)
		mat.set_shader_parameter("intensity", _injury_intensity)
		mat.set_shader_parameter("pulse", pulse)
		mat.set_shader_parameter("blackout", _startup_blackout)
	injury_vignette.visible = (_injury_intensity > 0.01) or (_startup_blackout > 0.01)

	# Subtle camera limp sway only when injured, walking, and not channeling crouch animation
	if _is_injured and _action_state == ActionState.NONE and is_instance_valid(player):
		var cam_rig: Node = player.get("camera_rig")
		if is_instance_valid(cam_rig):
			var spd := Vector2(player.velocity.x, player.velocity.z).length()
			if spd > 0.6:
				cam_rig.set("_target_look_y", 1.05 + sin(_t * 7.2) * 0.036)
			else:
				cam_rig.set("_target_look_y", lerpf(float(cam_rig.get("_target_look_y")), 1.05, clampf(delta * 8.0, 0.0, 1.0)))


func _check_border_push_feedback(delta: float) -> void:
	if _edge_toast_cd > 0.0:
		_edge_toast_cd -= delta
	if not is_instance_valid(player) or _action_state != ActionState.NONE:
		_edge_push_accum = 0.0
		return

	var input_vec := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if input_vec.length_squared() < 0.25:
		_edge_push_accum = 0.0
		return

	var hit_border := false
	for i in range(player.get_slide_collision_count()):
		var col := player.get_slide_collision(i)
		if col and col.get_collider() == organic_borders:
			hit_border = true
			break

	if hit_border:
		_edge_push_accum += delta
		if _edge_push_accum >= 0.32 and _edge_toast_cd <= 0.0:
			_edge_toast_cd = EDGE_PUSH_COOLDOWN
			_edge_push_accum = 0.0
			_show_toast("Hutan terlalu pekat dan gelap di arah sana...", 2.4)
	else:
		_edge_push_accum = maxf(0.0, _edge_push_accum - delta * 2.0)


func _unhandled_input(event: InputEvent) -> void:
	# Allow Dodge Roll to cancel an active Medkit bandage cleanly
	if _action_state == ActionState.USING_MEDKIT:
		if event.is_action_pressed("dodge") or (event.is_action_pressed("crouch") and Input.is_action_pressed("sprint")):
			_cancel_medkit_usage()
			return

	var pressed_interact := false
	if InputMap.has_action("interact") and event.is_action_pressed("interact"):
		pressed_interact = true
	elif event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_E:
		pressed_interact = true

	if pressed_interact and _action_state == ActionState.NONE:
		if _start_loot_nearest_pickup():
			get_viewport().set_input_as_handled()
		return

	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_1:
				_handle_slot_1_pressed()
			KEY_2, KEY_Q:
				_start_use_medkit()
			KEY_3:
				_toggle_manifest_note_panel()
			KEY_H:
				_toggle_zone_labels()
			KEY_ESCAPE:
				if note_lore_panel.visible:
					note_lore_panel.visible = false
				else:
					var next_hidden := Input.mouse_mode != Input.MOUSE_MODE_HIDDEN
					Input.mouse_mode = Input.MOUSE_MODE_HIDDEN if next_hidden else Input.MOUSE_MODE_VISIBLE


func _handle_slot_1_pressed() -> void:
	if _counts["revolver"] > 0:
		_show_toast("Slot [1] Revolver .38 aktif — Peluru terkumpul: %d" % _ammo_looted_total, 2.2)
	else:
		_show_toast("Slot [1] Kosong — Periksa Kokpit Timur untuk Revolver .38", 2.4)


func _toggle_manifest_note_panel() -> void:
	if _counts["note"] <= 0:
		_show_toast("Slot [3] Belum ada catatan — Cari di zona Sayap & Kargo (Barat)", 2.3)
		return
	note_lore_panel.visible = not note_lore_panel.visible


func _start_loot_nearest_pickup() -> bool:
	var area := _get_nearest_pickup()
	if area == null or not is_instance_valid(player):
		return false

	_pending_loot_area = area
	_action_state = ActionState.LOOTING
	_action_timer = 0.0
	_action_duration = LOOT_DURATION

	# Face pickup & enter crouch + procedural bow tween while locking player walk briefly
	var to_item := area.global_position - player.global_position
	var flat_dir := Vector2(to_item.x, to_item.z)
	if flat_dir.length_squared() > 0.001:
		flat_dir = flat_dir.normalized()
		player.set("_body_facing_xz", flat_dir)
		player.set("_aim_dir_xz", flat_dir)
		player.set("_aim_world_point", area.global_position)

	player.velocity = Vector3.ZERO
	player.set("move_speed", 0.0)
	player.set("crouch_speed_mult", 0.0)
	player.set("is_crouching", true)
	if player.has_method("block_fire_briefly"):
		player.block_fire_briefly(LOOT_DURATION + 0.08)

	interact_prompt.visible = false
	action_label.text = "Mengambil..."
	action_progress.value = 0.0
	action_bar_panel.visible = true
	return true


func _start_use_medkit() -> void:
	if _action_state != ActionState.NONE or not is_instance_valid(player):
		return
	if _medkit_bag_count <= 0:
		_show_toast("Medkit di Slot [2] habis — Ambil dulu dengan [E]", 2.0)
		return
	if not _is_injured:
		_show_toast("Kondisi sudah pulih — tidak perlu memakai Medkit", 2.0)
		return

	_action_state = ActionState.USING_MEDKIT
	_action_timer = 0.0
	_action_duration = MEDKIT_DURATION

	player.velocity = Vector3.ZERO
	player.set("move_speed", 0.0)
	player.set("crouch_speed_mult", 0.0)
	player.set("is_crouching", true)
	if player.has_method("block_fire_briefly"):
		player.block_fire_briefly(MEDKIT_DURATION + 0.08)

	interact_prompt.visible = false
	action_label.text = "Menggunakan Medkit..."
	action_progress.value = 0.0
	action_bar_panel.visible = true


func _update_timed_action(delta: float) -> void:
	if _action_state == ActionState.NONE or not is_instance_valid(player):
		return

	_action_timer += delta
	var pct := clampf(_action_timer / maxf(_action_duration, 0.01), 0.0, 1.0)
	action_progress.value = pct
	player.velocity.x = 0.0
	player.velocity.z = 0.0
	player.set("is_crouching", true)

	# Procedural bend/bandage motion on RigRoot rotation (safely reset to zero upon completion/cancel)
	var rig_root := player.get_node_or_null("RigRoot") as Node3D
	if is_instance_valid(rig_root):
		if _action_state == ActionState.LOOTING:
			rig_root.rotation = Vector3(-0.14 * sin(pct * PI), 0.0, 0.0)
		elif _action_state == ActionState.USING_MEDKIT:
			rig_root.rotation = Vector3(-0.13, 0.0, sin(_action_timer * 6.5) * 0.055)

	if pct >= 1.0:
		if _action_state == ActionState.LOOTING:
			_finish_loot_action()
		elif _action_state == ActionState.USING_MEDKIT:
			_finish_medkit_action()


func _restore_player_after_action() -> void:
	if not is_instance_valid(player):
		return
	var rig_root := player.get_node_or_null("RigRoot") as Node3D
	if is_instance_valid(rig_root):
		rig_root.rotation = Vector3.ZERO
	player.set("is_crouching", false)
	player.set("crouch_speed_mult", _base_crouch_mult)
	player.set("move_speed", _base_move_speed * (INJURED_SPEED_MULT if _is_injured else 1.0))
	action_bar_panel.visible = false
	_action_state = ActionState.NONE


func _finish_loot_action() -> void:
	var area := _pending_loot_area
	_pending_loot_area = null
	_restore_player_after_action()
	if area == null or not _pickups.has(area):
		return
	_complete_collect_pickup(area)


func _cancel_medkit_usage() -> void:
	if _action_state != ActionState.USING_MEDKIT:
		return
	_restore_player_after_action()
	_refresh_interact_prompt()
	_show_toast("Penggunaan Medkit dibatalkan (Medkit tetap tersimpan)", 1.8)


func _finish_medkit_action() -> void:
	_medkit_bag_count = maxi(0, _medkit_bag_count - 1)
	_is_injured = false
	_restore_player_after_action()

	if is_instance_valid(player) and player.has_method("heal_hp"):
		player.heal_hp(50)
	if AudioManager:
		AudioManager.play_sfx(&"pickup_medkit", -2.0, false)

	var cam_rig: Node = player.get("camera_rig") if is_instance_valid(player) else null
	if is_instance_valid(cam_rig):
		cam_rig.set("_target_look_y", 1.05)

	var tw := create_tween()
	tw.tween_property(self, "_injury_intensity", 0.0, 0.75)

	_refresh_checklist_hud()
	_refresh_quick_slots()
	_refresh_interact_prompt()
	_show_toast("Luka terobati — Kecepatan gerak & pandangan pulih normal.", 3.0)


func _complete_collect_pickup(area: Area3D) -> void:
	var data: Dictionary = _pickups[area]
	data["collected"] = true
	_overlapping_pickups.erase(area)

	var mesh_node := area.get_node_or_null("Mesh") as Node3D
	if is_instance_valid(mesh_node):
		mesh_node.visible = false
	var lbl := area.get_node_or_null("Label3D") as Label3D
	if is_instance_valid(lbl):
		lbl.visible = false
	var item_light := area.get_node_or_null("EmberLight") as Light3D
	if is_instance_valid(item_light):
		item_light.visible = false
	area.monitoring = false

	match int(data["kind"]):
		ItemKind.MEDKIT:
			_counts["medkit"] += 1
			_medkit_bag_count += 1
			if AudioManager:
				AudioManager.play_sfx(&"pickup_ammo", -4.0, false)
			_show_toast("Medkit disimpan ke Slot [2] (x%d) — Tekan [2] atau [Q] untuk memakai!" % _medkit_bag_count, 3.6)
		ItemKind.WEAPON_REVOLVER:
			_counts["revolver"] += 1
			if AudioManager:
				AudioManager.play_sfx(&"reload_done", -2.0, false)
			_show_toast("Revolver masuk ke Slot [1]! Cek jalur hutan utara untuk ke Area 1.", 3.4)
		ItemKind.AMMO:
			_counts["ammo"] += 1
			_ammo_looted_total += 6
			if is_instance_valid(player) and player.has_method("add_ammo"):
				player.add_ammo(6)
			if AudioManager:
				AudioManager.play_sfx(&"pickup_ammo", -3.0)
			_show_toast("Amunisi (+6) masuk ke Slot [1] (%d/2)." % _counts["ammo"], 2.4)
		ItemKind.NOTE_MANIFEST:
			_counts["note"] += 1
			if AudioManager:
				AudioManager.play_sfx(&"pickup_ammo", -5.0)
			_show_toast("Catatan Manifes masuk ke Slot [3] — Tekan [3] untuk membaca.", 3.2)

	print("[Area0Greybox] Collected: %s (%s)" % [data["title"], data["zone"]])
	_refresh_checklist_hud()
	_refresh_quick_slots()
	_refresh_interact_prompt()


func _toggle_zone_labels() -> void:
	_labels_visible = not _labels_visible
	if is_instance_valid(zone_labels_root):
		zone_labels_root.visible = _labels_visible
	for area_var in _pickups.keys():
		var area := area_var as Area3D
		var lbl := area.get_node_or_null("Label3D") as Label3D
		if is_instance_valid(lbl):
			lbl.visible = _labels_visible and (not bool(_pickups[area].get("collected", false)))
	if is_instance_valid(teaser_point):
		var tlbl := teaser_point.get_node_or_null("Label3D") as Label3D
		if is_instance_valid(tlbl):
			tlbl.visible = _labels_visible
	_show_toast("Label Zona 3D: %s" % ("TAMPIL" if _labels_visible else "TERSEMBUNYI"), 1.6)


func _on_pickup_body_entered(body: Node3D, area: Area3D) -> void:
	if body != player and not body.is_in_group("player"):
		return
	if bool(_pickups.get(area, {}).get("collected", false)):
		return
	if not _overlapping_pickups.has(area):
		_overlapping_pickups.append(area)
	_refresh_interact_prompt()


func _on_pickup_body_exited(body: Node3D, area: Area3D) -> void:
	if body != player and not body.is_in_group("player"):
		return
	_overlapping_pickups.erase(area)
	_refresh_interact_prompt()


func _get_nearest_pickup() -> Area3D:
	var best: Area3D = null
	var best_d2 := INF
	var p_pos := player.global_position if is_instance_valid(player) else Vector3.ZERO
	for area in _overlapping_pickups:
		if not is_instance_valid(area) or bool(_pickups.get(area, {}).get("collected", false)):
			continue
		var d2 := p_pos.distance_squared_to(area.global_position)
		if d2 < best_d2:
			best_d2 = d2
			best = area
	return best


func _refresh_interact_prompt() -> void:
	if _action_state != ActionState.NONE:
		interact_prompt.visible = false
		return
	var nearest := _get_nearest_pickup()
	if nearest == null:
		interact_prompt.visible = false
		return
	var data: Dictionary = _pickups[nearest]
	interact_prompt.text = "[E] Ambil %s (%s)" % [str(data["title"]), str(data["zone"])]
	interact_prompt.visible = true


func _refresh_quick_slots() -> void:
	if _counts["revolver"] > 0:
		slot1_label.text = "[1] Revolver: Siap\nAmmo: +%d" % _ammo_looted_total
		slot1_panel.modulate = Color(1.0, 0.96, 0.86, 1.0)
	else:
		slot1_label.text = "[1] Revolver: Kosong\nAmmo: +%d" % _ammo_looted_total
		slot1_panel.modulate = Color(0.74, 0.78, 0.84, 0.88)

	slot2_label.text = "[2 / Q] Medkit\nx%d" % _medkit_bag_count
	slot2_panel.modulate = Color(0.95, 1.0, 0.92, 1.0) if _medkit_bag_count > 0 else Color(0.74, 0.78, 0.84, 0.88)

	if _counts["note"] > 0:
		slot3_label.text = "[3] Catatan\nManifes (Siap)"
		slot3_panel.modulate = Color(0.88, 0.95, 1.0, 1.0)
	else:
		slot3_label.text = "[3] Catatan\nKosong"
		slot3_panel.modulate = Color(0.74, 0.78, 0.84, 0.88)


func _on_exit_trigger_entered(body: Node3D) -> void:
	if body != player and not body.is_in_group("player"):
		return
	if _counts["revolver"] <= 0:
		var msg := "Belum ada senjata — periksa kokpit di sisi timur."
		print("[Area0Greybox][Exit] ", msg)
		_show_toast(msg, 3.2)
	else:
		var msg := "Siap lanjut ke Area 1 (Greybox Area 0 selesai)"
		print("[Area0Greybox][Exit] ", msg)
		_show_toast(msg, 3.6)


func _on_teaser_trigger_entered(body: Node3D) -> void:
	if _teaser_fired or (body != player and not body.is_in_group("player")):
		return
	_teaser_fired = true
	if is_instance_valid(teaser_trigger):
		teaser_trigger.set_deferred("monitoring", false)
	if AudioManager:
		AudioManager.play_sfx(&"enemy_growl", -4.5, false)
	var msg := "[Teaser] Terdengar geraman berat dari arah hutan (%s)..." % (
		str(teaser_point.position) if is_instance_valid(teaser_point) else "Utara"
	)
	print("[Area0Greybox][Teaser] ", msg)
	_show_toast("[Teaser Audio] Suara geraman berat terdengar di balik pepohonan utara...", 3.2)


func _refresh_checklist_hud() -> void:
	checklist_label.text = (
		"AREA 0 — CRASH SITE GREYBOX\n"
		+ "Medkit   (%d/1) | Tas: x%d\n" % [_counts["medkit"], _medkit_bag_count]
		+ "Revolver (%d/1) | Ammo (%d/2)\n" % [_counts["revolver"], _counts["ammo"]]
		+ "Catatan  (%d/1)" % _counts["note"]
	)
	var cond := "TERLUKA (Tekan [2]/[Q] pakai Medkit)" if _is_injured else ("SIAP KE AREA 1" if _counts["revolver"] > 0 else "PULIH (Cari Revolver Timur)")
	status_label.modulate = Color(1.0, 0.72, 0.68, 1.0) if _is_injured else Color(0.75, 0.94, 0.80, 1.0)
	status_label.text = (
		"Kondisi: %s\n" % cond
		+ "[WASD] Gerak | [E] Ambil | [1/2/Q/3] Slot\n"
		+ "[F] Senter | [Ctrl] Roll | [H] Label3D"
	)


func _show_toast(msg: String, duration: float = 2.8) -> void:
	toast_label.text = msg
	toast_panel.visible = true
	_toast_timer = duration
