extends Node3D
## HD-2D Forest Arena: procedural NEAREST pixel textures, leaf-card trees, MultiMesh interactive grass, and 3 weather presets.

const ARENA_SIZE: float = 30.0
const GRASS_COUNT: int = 760
const TREE_SCRIPT: Script = preload("res://world/props/Tree3D.gd")
const OCCLUDING_PROP_SCRIPT: Script = preload("res://world/props/OccludingProp3D.gd")
const GRASS_SHADER: Shader = preload("res://shaders/grass_3d.gdshader")

const TREE_SPOTS: Array = [
	# Perimeter only (ZERO interior trees so low-angle camera never gets occluded mid-arena)
	# Rear row 1 (-Z): medium-tall slender pines framing arena edge
	[Vector3(-16.0, 0.0, -15.6), 3.6, 1.15, 701, 0.88],
	[Vector3(-11.2, 0.0, -15.8), 3.3, 1.12, 702, 0.86],
	[Vector3(-6.4, 0.0, -16.1), 4.2, 1.22, 703, 0.84],
	[Vector3(-1.6, 0.0, -15.8), 3.5, 1.14, 704, 0.88],
	[Vector3(3.4, 0.0, -16.0), 4.4, 1.24, 705, 0.84],
	[Vector3(8.4, 0.0, -15.7), 3.4, 1.12, 706, 0.86],
	[Vector3(13.6, 0.0, -15.8), 4.0, 1.18, 707, 0.86],
	# Rear row 2 (-Z): tall slender forest crowns rising above top screen edge
	[Vector3(-18.2, 0.0, -19.4), 4.8, 1.32, 731, 0.82],
	[Vector3(-13.4, 0.0, -19.8), 5.4, 1.38, 732, 0.80],
	[Vector3(-8.6, 0.0, -19.5), 4.6, 1.28, 733, 0.82],
	[Vector3(-3.8, 0.0, -20.0), 5.6, 1.40, 734, 0.78],
	[Vector3(1.2, 0.0, -19.4), 5.0, 1.34, 735, 0.80],
	[Vector3(6.2, 0.0, -19.9), 5.8, 1.42, 736, 0.78],
	[Vector3(11.4, 0.0, -19.5), 4.7, 1.30, 737, 0.82],
	[Vector3(16.6, 0.0, -19.2), 5.2, 1.36, 738, 0.80],
	# Rear row 3 (-Z): towering horizon silhouettes melting into fog
	[Vector3(-15.2, 0.0, -24.2), 5.8, 1.44, 740, 0.76],
	[Vector3(-9.8, 0.0, -24.0), 6.2, 1.48, 741, 0.76],
	[Vector3(-3.6, 0.0, -24.5), 5.5, 1.42, 742, 0.78],
	[Vector3(2.8, 0.0, -24.0), 6.4, 1.50, 743, 0.76],
	[Vector3(9.2, 0.0, -24.3), 5.7, 1.44, 744, 0.76],
	[Vector3(14.8, 0.0, -23.9), 6.0, 1.46, 745, 0.78],
	# Left & Right forest flanks (-X / +X)
	[Vector3(-15.8, 0.0, -10.2), 3.4, 1.16, 708, 0.86],
	[Vector3(-16.0, 0.0, -4.4), 3.8, 1.20, 709, 0.86],
	[Vector3(-15.7, 0.0, 2.8), 3.2, 1.12, 710, 0.88],
	[Vector3(-16.2, 0.0, 9.2), 3.6, 1.18, 711, 0.86],
	[Vector3(-19.6, 0.0, -13.0), 4.6, 1.30, 751, 0.82],
	[Vector3(-19.8, 0.0, -6.8), 5.1, 1.34, 752, 0.80],
	[Vector3(-19.4, 0.0, -0.5), 4.4, 1.28, 753, 0.82],
	[Vector3(-19.8, 0.0, 6.2), 4.8, 1.32, 754, 0.82],
	[Vector3(15.8, 0.0, -9.8), 3.5, 1.18, 713, 0.86],
	[Vector3(16.1, 0.0, -3.8), 3.2, 1.12, 714, 0.88],
	[Vector3(15.7, 0.0, 3.4), 3.9, 1.20, 715, 0.86],
	[Vector3(16.2, 0.0, 9.6), 3.4, 1.14, 716, 0.86],
	[Vector3(19.6, 0.0, -12.8), 4.8, 1.32, 761, 0.82],
	[Vector3(19.8, 0.0, -6.2), 4.5, 1.28, 762, 0.82],
	[Vector3(19.5, 0.0, 0.4), 5.2, 1.36, 763, 0.80],
	[Vector3(19.8, 0.0, 6.8), 4.6, 1.30, 764, 0.82],
	# South perimeter (+Z) matching 360-degree camera orbit
	[Vector3(-12.2, 0.0, 16.0), 3.4, 1.14, 718, 0.86],
	[Vector3(-6.8, 0.0, 16.2), 4.0, 1.20, 719, 0.84],
	[Vector3(-1.4, 0.0, 15.9), 3.3, 1.12, 720, 0.88],
	[Vector3(4.2, 0.0, 16.1), 4.2, 1.22, 721, 0.84],
	[Vector3(9.8, 0.0, 15.8), 3.5, 1.16, 722, 0.86],
	[Vector3(-14.6, 0.0, 20.0), 5.0, 1.32, 771, 0.80],
	[Vector3(-8.4, 0.0, 20.4), 5.6, 1.38, 772, 0.78],
	[Vector3(-2.2, 0.0, 19.8), 4.8, 1.30, 773, 0.82],
	[Vector3(3.8, 0.0, 20.3), 5.4, 1.36, 774, 0.80],
	[Vector3(10.2, 0.0, 19.9), 5.0, 1.32, 775, 0.80],
	[Vector3(-5.2, 0.0, 24.4), 6.0, 1.46, 776, 0.76],
	[Vector3(5.4, 0.0, 24.2), 5.8, 1.44, 777, 0.76],
	# Corner ties
	[Vector3(-16.5, 0.0, 15.6), 3.2, 1.14, 712, 0.88],
	[Vector3(16.5, 0.0, 15.6), 3.2, 1.14, 717, 0.88],
]

const LOW_COVER_SPOTS: Array = [
	# Replacing former interior tree positions with low tactical covers (height <= 0.85m)
	[Vector3(-6.8, 0.0, -5.2), &"crate_pair", -0.22],
	[Vector3(7.2, 0.0, -6.0), &"low_stone", 0.35],
	[Vector3(-7.8, 0.0, 5.2), &"low_fence", 0.18],
	[Vector3(8.2, 0.0, 4.4), &"crate_pair", 0.42],
]

enum AtmospherePreset { SORE_CERAH, BERKABUT, MALAM }
enum GameState { MENU, TRANSITION, PLAYING, PAUSED, GAME_OVER, VICTORY }

@export_group("Texture Overrides (Optional)")
@export var override_ground_tex: Texture2D
@export var override_outer_forest_tex: Texture2D
@export var override_stone_tex: Texture2D
@export var override_wood_crate_tex: Texture2D
@export var override_brick_tex: Texture2D
@export var override_bark_tex: Texture2D
@export var override_leaf_tex: Texture2D
@export var override_grass_tex: Texture2D

const SLOW_MO_STEPS: Array[float] = [1.0, 0.35, 0.15]
const PLAYER_8_SCENE: PackedScene = preload("res://entities/player/Player.tscn")
const PLAYER_16_SCENE: PackedScene = preload("res://entities/player/Player16.tscn")
const ENEMY_16_SCENE: PackedScene = preload("res://scenes/enemies/EnemyBase16.tscn")
const SPINE_BRUTE_PROFILE: EnemyProfile = preload("res://resources/enemies/spine_brute.tres")

var _current_preset: int = AtmospherePreset.SORE_CERAH
var _game_state: int = GameState.MENU
var _menu_orbit_angle: float = 0.35
var _atmo_tween: Tween
var _fade_tween: Tween
var _flashlight_on: bool = true
var _ridge_mat: StandardMaterial3D
var is_training_mode: bool = false
var _slow_mo_idx: int = 0
var _using_16dir: bool = true

@onready var sun_light: DirectionalLight3D = $DirectionalLight3D
@onready var world_env: WorldEnvironment = $WorldEnvironment
@onready var ground_mesh: MeshInstance3D = $Ground/MeshInstance3D
@onready var outer_ground_mesh: MeshInstance3D = $OuterForestFloor
@onready var rock_west_mesh: MeshInstance3D = $GrayboxProps/RockWest/Mesh
@onready var rock_east_mesh: MeshInstance3D = $GrayboxProps/RockEast/Mesh
@onready var cover_north_mesh: MeshInstance3D = $GrayboxProps/CoverWallNorth/Mesh
@onready var cover_south_mesh: MeshInstance3D = $GrayboxProps/CoverWallSouth/Mesh
@onready var trees_root: Node3D = $TreesRoot
@onready var grass_multimesh: MultiMeshInstance3D = $GrassMultiMesh
@onready var player: CharacterBody3D = $Player
@onready var menu_camera: Camera3D = $MenuCamera
@onready var entities_root: Node3D = $EntitiesRoot
@onready var wave_manager: Node = $WaveManager
@onready var hud: Control = $HUDLayer/MinimalHUD
@onready var crosshair_hud: Control = $HUDLayer/CrosshairHUD
@onready var main_menu: Control = $HUDLayer/MainMenu
@onready var pause_menu: Control = $HUDLayer/PauseMenu
@onready var fade_overlay: ColorRect = $HUDLayer/FadeOverlay
@onready var mobile_controls: CanvasLayer = $MobileControls


func _ready() -> void:
	_apply_procedural_materials()
	_spawn_leaf_trees()
	_spawn_interior_low_covers_and_horizon()
	_populate_interactive_grass()

	_connect_player_signals()
	mobile_controls.pause_pressed.connect(_on_pause_requested)
	SettingsManager.touch_mode_changed.connect(_on_touch_mode_changed)

	hud.retry_requested.connect(_on_retry_requested)
	hud.endless_requested.connect(_on_endless_requested)
	hud.main_menu_requested.connect(_on_main_menu_requested)

	main_menu.start_requested.connect(_on_main_menu_start_requested)
	main_menu.training_requested.connect(_on_main_menu_training_requested)
	main_menu.quit_requested.connect(_on_quit_requested)

	pause_menu.pause_requested.connect(_on_pause_requested)
	pause_menu.resume_requested.connect(_on_pause_resume_requested)
	pause_menu.training_requested.connect(_on_pause_training_toggled)
	pause_menu.restart_requested.connect(_on_retry_requested)
	pause_menu.main_menu_requested.connect(_on_main_menu_requested)

	wave_manager.wave_started.connect(_on_wave_started)
	wave_manager.wave_cleared.connect(_on_wave_cleared)
	wave_manager.intermission_tick.connect(_on_intermission_tick)
	wave_manager.enemy_count_changed.connect(_on_enemy_count_changed)
	wave_manager.campaign_victory.connect(_on_campaign_victory)

	_enter_main_menu(true)


func _process(delta: float) -> void:
	if _game_state == GameState.MENU:
		_menu_orbit_angle += delta * 0.14
		var cam_pos := Vector3(
			sin(_menu_orbit_angle) * 7.4,
			2.45 + sin(_menu_orbit_angle * 0.6) * 0.22,
			cos(_menu_orbit_angle) * 7.9
		)
		menu_camera.global_position = cam_pos
		menu_camera.fov = 45.0
		menu_camera.look_at(Vector3(0.4, 1.35, -1.6), Vector3.UP)
	elif _game_state == GameState.PLAYING:
		if mobile_controls.visible:
			_sync_mobile_controls_hud()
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
		if is_training_mode and is_instance_valid(player) and player.auto_turntable_enabled and player.has_method("get_turntable_debug_info"):
			var d_info: Dictionary = player.get_turntable_debug_info()
			hud.update_turntable_debug(
				true,
				str(d_info.get("rig_name", "16-DIR")),
				float(d_info.get("angle_deg", 0.0)),
				str(d_info.get("sector_label", "S")),
				int(d_info.get("frame_idx", 0)),
				bool(d_info.get("flip_h", false))
			)
		else:
			hud.update_turntable_debug(false)


func _input(event: InputEvent) -> void:
	SettingsManager.notify_input_event(event)


func _unhandled_input(event: InputEvent) -> void:
	if _game_state != GameState.PLAYING:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_L or event.keycode == KEY_F3:
			var next_preset := (_current_preset + 1) % 3
			_apply_atmosphere_preset(next_preset, false)
		elif event.keycode == KEY_C:
			player.cycle_camera_preset()
		elif event.keycode == KEY_F9:
			if is_training_mode:
				_begin_fresh_gameplay()
			else:
				_begin_training_mode()
		elif is_training_mode:
			if event.keycode == KEY_F1:
				_slow_mo_idx = (_slow_mo_idx + 1) % SLOW_MO_STEPS.size()
				Engine.time_scale = SLOW_MO_STEPS[_slow_mo_idx]
				hud.update_training_timescale(Engine.time_scale)
				hud.show_camera_toast("SLOW-MO: %.2fx" % Engine.time_scale)
			elif event.keycode == KEY_F2:
				player.debug_draw_ik = not player.debug_draw_ik
				hud.show_camera_toast("DEBUG SENDI: %s" % ("ON" if player.debug_draw_ik else "OFF"))
			elif event.keycode == KEY_Z:
				var close: bool = player.camera_rig.toggle_training_close_zoom()
				hud.show_camera_toast("ZOOM: DEKAT" if close else "ZOOM: NORMAL")
			elif event.keycode == KEY_F4:
				player.auto_turntable_enabled = not player.auto_turntable_enabled
				if player.auto_turntable_enabled:
					player.set("_turntable_angle_rad", 0.0)
					if player.has_method("reset_turntable_tracking"):
						player.reset_turntable_tracking()
					var cam_rig_n: CameraRig = player.get("camera_rig")
					var cam_fwd: Vector3 = cam_rig_n.get_horizontal_forward()
					var init_xz := Vector2(-cam_fwd.x, -cam_fwd.z).normalized()
					player.set("_aim_dir_xz", init_xz)
					player.set("_body_facing_xz", init_xz)
					player.call("_update_aim_and_facing", true)
				else:
					hud.update_turntable_debug(false)
				_refresh_training_tools_hint()
				hud.show_camera_toast("AUTO-TURNTABLE: ON" if player.auto_turntable_enabled else "AUTO-TURNTABLE: OFF")
			elif event.keycode == KEY_F5:
				swap_player_rig(not _using_16dir)
				hud.show_camera_toast("RIG: 16-DIR (EthrA)" if _using_16dir else "RIG: 8-DIR (Stabil)")
			elif event.keycode == KEY_F6:
				if player.has_method("toggle_stepped_anim"):
					var step_on: bool = player.toggle_stepped_anim()
					_refresh_training_tools_hint()
					hud.show_camera_toast("ANIM STEPPED: 14 FPS" if step_on else "ANIM STEPPED: 60 FPS")
				else:
					hud.show_camera_toast("TEKAN F5 KE 16-DIR UNTUK F6 STEP")
			elif event.keycode == KEY_F7:
				spawn_training_spine_brute()
				hud.show_camera_toast("SPAWN: SPINEBRUTE (16-DIR)")
			elif event.keycode == KEY_F8:
				clear_training_enemies()
				hud.show_camera_toast("MUSUH DIBERSIHKAN")


func _connect_player_signals() -> void:
	if not is_instance_valid(player):
		return
	if not player.flashlight_toggled.is_connected(_on_flashlight_toggled):
		player.flashlight_toggled.connect(_on_flashlight_toggled)
	if not player.stats_changed.is_connected(_on_player_stats_changed):
		player.stats_changed.connect(_on_player_stats_changed)
	if not player.camera_preset_changed.is_connected(_on_camera_preset_changed):
		player.camera_preset_changed.connect(_on_camera_preset_changed)
	if not player.player_hit.is_connected(_on_player_hit):
		player.player_hit.connect(_on_player_hit)
	if not player.died.is_connected(_on_player_died):
		player.died.connect(_on_player_died)
	if player.has_signal("shot_fired") and not player.shot_fired.is_connected(_on_player_shot_fired):
		player.shot_fired.connect(_on_player_shot_fired)
	mobile_controls.bind_input_controller(player.input_ctrl)
	mobile_controls.bind_camera_rig(player.camera_rig)


func _disconnect_player_signals() -> void:
	if not is_instance_valid(player):
		return
	if player.flashlight_toggled.is_connected(_on_flashlight_toggled):
		player.flashlight_toggled.disconnect(_on_flashlight_toggled)
	if player.stats_changed.is_connected(_on_player_stats_changed):
		player.stats_changed.disconnect(_on_player_stats_changed)
	if player.camera_preset_changed.is_connected(_on_camera_preset_changed):
		player.camera_preset_changed.disconnect(_on_camera_preset_changed)
	if player.player_hit.is_connected(_on_player_hit):
		player.player_hit.disconnect(_on_player_hit)
	if player.died.is_connected(_on_player_died):
		player.died.disconnect(_on_player_died)
	if player.has_signal("shot_fired") and player.shot_fired.is_connected(_on_player_shot_fired):
		player.shot_fired.disconnect(_on_player_shot_fired)


func swap_player_rig(use_16dir: bool) -> void:
	if _using_16dir == use_16dir and is_instance_valid(player):
		return
	var old_player: Node = player
	var prev_pos: Vector3 = old_player.global_position
	var prev_fl: SpotLight3D = old_player.get("flashlight")
	var prev_fl_on: bool = prev_fl.visible if is_instance_valid(prev_fl) else _flashlight_on
	var prev_aim_dir: Vector2 = old_player.get("_aim_dir_xz")
	var prev_body_dir: Vector2 = old_player.get("_body_facing_xz")
	var prev_debug_ik: bool = bool(old_player.get("debug_draw_ik"))
	var prev_auto_turn: bool = bool(old_player.get("auto_turntable_enabled"))
	var prev_turn_ang: float = float(old_player.get("_turntable_angle_rad"))
	var old_cam: CameraRig = old_player.get("camera_rig")
	var prev_yaw: float = old_cam._yaw
	var prev_pitch: float = old_cam._pitch_deg
	var prev_zoom: float = old_cam._zoom_len
	var prev_preset: int = old_cam._preset_idx
	var prev_tr_zoom: bool = old_cam._training_zoom_enabled
	var old_idx: int = old_player.get_index()

	_disconnect_player_signals()
	remove_child(old_player)
	old_player.queue_free()

	var scene: PackedScene = PLAYER_16_SCENE if use_16dir else PLAYER_8_SCENE
	var new_player := scene.instantiate() as CharacterBody3D
	new_player.name = "Player"
	add_child(new_player)
	move_child(new_player, old_idx)
	player = new_player
	_using_16dir = use_16dir
	_connect_player_signals()

	player.reset_for_gameplay()
	player.global_position = prev_pos
	player.set("_aim_dir_xz", prev_aim_dir)
	player.set("_body_facing_xz", prev_body_dir)
	player.set("debug_draw_ik", prev_debug_ik)
	player.set("auto_turntable_enabled", prev_auto_turn)
	player.set("_turntable_angle_rad", prev_turn_ang)
	player.set_training_mode(is_training_mode)

	var new_cam: CameraRig = player.get("camera_rig")
	new_cam.set_training_zoom_enabled(prev_tr_zoom)
	new_cam.apply_preset(prev_preset, true)
	new_cam._yaw = prev_yaw
	new_cam._target_yaw = prev_yaw
	new_cam._pitch_deg = prev_pitch
	new_cam._target_pitch_deg = prev_pitch
	new_cam._zoom_len = prev_zoom
	new_cam._target_zoom = prev_zoom
	new_cam.snap_to_target()
	var new_p_cam: Camera3D = player.get("camera")
	if is_instance_valid(new_p_cam):
		new_p_cam.current = true
	new_cam.set_orbit_enabled(true)

	_apply_atmosphere_preset(_current_preset, true)
	var new_fl: SpotLight3D = player.get("flashlight")
	if is_instance_valid(new_fl):
		new_fl.visible = prev_fl_on
	_flashlight_on = prev_fl_on
	player._update_flashlight_weather_visuals(true)
	player.flashlight_toggled.emit(prev_fl_on)
	if player.has_method("sync_initial_aim_and_pose"):
		player.sync_initial_aim_and_pose()
	if player.has_method("reset_turntable_tracking"):
		player.reset_turntable_tracking()
	var h_f := int(player.head_sprite.hframes) if is_instance_valid(player.head_sprite) else 0
	var t_f := int(player.torso_sprite.hframes) if is_instance_valid(player.torso_sprite) else 0
	var b_f := int(player.backpack_sprite.hframes) if is_instance_valid(player.backpack_sprite) else 0
	print("[F5 RIG SWITCH] active=%s scene=%s hframes=%d/%d/%d" % ["16-DIR" if _using_16dir else "8-DIR", scene.resource_path, h_f, t_f, b_f])
	_refresh_mobile_controls_visibility()
	_refresh_training_tools_hint()


func _refresh_training_tools_hint() -> void:
	if hud and hud.has_method("update_training_tools_hint"):
		var step_14: bool = bool(player.get("stepped_anim_enabled")) if _using_16dir else false
		hud.update_training_tools_hint(_using_16dir, player.auto_turntable_enabled, step_14)


func _resolve_texture(override_tex: Texture2D, asset_path: String, fallback_fn: Callable) -> Texture2D:
	if override_tex != null:
		return override_tex
	if ResourceLoader.exists(asset_path):
		var loaded := load(asset_path) as Texture2D
		if loaded != null:
			return loaded
	return fallback_fn.call()


func _apply_procedural_materials() -> void:
	var ground_mat := StandardMaterial3D.new()
	ground_mat.albedo_texture = _resolve_texture(
		override_ground_tex,
		"res://assets/textures/ground/ground_map.png",
		func() -> Texture2D: return PixelTextures3D.make_ground_map_texture(512, ARENA_SIZE)
	)
	ground_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	ground_mat.roughness = 0.94
	ground_mesh.material_override = ground_mat

	var outer_mat := StandardMaterial3D.new()
	outer_mat.albedo_texture = _resolve_texture(
		override_outer_forest_tex,
		"res://assets/textures/ground/outer_forest.png",
		func() -> Texture2D: return PixelTextures3D.make_seamless_forest_tile_64()
	)
	outer_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	outer_mat.uv1_scale = Vector3(40.0, 40.0, 1.0)
	outer_mat.roughness = 0.95
	outer_ground_mesh.material_override = outer_mat

	var stone_mat := StandardMaterial3D.new()
	stone_mat.albedo_texture = _resolve_texture(
		override_stone_tex,
		"res://assets/textures/props/mossy_stone.png",
		func() -> Texture2D: return PixelTextures3D.make_mossy_stone_texture()
	)
	stone_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	stone_mat.uv1_triplanar = true
	stone_mat.uv1_scale = Vector3(0.65, 0.65, 0.65)
	stone_mat.roughness = 0.90
	rock_west_mesh.material_override = stone_mat
	rock_east_mesh.material_override = stone_mat

	var wood_mat := StandardMaterial3D.new()
	wood_mat.albedo_texture = _resolve_texture(
		override_wood_crate_tex,
		"res://assets/textures/props/wood_crate.png",
		func() -> Texture2D: return PixelTextures3D.make_wood_crate_texture()
	)
	wood_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	wood_mat.uv1_triplanar = true
	wood_mat.uv1_scale = Vector3(0.85, 0.85, 0.85)
	wood_mat.roughness = 0.88
	cover_north_mesh.material_override = wood_mat
	var cw_north := cover_north_mesh.get_parent() as StaticBody3D
	if cw_north:
		cw_north.set_script(OCCLUDING_PROP_SCRIPT)
		cw_north.setup_occlusion()

	var brick_mat := StandardMaterial3D.new()
	brick_mat.albedo_texture = _resolve_texture(
		override_brick_tex,
		"res://assets/textures/props/old_brick.png",
		func() -> Texture2D: return PixelTextures3D.make_old_brick_texture()
	)
	brick_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	brick_mat.uv1_triplanar = true
	brick_mat.uv1_scale = Vector3(0.75, 0.75, 0.75)
	brick_mat.roughness = 0.92
	cover_south_mesh.material_override = brick_mat
	var cw_south := cover_south_mesh.get_parent() as StaticBody3D
	if cw_south:
		cw_south.set_script(OCCLUDING_PROP_SCRIPT)
		cw_south.setup_occlusion()


func _spawn_leaf_trees() -> void:
	var bark_tex := _resolve_texture(
		override_bark_tex,
		"res://assets/textures/props/tree_bark.png",
		func() -> Texture2D: return PixelTextures3D.make_bark_texture()
	)
	var leaf_tex := _resolve_texture(
		override_leaf_tex,
		"res://assets/textures/foliage/tree_leaf_card.png",
		func() -> Texture2D: return PixelTextures3D.make_leaf_card_texture()
	)
	for entry in TREE_SPOTS:
		var tree := StaticBody3D.new()
		tree.set_script(TREE_SCRIPT)
		tree.position = entry[0]
		tree.set("trunk_height", entry[1])
		tree.set("canopy_scale", entry[2])
		if entry.size() > 4:
			tree.set("trunk_radius_scale", entry[4])
		trees_root.add_child(tree)
		tree.setup(bark_tex, leaf_tex, int(entry[3]))


func _spawn_interior_low_covers_and_horizon() -> void:
	var wood_mat := StandardMaterial3D.new()
	wood_mat.albedo_texture = _resolve_texture(
		override_wood_crate_tex,
		"res://assets/textures/props/wood_crate.png",
		func() -> Texture2D: return PixelTextures3D.make_wood_crate_texture()
	)
	wood_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	wood_mat.uv1_triplanar = true
	wood_mat.uv1_scale = Vector3(1.1, 1.1, 1.1)
	wood_mat.roughness = 0.88

	var stone_mat := StandardMaterial3D.new()
	stone_mat.albedo_texture = _resolve_texture(
		override_stone_tex,
		"res://assets/textures/props/mossy_stone.png",
		func() -> Texture2D: return PixelTextures3D.make_mossy_stone_texture()
	)
	stone_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	stone_mat.uv1_triplanar = true
	stone_mat.uv1_scale = Vector3(0.75, 0.75, 0.75)
	stone_mat.roughness = 0.92

	var bark_mat := StandardMaterial3D.new()
	bark_mat.albedo_texture = _resolve_texture(
		override_bark_tex,
		"res://assets/textures/props/tree_bark.png",
		func() -> Texture2D: return PixelTextures3D.make_bark_texture()
	)
	bark_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	bark_mat.albedo_color = Color(0.72, 0.66, 0.58, 1.0)
	bark_mat.roughness = 0.95

	# Low tactical covers inside arena (height <= 0.85m so camera never gets occluded)
	for spot in LOW_COVER_SPOTS:
		var pos: Vector3 = spot[0]
		var kind: StringName = spot[1]
		var yaw: float = float(spot[2])
		var body := StaticBody3D.new()
		body.position = pos
		body.rotation.y = yaw
		add_child(body)

		if kind == &"crate_pair":
			_add_box_part(body, Vector3(-0.32, 0.42, 0.0), Vector3(0.84, 0.84, 0.84), wood_mat)
			_add_box_part(body, Vector3(0.42, 0.31, 0.24), Vector3(0.62, 0.62, 0.62), wood_mat)
			body.set_script(OCCLUDING_PROP_SCRIPT)
			body.setup_occlusion()
		elif kind == &"low_stone":
			_add_box_part(body, Vector3(0.0, 0.36, 0.0), Vector3(1.65, 0.72, 1.15), stone_mat)
			_add_box_part(body, Vector3(-0.55, 0.24, 0.45), Vector3(0.75, 0.48, 0.65), stone_mat)
		else:
			# Low weathered timber barricade
			_add_box_part(body, Vector3(-0.95, 0.40, 0.0), Vector3(0.22, 0.80, 0.22), bark_mat)
			_add_box_part(body, Vector3(0.95, 0.40, 0.0), Vector3(0.22, 0.80, 0.22), bark_mat)
			_add_box_part(body, Vector3(0.0, 0.56, 0.0), Vector3(2.25, 0.18, 0.14), wood_mat)
			_add_box_part(body, Vector3(0.0, 0.28, 0.0), Vector3(2.25, 0.18, 0.14), wood_mat)
			body.set_script(OCCLUDING_PROP_SCRIPT)
			body.setup_occlusion()

	# Old weathered wooden fence surrounding all 4 sides outside +-15.05m for 360-degree views
	var fence_root := Node3D.new()
	fence_root.name = "OldRearFence"
	add_child(fence_root)

	# Perimeter fence collision so player/enemies are physically blocked by the fence line
	var fence_body := StaticBody3D.new()
	fence_body.name = "FenceCollider"
	fence_body.collision_layer = 33
	fence_body.collision_mask = 0
	fence_root.add_child(fence_body)
	var ns_shape := BoxShape3D.new()
	ns_shape.size = Vector3(30.4, 1.4, 0.28)
	for z_col in [-15.05, 15.05]:
		var col := CollisionShape3D.new()
		col.position = Vector3(0.0, 0.7, z_col)
		col.shape = ns_shape
		fence_body.add_child(col)
	var ew_shape := BoxShape3D.new()
	ew_shape.size = Vector3(0.28, 1.4, 30.4)
	for x_col in [-15.05, 15.05]:
		var col := CollisionShape3D.new()
		col.position = Vector3(x_col, 0.7, 0.0)
		col.shape = ew_shape
		fence_body.add_child(col)
	var span_pts := [-14.2, -11.4, -8.6, -5.8, -3.0, -0.2, 2.6, 5.4, 8.2, 11.0, 13.8]
	# North (-Z) and South (+Z) fence lines
	for z_side in [-15.05, 15.05]:
		for i in range(span_pts.size()):
			var px: float = span_pts[i]
			var post := MeshInstance3D.new()
			var pm := BoxMesh.new()
			var ph := 1.05 if i % 2 == 0 else 0.90
			pm.size = Vector3(0.16, ph, 0.16)
			pm.material = bark_mat
			post.mesh = pm
			post.position = Vector3(px, ph * 0.5, z_side)
			post.rotation.z = deg_to_rad(3.2 if i % 3 == 0 else -2.5)
			fence_root.add_child(post)
			if i < span_pts.size() - 1 and (i != 4 or z_side < 0.0):
				var nx: float = span_pts[i + 1]
				for ry in [0.36, 0.72]:
					var rail := MeshInstance3D.new()
					var rm := BoxMesh.new()
					rm.size = Vector3((nx - px) + 0.06, 0.10, 0.09)
					rm.material = wood_mat
					rail.mesh = rm
					rail.position = Vector3((px + nx) * 0.5, ry, z_side)
					rail.rotation.z = deg_to_rad(1.4 if (i % 2 == 0) else -1.2)
					fence_root.add_child(rail)
	# West (-X) and East (+X) fence lines
	for x_side in [-15.05, 15.05]:
		for i in range(span_pts.size()):
			var pz: float = span_pts[i]
			var post := MeshInstance3D.new()
			var pm := BoxMesh.new()
			var ph := 1.02 if i % 2 == 0 else 0.88
			pm.size = Vector3(0.16, ph, 0.16)
			pm.material = bark_mat
			post.mesh = pm
			post.position = Vector3(x_side, ph * 0.5, pz)
			post.rotation.x = deg_to_rad(3.0 if i % 3 == 0 else -2.2)
			fence_root.add_child(post)
			if i < span_pts.size() - 1 and i != 5:
				var nz: float = span_pts[i + 1]
				for ry in [0.36, 0.72]:
					var rail := MeshInstance3D.new()
					var rm := BoxMesh.new()
					rm.size = Vector3(0.09, 0.10, (nz - pz) + 0.06)
					rm.material = wood_mat
					rail.mesh = rm
					rail.position = Vector3(x_side, ry, (pz + nz) * 0.5)
					rail.rotation.x = deg_to_rad(1.3 if (i % 2 == 0) else -1.1)
					fence_root.add_child(rail)

	# 360-degree distant forest hill ridge silhouettes beyond the perimeter treeline
	_ridge_mat = StandardMaterial3D.new()
	_ridge_mat.albedo_color = Color(0.11, 0.15, 0.12, 1.0)
	_ridge_mat.roughness = 0.98
	_ridge_mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED

	var ridge_specs := [
		# North (-Z)
		[Vector3(-22.0, 2.2, -31.0), Vector3(26.0, 5.8, 9.0), 0.12],
		[Vector3(-4.0, 2.8, -34.0), Vector3(30.0, 7.2, 11.0), -0.08],
		[Vector3(19.0, 2.4, -30.5), Vector3(24.0, 6.2, 9.5), -0.14],
		[Vector3(-12.0, 3.8, -41.0), Vector3(34.0, 9.2, 12.0), 0.05],
		[Vector3(12.5, 4.0, -42.0), Vector3(34.0, 9.6, 12.0), -0.06],
		# South (+Z)
		[Vector3(-18.0, 2.4, 31.5), Vector3(26.0, 6.0, 9.5), -0.10],
		[Vector3(2.0, 2.9, 34.5), Vector3(30.0, 7.4, 11.0), 0.08],
		[Vector3(20.0, 2.3, 31.0), Vector3(24.0, 5.8, 9.0), 0.14],
		[Vector3(-6.0, 3.9, 41.5), Vector3(36.0, 9.4, 12.0), -0.04],
		# West (-X)
		[Vector3(-32.0, 2.5, -14.0), Vector3(26.0, 6.2, 9.5), PI * 0.5 + 0.08],
		[Vector3(-33.5, 2.8, 8.0), Vector3(28.0, 7.0, 10.5), PI * 0.5 - 0.10],
		[Vector3(-41.0, 3.9, -2.0), Vector3(36.0, 9.2, 12.0), PI * 0.5],
		# East (+X)
		[Vector3(32.0, 2.4, -12.0), Vector3(26.0, 6.0, 9.5), PI * 0.5 - 0.09],
		[Vector3(33.5, 2.9, 10.0), Vector3(28.0, 7.2, 10.5), PI * 0.5 + 0.07],
		[Vector3(41.0, 3.8, 0.0), Vector3(36.0, 9.0, 12.0), PI * 0.5],
	]
	for spec in ridge_specs:
		var rmi := MeshInstance3D.new()
		var prism := PrismMesh.new()
		prism.left_to_right = 0.5
		prism.size = spec[1]
		prism.material = _ridge_mat
		rmi.mesh = prism
		rmi.position = spec[0]
		rmi.rotation.y = float(spec[2])
		rmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(rmi)


func _add_box_part(parent_body: StaticBody3D, local_pos: Vector3, box_size: Vector3, mat: Material) -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = box_size
	bm.material = mat
	mi.mesh = bm
	mi.position = local_pos
	parent_body.add_child(mi)

	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = box_size
	cs.shape = bs
	cs.position = local_pos
	parent_body.add_child(cs)


func _build_crossed_grass_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)

	var w := 0.44
	var h := 0.64
	var n_up := Vector3(0.0, 1.0, 0.0)

	# Quad 1 (along X axis) + Quad 2 (along Z axis) intersecting cleanly
	var quads := [
		[Vector3(-w, h, 0.0), Vector3(w, h, 0.0), Vector3(w, 0.0, 0.0), Vector3(-w, 0.0, 0.0)],
		[Vector3(0.0, h, -w), Vector3(0.0, h, w), Vector3(0.0, 0.0, w), Vector3(0.0, 0.0, -w)],
	]
	for q in quads:
		var tl: Vector3 = q[0]
		var tr: Vector3 = q[1]
		var br: Vector3 = q[2]
		var bl: Vector3 = q[3]

		st.set_normal(n_up)
		st.set_uv(Vector2(0.0, 0.0))
		st.add_vertex(tl)
		st.set_normal(n_up)
		st.set_uv(Vector2(1.0, 0.0))
		st.add_vertex(tr)
		st.set_normal(n_up)
		st.set_uv(Vector2(1.0, 1.0))
		st.add_vertex(br)

		st.set_normal(n_up)
		st.set_uv(Vector2(0.0, 0.0))
		st.add_vertex(tl)
		st.set_normal(n_up)
		st.set_uv(Vector2(1.0, 1.0))
		st.add_vertex(br)
		st.set_normal(n_up)
		st.set_uv(Vector2(0.0, 1.0))
		st.add_vertex(bl)

	return st.commit()


func _is_valid_grass_spot(wx: float, wz: float, rng: RandomNumberGenerator = null) -> bool:
	var dist_trail := absf(wz - PixelTextures3D.trail_z_at(wx))
	if dist_trail < 2.15:
		return false
	if rng != null and dist_trail < 3.65 and rng.randf() < 0.62:
		return false
	# Keep clear of cover walls, rocks, and tree trunks
	if absf(wx - 0.0) < 2.2 and absf(wz - (-3.5)) < 0.9:
		return false
	if absf(wx - 2.2) < 2.2 and absf(wz - 4.2) < 0.9:
		return false
	if Vector2(wx, wz).distance_to(Vector2(-4.2, 0.5)) < 1.55:
		return false
	if Vector2(wx, wz).distance_to(Vector2(4.8, -1.5)) < 1.55:
		return false
	for spot in LOW_COVER_SPOTS:
		var sp: Vector3 = spot[0]
		if Vector2(wx, wz).distance_to(Vector2(sp.x, sp.z)) < 1.65:
			return false
	for entry in TREE_SPOTS:
		var tp: Vector3 = entry[0]
		if Vector2(wx, wz).distance_to(Vector2(tp.x, tp.z)) < 1.1:
			return false
	return true


func _populate_interactive_grass() -> void:
	var mesh := _build_crossed_grass_mesh()
	var grass_mat := ShaderMaterial.new()
	grass_mat.shader = GRASS_SHADER
	grass_mat.set_shader_parameter(
		"grass_tex",
		_resolve_texture(
			override_grass_tex,
			"res://assets/textures/foliage/tall_grass.png",
			func() -> Texture2D: return PixelTextures3D.make_tall_grass_texture()
		)
	)
	grass_multimesh.material_override = grass_mat

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = mesh

	var rng := RandomNumberGenerator.new()
	rng.seed = 8080
	var transforms: Array[Transform3D] = []
	var colors: Array[Color] = []

	var attempts := 0
	while transforms.size() < GRASS_COUNT and attempts < GRASS_COUNT * 10:
		attempts += 1
		var wx := rng.randf_range(-14.5, 14.5)
		var wz := rng.randf_range(-14.5, 14.5)
		if not _is_valid_grass_spot(wx, wz, rng):
			continue

		var yaw := rng.randf_range(0.0, TAU)
		var sx := rng.randf_range(0.74, 1.08)
		var sy := rng.randf_range(0.36, 0.45)  # Ankle-height grass (~0.23-0.29m, ~15-19% of player height)
		var basis := Basis(Vector3.UP, yaw).scaled(Vector3(sx, sy, sx))
		transforms.append(Transform3D(basis, Vector3(wx, 0.0, wz)))

		var shade := rng.randf_range(0.84, 1.12)
		var warm := rng.randf_range(-0.04, 0.05)
		colors.append(Color(shade + warm, shade, shade - warm * 0.5, 1.0))

	mm.instance_count = transforms.size()
	for i in range(transforms.size()):
		mm.set_instance_transform(i, transforms[i])
		mm.set_instance_color(i, colors[i])

	grass_multimesh.multimesh = mm
	grass_multimesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _apply_atmosphere_preset(preset: int, instant: bool) -> void:
	_current_preset = preset
	var env := world_env.environment
	var sky_mat := env.sky.sky_material as ProceduralSkyMaterial if env.sky else null

	var target_sun_col := Color(1.0, 0.88, 0.68)
	var target_sun_energy := 1.45
	var target_amb_col := Color(0.46, 0.48, 0.42)
	var target_amb_energy := 0.52
	var target_fog_col := Color(0.72, 0.65, 0.54)
	var target_fog_density := 0.011
	var target_sky_top := Color(0.36, 0.48, 0.62)
	var target_ground_bot := Color(0.18, 0.21, 0.16)
	var target_ridge_col := Color(0.13, 0.18, 0.14)

	match preset:
		AtmospherePreset.BERKABUT:
			target_sun_col = Color(0.84, 0.92, 0.94)
			target_sun_energy = 0.85
			target_amb_col = Color(0.55, 0.64, 0.64)
			target_amb_energy = 0.72
			target_fog_col = Color(0.64, 0.72, 0.72)
			target_fog_density = 0.036
			target_sky_top = Color(0.45, 0.54, 0.57)
			target_ground_bot = Color(0.24, 0.30, 0.28)
			target_ridge_col = Color(0.22, 0.28, 0.27)
		AtmospherePreset.MALAM:
			target_sun_col = Color(0.30, 0.40, 0.70)
			target_sun_energy = 0.18
			target_amb_col = Color(0.10, 0.14, 0.24)
			target_amb_energy = 0.22
			target_fog_col = Color(0.06, 0.09, 0.15)
			target_fog_density = 0.020
			target_sky_top = Color(0.02, 0.03, 0.07)
			target_ground_bot = Color(0.03, 0.05, 0.08)
			target_ridge_col = Color(0.04, 0.06, 0.10)

	if instant:
		sun_light.light_color = target_sun_col
		sun_light.light_energy = target_sun_energy
		env.ambient_light_color = target_amb_col
		env.ambient_light_energy = target_amb_energy
		env.fog_light_color = target_fog_col
		env.fog_density = target_fog_density
		if sky_mat:
			sky_mat.sky_top_color = target_sky_top
			sky_mat.sky_horizon_color = target_fog_col
			sky_mat.ground_horizon_color = target_fog_col
			sky_mat.ground_bottom_color = target_ground_bot
		if _ridge_mat:
			_ridge_mat.albedo_color = target_ridge_col
	else:
		if _atmo_tween and _atmo_tween.is_valid():
			_atmo_tween.kill()
		_atmo_tween = create_tween()
		_atmo_tween.set_parallel(true).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		_atmo_tween.tween_property(sun_light, "light_color", target_sun_col, 0.8)
		_atmo_tween.tween_property(sun_light, "light_energy", target_sun_energy, 0.8)
		_atmo_tween.tween_property(env, "ambient_light_color", target_amb_col, 0.8)
		_atmo_tween.tween_property(env, "ambient_light_energy", target_amb_energy, 0.8)
		_atmo_tween.tween_property(env, "fog_light_color", target_fog_col, 0.8)
		_atmo_tween.tween_property(env, "fog_density", target_fog_density, 0.8)
		if sky_mat:
			_atmo_tween.tween_property(sky_mat, "sky_top_color", target_sky_top, 0.8)
			_atmo_tween.tween_property(sky_mat, "sky_horizon_color", target_fog_col, 0.8)
			_atmo_tween.tween_property(sky_mat, "ground_horizon_color", target_fog_col, 0.8)
			_atmo_tween.tween_property(sky_mat, "ground_bottom_color", target_ground_bot, 0.8)
		if _ridge_mat:
			_atmo_tween.tween_property(_ridge_mat, "albedo_color", target_ridge_col, 0.8)

	if player.has_method("set_night_fill_active"):
		player.set_night_fill_active(preset == AtmospherePreset.MALAM)
	if player.has_method("set_atmosphere_mood"):
		player.set_atmosphere_mood(preset, instant)

	AudioManager.play_ambience(preset, 0.0 if instant else 1.1)
	_update_hud_text()


func _on_camera_preset_changed(preset_name: String) -> void:
	if hud and hud.has_method("show_camera_toast"):
		hud.show_camera_toast("KAMERA: %s" % preset_name)


func _on_flashlight_toggled(is_on: bool) -> void:
	_flashlight_on = is_on
	_update_hud_text()


func _on_player_stats_changed(
	hp: int,
	max_hp: int,
	stamina: float,
	max_stamina: float,
	ammo: int,
	mag_size: int,
	reserve: int,
	is_reloading: bool
) -> void:
	if hud and hud.has_method("update_stats"):
		hud.update_stats(hp, max_hp, stamina, max_stamina, ammo, mag_size, reserve, is_reloading)
	_sync_mobile_controls_hud()


func _sync_mobile_controls_hud() -> void:
	if mobile_controls and mobile_controls.visible:
		var ctx: String = str(player.call("get_contextual_crouch_action")) if player.has_method("get_contextual_crouch_action") else "JONGKOK"
		var can_jmp: bool = bool(player.call("can_jump_now")) if player.has_method("can_jump_now") else true
		mobile_controls.update_player_state(
			player.stamina,
			player.dodge_cost,
			player.can_dodge_cooldown(),
			player.ammo,
			player.mag_size,
			player.reserve_ammo,
			player.is_reloading,
			_flashlight_on,
			ctx,
			can_jmp
		)


func _update_hud_text() -> void:
	var p_name := "Sore Cerah"
	if _current_preset == AtmospherePreset.BERKABUT:
		p_name = "Berkabut"
	elif _current_preset == AtmospherePreset.MALAM:
		p_name = "Malam"
	if hud and hud.has_method("set_environment_status"):
		hud.set_environment_status(_flashlight_on, p_name)
	_sync_mobile_controls_hud()


func _on_wave_started(wave_num: int, total_waves: int, title: String, atmosphere_preset: int, is_endless: bool) -> void:
	_apply_atmosphere_preset(atmosphere_preset, wave_num == 1 and not is_endless)
	AudioManager.play_sfx(&"wave_horn", -2.5, false)
	if hud:
		hud.set_wave_info(wave_num, total_waves, is_endless)
		hud.show_banner(title.to_upper(), 2.6)


func _on_wave_cleared(wave_num: int, _next_wave_num: int, intermission_sec: float) -> void:
	if hud:
		hud.show_banner("GELOMBANG %d SELESAI — BERSIAP... (%ds)" % [wave_num, int(ceil(intermission_sec))], 0.0)


func _on_intermission_tick(seconds_left: float, completed_wave: int) -> void:
	if hud:
		hud.show_banner("GELOMBANG %d SELESAI — BERSIAP... (%ds)" % [completed_wave, int(ceil(seconds_left))], 0.0)


func _on_enemy_count_changed(remaining: int, kills: int) -> void:
	if hud:
		hud.set_enemy_stats(remaining, kills)


func _on_player_hit() -> void:
	if hud and hud.has_method("flash_damage_vignette"):
		hud.flash_damage_vignette()


func _on_player_shot_fired() -> void:
	if is_instance_valid(crosshair_hud) and crosshair_hud.has_method("add_recoil_kick"):
		crosshair_hud.add_recoil_kick(9.0)


func _on_player_died() -> void:
	wave_manager.stop_waves()
	_game_state = GameState.GAME_OVER
	pause_menu.can_pause = false
	player.camera_rig.set_orbit_enabled(false)
	_refresh_mobile_controls_visibility()
	AudioManager.play_sfx(&"game_over", -1.0, false)
	get_tree().paused = true
	if hud:
		hud.show_game_over(wave_manager.current_wave_num, wave_manager.total_kills)


func _on_campaign_victory(total_kills: int) -> void:
	_game_state = GameState.VICTORY
	pause_menu.can_pause = false
	player.camera_rig.set_orbit_enabled(false)
	_refresh_mobile_controls_visibility()
	AudioManager.play_sfx(&"victory", -1.0, false)
	get_tree().paused = true
	if hud:
		hud.show_victory(total_kills, player.hp, player.max_hp)


func _on_main_menu_start_requested() -> void:
	if _game_state != GameState.MENU:
		return
	_game_state = GameState.TRANSITION
	pause_menu.can_pause = false
	_refresh_mobile_controls_visibility()
	main_menu.visible = false

	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.kill()
	fade_overlay.color.a = 0.0
	_fade_tween = create_tween()
	_fade_tween.tween_property(fade_overlay, "color:a", 0.42, 0.12)
	_fade_tween.tween_callback(_begin_fresh_gameplay)
	_fade_tween.tween_property(fade_overlay, "color:a", 0.0, 0.16)


func _on_main_menu_training_requested() -> void:
	if _game_state != GameState.MENU:
		return
	_game_state = GameState.TRANSITION
	pause_menu.can_pause = false
	_refresh_mobile_controls_visibility()
	main_menu.visible = false

	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.kill()
	fade_overlay.color.a = 0.0
	_fade_tween = create_tween()
	_fade_tween.tween_property(fade_overlay, "color:a", 0.42, 0.12)
	_fade_tween.tween_callback(_begin_training_mode)
	_fade_tween.tween_property(fade_overlay, "color:a", 0.0, 0.16)


func _begin_fresh_gameplay() -> void:
	is_training_mode = false
	_slow_mo_idx = 0
	Engine.time_scale = 1.0
	get_tree().paused = false
	_clear_arena_entities()
	_apply_atmosphere_preset(AtmospherePreset.SORE_CERAH, true)
	hud.reset_hud()
	hud.set_training_mode(false, 1.0)
	hud.visible = true
	player.reset_for_gameplay()
	player.auto_turntable_enabled = false
	player.set_training_mode(false)
	player.debug_draw_ik = false
	player.camera_rig.set_training_zoom_enabled(false)
	menu_camera.current = false
	player.camera.current = true
	player.sync_initial_aim_and_pose()
	_game_state = GameState.PLAYING
	pause_menu.set_training_mode(false)
	pause_menu.can_pause = true
	player.camera_rig.set_orbit_enabled(true)
	_refresh_mobile_controls_visibility()
	wave_manager.initialize(player, entities_root)


func _begin_training_mode() -> void:
	is_training_mode = true
	_slow_mo_idx = 0
	Engine.time_scale = 1.0
	get_tree().paused = false
	wave_manager.stop_waves()
	wave_manager.reset_idle()
	_clear_arena_entities()
	_apply_atmosphere_preset(AtmospherePreset.SORE_CERAH, true)
	hud.reset_hud()
	hud.set_training_mode(true, 1.0)
	hud.visible = true
	player.reset_for_gameplay()
	player.auto_turntable_enabled = false
	player.set_training_mode(true)
	_refresh_training_tools_hint()
	player.camera_rig.set_training_zoom_enabled(true)
	menu_camera.current = false
	player.camera.current = true
	player.sync_initial_aim_and_pose()
	_game_state = GameState.PLAYING
	pause_menu.set_training_mode(true)
	pause_menu.can_pause = true
	player.camera_rig.set_orbit_enabled(true)
	_refresh_mobile_controls_visibility()


func _on_pause_requested() -> void:
	if _game_state != GameState.PLAYING:
		return
	Engine.time_scale = 1.0
	_slow_mo_idx = 0
	if is_training_mode:
		hud.update_training_timescale(1.0)
	_game_state = GameState.PAUSED
	pause_menu.set_training_mode(is_training_mode)
	pause_menu.can_pause = false
	player.camera_rig.set_orbit_enabled(false)
	_refresh_mobile_controls_visibility()
	get_tree().paused = true
	pause_menu.open_pause()


func _on_pause_training_toggled() -> void:
	pause_menu.close_pause()
	get_tree().paused = false
	if is_training_mode:
		_begin_fresh_gameplay()
	else:
		_begin_training_mode()


func _on_pause_resume_requested() -> void:
	if _game_state != GameState.PAUSED:
		return
	pause_menu.close_pause()
	get_tree().paused = false
	_game_state = GameState.PLAYING
	pause_menu.can_pause = true
	player.camera_rig.set_orbit_enabled(true)
	_refresh_mobile_controls_visibility()
	player.block_fire_briefly(0.22)


func _on_retry_requested() -> void:
	pause_menu.close_pause()
	get_tree().paused = false
	if is_training_mode:
		_begin_training_mode()
	else:
		_begin_fresh_gameplay()


func _on_main_menu_requested() -> void:
	pause_menu.close_pause()
	get_tree().paused = false
	_enter_main_menu(false)


func _on_endless_requested() -> void:
	if hud:
		hud.hide_end_screen()
	get_tree().paused = false
	_game_state = GameState.PLAYING
	pause_menu.can_pause = true
	player.camera_rig.set_orbit_enabled(true)
	_refresh_mobile_controls_visibility()
	player.block_fire_briefly(0.22)
	wave_manager.start_endless_mode()


func _on_quit_requested() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	AudioManager.stop_all()
	get_tree().paused = false
	get_tree().quit()


func _exit_tree() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _on_touch_mode_changed(_touch_active: bool) -> void:
	_refresh_mobile_controls_visibility()


func _update_cursor_and_crosshair_mode() -> void:
	var active_desktop := (_game_state == GameState.PLAYING) and (not get_tree().paused) and (not SettingsManager.is_touch_controls_enabled())
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN if active_desktop else Input.MOUSE_MODE_VISIBLE
	if is_instance_valid(crosshair_hud) and crosshair_hud.has_method("set_crosshair_active"):
		crosshair_hud.set_crosshair_active(active_desktop)


func _refresh_mobile_controls_visibility() -> void:
	var show_touch := (_game_state == GameState.PLAYING) and SettingsManager.is_touch_controls_enabled()
	mobile_controls.set_controls_visible(show_touch)
	player.input_ctrl.set_touch_controls_active(show_touch)
	hud.set_touch_controls_visible(show_touch)
	_sync_mobile_controls_hud()
	_update_cursor_and_crosshair_mode()


func _enter_main_menu(instant: bool) -> void:
	is_training_mode = false
	_slow_mo_idx = 0
	Engine.time_scale = 1.0
	get_tree().paused = false
	_game_state = GameState.MENU
	pause_menu.set_training_mode(false)
	pause_menu.can_pause = false
	pause_menu.close_pause()
	_refresh_mobile_controls_visibility()
	wave_manager.reset_idle()
	_clear_arena_entities()
	hud.reset_hud()
	hud.set_training_mode(false, 1.0)
	hud.visible = false
	player.reset_for_menu()
	player.auto_turntable_enabled = false
	player.set_training_mode(false)
	player.debug_draw_ik = false
	player.camera_rig.set_training_zoom_enabled(false)
	menu_camera.current = true
	_apply_atmosphere_preset(AtmospherePreset.BERKABUT, instant)
	main_menu.open_menu()
	if instant:
		fade_overlay.color.a = 0.0
	else:
		if _fade_tween and _fade_tween.is_valid():
			_fade_tween.kill()
		fade_overlay.color.a = 0.40
		_fade_tween = create_tween()
		_fade_tween.tween_property(fade_overlay, "color:a", 0.0, 0.18)


func spawn_training_spine_brute(spawn_pos: Variant = null) -> Node:
	if not is_instance_valid(entities_root):
		return null
	var pos := Vector3.ZERO
	if spawn_pos is Vector3:
		pos = spawn_pos
	elif is_instance_valid(player):
		var cam_rig_n: CameraRig = player.get("camera_rig")
		var cam_fwd: Vector3 = cam_rig_n.get_horizontal_forward() if is_instance_valid(cam_rig_n) else Vector3.FORWARD
		var base: Vector3 = player.global_position + cam_fwd * 4.2
		pos = Vector3(clampf(base.x, -11.0, 11.0), 0.05, clampf(base.z, -11.0, 11.0))
	var brute := ENEMY_16_SCENE.instantiate() as EnemyBase16
	entities_root.add_child(brute)
	brute.global_position = pos
	brute.setup(SPINE_BRUTE_PROFILE, player)
	return brute


func clear_training_enemies() -> void:
	for node in get_tree().get_nodes_in_group("enemies"):
		if is_instance_valid(node):
			node.queue_free()
	for stain in get_tree().get_nodes_in_group("ground_stains"):
		if is_instance_valid(stain):
			stain.queue_free()


func _clear_arena_entities() -> void:
	for child in entities_root.get_children():
		child.queue_free()
	for grp in ["enemies", "pickups", "ground_stains", "shell_casings", "projectiles"]:
		for node in get_tree().get_nodes_in_group(grp):
			if is_instance_valid(node):
				node.queue_free()
