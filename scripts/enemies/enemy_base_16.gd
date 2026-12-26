class_name EnemyBase16
extends CharacterBody3D
## Generic Modular 16-DIR Enemy Template (BIPED / QUADRUPED).
## Uses a genuine parent-child Node3D pivot hierarchy (Torso -> Shoulder/Hip -> Elbow/Knee),
## camera-relative 16-DIR perspective scaling/tucking on S/N views, upright symmetric slams from front/back,
## dynamic lighting (Night + Flashlight + Eye Glow), Head/Body hitboxes, and collision-safe stop distance.

signal killed(enemy_pos: Vector3, profile_res: Resource)

enum State {
	IDLE = 0,
	PATROL_SHAMBLE = 1,
	CHASE = 2,
	SLAM_WINDUP = 3,
	SLAM_IMPACT = 4,
	SLAM_RECOVER = 5,
	POUNCE_COIL = 6,
	POUNCE_AIR = 7,
	POUNCE_CRASH = 8,
	POUNCE_RECOVER = 9,
	STAGGER = 10,
	DEAD = 11,
}

const STAIN_SCRIPT: Script = preload("res://world/props/GroundStain3D.gd")
const ENEMY_LIT_SHADER: Shader = preload("res://shaders/enemy_hd2d_lit.gdshader")
const MODULAR_PIXEL_SIZE: float = 0.017
const JOINT_OVERLAP_PX: float = 4.5

@export var profile: EnemyProfile
@export var corpse_linger_sec: float = 4.0

var hp: int = 280
var max_hp: int = 280

var _player: Node3D = null
var _state: State = State.IDLE
var _state_timer: float = 0.0
var _state_dur: float = 0.1
var _is_dead: bool = false
var _idle_hold_timer: float = 0.0
var _patrol_dir: Vector3 = Vector3.FORWARD
var _patrol_timer: float = 2.6

# Combat & Pounce tracking
var _slam_cd: float = 0.0
var _pounce_cd: float = 0.0
var _action_dir: Vector3 = Vector3.BACK
var _action_hit_checked: bool = false
var _headshot_stagger_count: int = 0
var _pounce_start_pos: Vector3 = Vector3.ZERO
var _pounce_target_pos: Vector3 = Vector3.ZERO

# Death state
var _death_elapsed: float = 0.0
var _death_pool_spawned: bool = false
var _death_crash_fx_done: bool = false

# 16-DIR camera-relative visual rig state
var _facing_xz: Vector2 = Vector2.DOWN
var _row_9: int = 0
var _flip_9: bool = false
var _breath_phase: float = 0.0
var _gait_phase: float = 0.0
var _gallop_catch_dust_done: bool = false
var _flash_timer: float = 0.0
var _knockback_vel: Vector3 = Vector3.ZERO
var _gravity: float = float(ProjectSettings.get_setting("physics/3d/default_gravity", 9.8))
var _rig_meta: Dictionary = {}
var _px_sz: float = MODULAR_PIXEL_SIZE

# Quadruped limb textures (Near & 80% Far)
var _tex_head: Texture2D
var _tex_torso: Texture2D
var _tex_uarm_near: Texture2D
var _tex_uarm_far: Texture2D
var _tex_farm_near: Texture2D
var _tex_farm_far: Texture2D
var _tex_thigh_near: Texture2D
var _tex_thigh_far: Texture2D
var _tex_shin_near: Texture2D
var _tex_shin_far: Texture2D
var _tex_legs_biped: Texture2D
var _tex_arms_biped: Texture2D
var _tex_arms_far_biped: Texture2D
var _tex_pelvis_biped: Texture2D

var _sprite_mats: Dictionary = {}
var _sprite_tints: Dictionary = {}
var _all_sprites: Array[Sprite3D] = []
var _current_modulate: Color = Color.WHITE
var _shadow_mat: ShaderMaterial = null
var _shadow_mesh: QuadMesh = null

@onready var collision_shape: CollisionShape3D = $CollisionShape3D
@onready var ground_shadow: MeshInstance3D = $GroundShadow
@onready var rig_root: Node3D = $RigRoot

# Parent-Child Pivot Hierarchy
@onready var torso_pivot: Node3D = $RigRoot/TorsoPivot
@onready var neck_pivot: Node3D = $RigRoot/TorsoPivot/NeckPivot
@onready var shoulder_l_pivot: Node3D = $RigRoot/TorsoPivot/ShoulderPivot_L
@onready var elbow_l_pivot: Node3D = $RigRoot/TorsoPivot/ShoulderPivot_L/ElbowPivot_L
@onready var shoulder_r_pivot: Node3D = $RigRoot/TorsoPivot/ShoulderPivot_R
@onready var elbow_r_pivot: Node3D = $RigRoot/TorsoPivot/ShoulderPivot_R/ElbowPivot_R
@onready var hip_l_pivot: Node3D = $RigRoot/TorsoPivot/HipPivot_L
@onready var knee_l_pivot: Node3D = $RigRoot/TorsoPivot/HipPivot_L/KneePivot_L
@onready var hip_r_pivot: Node3D = $RigRoot/TorsoPivot/HipPivot_R
@onready var knee_r_pivot: Node3D = $RigRoot/TorsoPivot/HipPivot_R/KneePivot_R

@onready var legs_sprite: Sprite3D = $RigRoot/LegsSprite
@onready var pelvis_sprite: Sprite3D = $RigRoot/PelvisSprite
@onready var arms_sprite: Sprite3D = $RigRoot/ArmsSprite
@onready var torso_sprite: Sprite3D = $RigRoot/TorsoPivot/TorsoSprite
@onready var head_sprite: Sprite3D = $RigRoot/TorsoPivot/NeckPivot/HeadSprite
@onready var uarm_l_sprite: Sprite3D = $RigRoot/TorsoPivot/ShoulderPivot_L/UpperArmLSprite
@onready var farm_l_sprite: Sprite3D = $RigRoot/TorsoPivot/ShoulderPivot_L/ElbowPivot_L/ForearmLSprite
@onready var uarm_r_sprite: Sprite3D = $RigRoot/TorsoPivot/ShoulderPivot_R/UpperArmRSprite
@onready var farm_r_sprite: Sprite3D = $RigRoot/TorsoPivot/ShoulderPivot_R/ElbowPivot_R/ForearmRSprite
@onready var thigh_l_sprite: Sprite3D = $RigRoot/TorsoPivot/HipPivot_L/ThighLSprite
@onready var shin_l_sprite: Sprite3D = $RigRoot/TorsoPivot/HipPivot_L/KneePivot_L/ShinFootLSprite
@onready var thigh_r_sprite: Sprite3D = $RigRoot/TorsoPivot/HipPivot_R/ThighRSprite
@onready var shin_r_sprite: Sprite3D = $RigRoot/TorsoPivot/HipPivot_R/KneePivot_R/ShinFootRSprite

@onready var head_hitbox: EnemyHitbox = $RigRoot/TorsoPivot/NeckPivot/HeadSprite/HeadHitbox
@onready var body_hitbox: EnemyHitbox = $BodyHitbox
@onready var head_hitbox_shape: CollisionShape3D = $RigRoot/TorsoPivot/NeckPivot/HeadSprite/HeadHitbox/HurtboxShape
@onready var body_hitbox_shape: CollisionShape3D = $BodyHitbox/HurtboxShape

var _dust_fx: CPUParticles3D
var _head_last_world: Vector3 = Vector3(0.0, 0.9, 0.0)
var _torso_last_world: Vector3 = Vector3(0.0, 0.85, 0.0)
var _last_impact_world: Vector3 = Vector3.ZERO


func _ready() -> void:
	add_to_group("enemies")
	_ensure_fx_nodes()
	_setup_hitboxes()
	if ground_shadow and ground_shadow.mesh is QuadMesh:
		_shadow_mesh = (ground_shadow.mesh as QuadMesh).duplicate() as QuadMesh
		ground_shadow.mesh = _shadow_mesh
		if _shadow_mesh.material is ShaderMaterial:
			_shadow_mat = (_shadow_mesh.material as ShaderMaterial).duplicate() as ShaderMaterial
			_shadow_mesh.material = _shadow_mat
	_patrol_dir = Vector3(sin(float(get_instance_id() % 7) * 0.9), 0.0, cos(float(get_instance_id() % 7) * 0.9)).normalized()
	if profile != null:
		_apply_profile()
		_update_visual_rig(0.016)


func setup(enemy_profile: EnemyProfile, target_player: Node3D) -> void:
	profile = enemy_profile
	_bind_player(target_player)
	if is_inside_tree():
		_apply_profile()
		_update_visual_rig(0.016)


func _bind_player(target_player: Node3D) -> void:
	_player = target_player


func _ensure_fx_nodes() -> void:
	if not is_instance_valid(_dust_fx):
		_dust_fx = CPUParticles3D.new()
		_dust_fx.name = "ImpactDustFX"
		_dust_fx.top_level = true
		var mat := StandardMaterial3D.new()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = Color(0.62, 0.56, 0.48, 0.72)
		var sm := SphereMesh.new()
		sm.radius = 0.055; sm.height = 0.11
		sm.radial_segments = 5; sm.rings = 3
		sm.material = mat
		_dust_fx.mesh = sm
		_dust_fx.amount = 10
		_dust_fx.lifetime = 0.36
		_dust_fx.one_shot = true
		_dust_fx.explosiveness = 0.92
		_dust_fx.direction = Vector3(0.0, 0.42, 0.0)
		_dust_fx.spread = 85.0
		_dust_fx.initial_velocity_min = 1.4
		_dust_fx.initial_velocity_max = 3.2
		_dust_fx.gravity = Vector3(0.0, -5.0, 0.0)
		add_child(_dust_fx)


func _setup_hitboxes() -> void:
	head_hitbox.owner_enemy = self
	body_hitbox.owner_enemy = self
	head_hitbox.is_head = true
	body_hitbox.is_head = false


func _apply_profile() -> void:
	max_hp = maxi(1, profile.max_hp)
	hp = max_hp
	_px_sz = MODULAR_PIXEL_SIZE * profile.visual_scale
	head_hitbox.damage_multiplier = profile.headshot_multiplier
	body_hitbox.damage_multiplier = 1.0

	if collision_shape and collision_shape.shape is CapsuleShape3D:
		var cap := (collision_shape.shape as CapsuleShape3D).duplicate() as CapsuleShape3D
		cap.radius = profile.body_radius
		cap.height = profile.body_height
		collision_shape.shape = cap
		collision_shape.position = Vector3(0.0, profile.body_height * 0.5, 0.0)

	if head_hitbox_shape and head_hitbox_shape.shape is SphereShape3D:
		var hs := (head_hitbox_shape.shape as SphereShape3D).duplicate() as SphereShape3D
		hs.radius = profile.hitbox_head_radius
		head_hitbox_shape.shape = hs
		head_hitbox_shape.position = Vector3.ZERO

	if body_hitbox_shape and body_hitbox_shape.shape is CapsuleShape3D:
		var bc := (body_hitbox_shape.shape as CapsuleShape3D).duplicate() as CapsuleShape3D
		bc.radius = profile.hitbox_body_radius
		bc.height = profile.hitbox_body_length
		body_hitbox_shape.shape = bc
		body_hitbox_shape.position = Vector3.ZERO

	var base := profile.parts_folder.rstrip("/")
	_tex_head = _load_tex(base + "/head_9_sheet.png")
	_tex_torso = _load_tex(base + "/torso_9_sheet.png")
	_tex_uarm_near = _load_tex(base + "/upper_arm_9_sheet.png")
	_tex_uarm_far = _load_tex(base + "/upper_arm_far_9_sheet.png")
	_tex_farm_near = _load_tex(base + "/forearm_9_sheet.png")
	_tex_farm_far = _load_tex(base + "/forearm_far_9_sheet.png")
	_tex_thigh_near = _load_tex(base + "/thigh_9_sheet.png")
	_tex_thigh_far = _load_tex(base + "/thigh_far_9_sheet.png")
	_tex_shin_near = _load_tex(base + "/shin_foot_9_sheet.png")
	_tex_shin_far = _load_tex(base + "/shin_foot_far_9_sheet.png")
	_tex_legs_biped = _load_tex(base + "/legs_9_sheet.png")
	_tex_arms_biped = _load_tex(base + "/arms_9_sheet.png")
	_tex_arms_far_biped = _load_tex(base + "/arms_far_9_sheet.png")
	_tex_pelvis_biped = _load_tex(base + "/pelvis_9_sheet.png")

	var meta_path := profile.rig_meta_path if not profile.rig_meta_path.is_empty() else (base + "/rig_sockets_16dir.json")
	if FileAccess.file_exists(meta_path):
		var f := FileAccess.open(meta_path, FileAccess.READ)
		if f:
			var parsed: Variant = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_rig_meta = parsed

	torso_sprite.texture = _tex_torso
	head_sprite.texture = _tex_head
	uarm_l_sprite.texture = _tex_uarm_near
	uarm_r_sprite.texture = _tex_uarm_near
	farm_l_sprite.texture = _tex_farm_near
	farm_r_sprite.texture = _tex_farm_near
	thigh_l_sprite.texture = _tex_thigh_near
	thigh_r_sprite.texture = _tex_thigh_near
	shin_l_sprite.texture = _tex_shin_near
	shin_r_sprite.texture = _tex_shin_near
	legs_sprite.texture = _tex_legs_biped
	arms_sprite.texture = _tex_arms_biped
	pelvis_sprite.texture = _tex_pelvis_biped

	_all_sprites = [
		legs_sprite, pelvis_sprite, torso_sprite, head_sprite, arms_sprite,
		uarm_l_sprite, uarm_r_sprite, farm_l_sprite, farm_r_sprite,
		thigh_l_sprite, thigh_r_sprite, shin_l_sprite, shin_r_sprite,
	]
	_sprite_mats.clear()
	_sprite_tints.clear()
	for sp in _all_sprites:
		sp.hframes = 9
		sp.vframes = 1
		sp.pixel_size = _px_sz
		sp.shaded = true
		sp.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		sp.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		sp.billboard = BaseMaterial3D.BILLBOARD_DISABLED
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var smat := ShaderMaterial.new()
		smat.shader = ENEMY_LIT_SHADER
		if sp.texture != null:
			smat.set_shader_parameter("albedo_tex", sp.texture)
		smat.set_shader_parameter("modulate_color", profile.tint_color)
		if sp == head_sprite and profile.head_glow_eyes:
			smat.set_shader_parameter("eye_glow_enabled", true)
			smat.set_shader_parameter("eye_glow_strength", 1.75)
		sp.material_override = smat
		_sprite_mats[sp.get_instance_id()] = smat
		_sprite_tints[sp.get_instance_id()] = Color.WHITE

	var is_quad := (profile.stance_mode == EnemyProfile.StanceMode.QUADRUPED)
	for sp in [uarm_l_sprite, uarm_r_sprite, farm_l_sprite, farm_r_sprite, thigh_l_sprite, thigh_r_sprite, shin_l_sprite, shin_r_sprite]:
		sp.visible = is_quad
	legs_sprite.visible = not is_quad
	arms_sprite.visible = not is_quad
	pelvis_sprite.visible = (not is_quad) and profile.has_pelvis_part and (_tex_pelvis_biped != null)

	_set_all_modulate(profile.tint_color)

	if _player and is_instance_valid(_player):
		var d := Vector2(_player.global_position.x - global_position.x, _player.global_position.z - global_position.z)
		if d.length_squared() > 0.001:
			_facing_xz = d.normalized()

	_idle_hold_timer = 0.70
	_enter_state(State.IDLE, 0.70)


func _load_tex(path: String) -> Texture2D:
	if ResourceLoader.exists(path):
		return load(path) as Texture2D
	return null


func _physics_process(delta: float) -> void:
	if profile == null:
		return
	if _player == null or not is_instance_valid(_player):
		_bind_player(get_tree().get_first_node_in_group("player") as Node3D)

	_slam_cd = maxf(0.0, _slam_cd - delta)
	_pounce_cd = maxf(0.0, _pounce_cd - delta)

	if _flash_timer > 0.0:
		_flash_timer = maxf(0.0, _flash_timer - delta)
		if _flash_timer <= 0.0 and not _is_dead:
			_set_all_modulate(profile.tint_color)

	if _is_dead:
		_step_death_sequence(delta)
		_update_visual_rig(delta)
		return

	if _state != State.POUNCE_AIR:
		if not is_on_floor():
			velocity.y -= _gravity * delta
		else:
			velocity.y = 0.0

	_knockback_vel = _knockback_vel.move_toward(Vector3.ZERO, delta * 18.0)

	var dist := 999.0
	var dir_to_player := Vector3(_facing_xz.x, 0.0, _facing_xz.y).normalized()
	if _player and is_instance_valid(_player):
		var flat := Vector3(_player.global_position.x - global_position.x, 0.0, _player.global_position.z - global_position.z)
		dist = flat.length()
		if dist > 0.001:
			dir_to_player = flat / dist

	_step_ai_state(delta, dist, dir_to_player)
	if _state != State.POUNCE_AIR:
		# Soft separation guard so SpineBrute never stacks inside Player16 body collider
		if _player and is_instance_valid(_player) and dist < (profile.body_radius + 0.42) and dist > 0.001:
			var push_out := -dir_to_player * 4.0
			velocity.x = push_out.x
			velocity.z = push_out.z
		move_and_slide()
	_update_visual_rig(delta)


func _step_ai_state(delta: float, dist: float, dir_to_player: Vector3) -> void:
	var target_hz_vel := Vector3.ZERO
	var player_alive := _player != null and is_instance_valid(_player) and (not bool(_player.get("_is_dead")))
	var stop_dist := maxf(profile.attack_stop_distance, profile.body_radius + 0.65)

	match _state:
		State.IDLE:
			target_hz_vel = Vector3.ZERO
			if _idle_hold_timer > 0.0:
				_idle_hold_timer -= delta
			elif player_alive and dist <= profile.detection_radius:
				_enter_state(State.CHASE)
				return
			elif _state_timer > 0.0:
				_state_timer -= delta
				if _state_timer <= 0.0:
					_enter_state(State.PATROL_SHAMBLE, randf_range(2.4, 3.8))

		State.PATROL_SHAMBLE:
			if player_alive and dist <= profile.detection_radius:
				_enter_state(State.CHASE)
				return
			_patrol_timer -= delta
			if absf(global_position.x) > 10.5 or absf(global_position.z) > 10.5:
				_patrol_dir = Vector3(-global_position.x, 0.0, -global_position.z).normalized()
			var steer_p := _compute_steering(_patrol_dir)
			_turn_toward(steer_p, delta * 4.2)
			target_hz_vel = steer_p * profile.patrol_speed
			if _patrol_timer <= 0.0:
				_patrol_dir = _patrol_dir.rotated(Vector3.UP, randf_range(-1.4, 1.4)).normalized()
				_patrol_timer = randf_range(2.2, 3.6)
				_enter_state(State.IDLE, randf_range(1.2, 2.0))

		State.CHASE:
			if not player_alive or dist > profile.lose_interest_radius:
				_enter_state(State.IDLE, 1.4)
				return
			_turn_toward(dir_to_player, delta * 9.5)
			if dist <= profile.slam_range and _slam_cd <= 0.0:
				_action_dir = dir_to_player
				_action_hit_checked = false
				_play_sfx(&"enemy_growl", -4.2)
				_enter_state(State.SLAM_WINDUP, profile.slam_windup)
			elif dist >= profile.pounce_min_range and dist <= profile.pounce_max_range and _pounce_cd <= 0.0 and _has_clear_los_to_player():
				_action_dir = dir_to_player
				_action_hit_checked = false
				_pounce_start_pos = global_position
				_pounce_target_pos = _compute_pounce_landing(_player.global_position)
				_play_sfx(&"enemy_growl", -3.2)
				_enter_state(State.POUNCE_COIL, profile.pounce_coil_time)
			elif dist > stop_dist:
				var steer_c := _compute_steering(dir_to_player)
				var g_t := fposmod(_gait_phase / TAU, 1.0)
				var stride_mult := 1.42 if (g_t >= 0.25 and g_t <= 0.65) else 0.68
				target_hz_vel = steer_c * (profile.move_speed * stride_mult)
			else:
				# Stopped cleanly in front of Player16 (wait for slam cooldown without pushing into Player16!)
				target_hz_vel = Vector3.ZERO

		State.SLAM_WINDUP:
			_action_dir = dir_to_player
			_turn_toward(_action_dir, delta * 8.5)
			target_hz_vel = Vector3.ZERO
			_state_timer -= delta
			if _state_timer <= 0.0:
				_slam_cd = profile.slam_cooldown
				_action_hit_checked = false
				_enter_state(State.SLAM_IMPACT, profile.slam_duration)

		State.SLAM_IMPACT:
			# Stop forward push once inside attack_stop_distance so smash never enters Player16!
			target_hz_vel = _action_dir * 1.8 if dist > stop_dist else Vector3.ZERO
			_state_timer -= delta
			if not _action_hit_checked and _state_timer <= profile.slam_duration * 0.35:
				_action_hit_checked = true
				_trigger_slam_impact_fx(false)
				_apply_aoe_damage(profile.slam_damage, profile.slam_radius)
			if _state_timer <= 0.0:
				_enter_state(State.SLAM_RECOVER, profile.slam_recovery)

		State.SLAM_RECOVER:
			target_hz_vel = Vector3.ZERO
			_state_timer -= delta
			if _state_timer <= 0.0:
				_enter_state(State.CHASE)

		State.POUNCE_COIL:
			if player_alive:
				_action_dir = dir_to_player
				_turn_toward(_action_dir, delta * 12.0)
				_pounce_target_pos = _compute_pounce_landing(_player.global_position)
			target_hz_vel = Vector3.ZERO
			_state_timer -= delta
			if _state_timer <= 0.0:
				_pounce_cd = profile.pounce_cooldown
				_pounce_start_pos = global_position
				_action_hit_checked = false
				_play_sfx(&"dodge", -3.0)
				_enter_state(State.POUNCE_AIR, profile.pounce_air_time)

		State.POUNCE_AIR:
			_state_timer -= delta
			var air_p := clampf(1.0 - (_state_timer / maxf(profile.pounce_air_time, 0.05)), 0.0, 1.0)
			var xz_p := _pounce_start_pos.lerp(_pounce_target_pos, air_p)
			var jump_arc := sin(air_p * PI) * 1.45
			global_position = Vector3(xz_p.x, _pounce_start_pos.y + jump_arc, xz_p.z)
			velocity = Vector3.ZERO
			if _state_timer <= 0.0:
				global_position = Vector3(_pounce_target_pos.x, _pounce_start_pos.y, _pounce_target_pos.z)
				_enter_state(State.POUNCE_CRASH, profile.pounce_crash_time)

		State.POUNCE_CRASH:
			target_hz_vel = _action_dir * 2.0 if dist > stop_dist else Vector3.ZERO
			_state_timer -= delta
			if not _action_hit_checked and _state_timer <= profile.pounce_crash_time * 0.45:
				_action_hit_checked = true
				_trigger_slam_impact_fx(true)
				_apply_aoe_damage(profile.pounce_damage, profile.pounce_aoe_radius)
			if _state_timer <= 0.0:
				_enter_state(State.POUNCE_RECOVER, profile.pounce_recovery_time)

		State.POUNCE_RECOVER:
			target_hz_vel = Vector3.ZERO
			_state_timer -= delta
			if _state_timer <= 0.0:
				_enter_state(State.CHASE)

		State.STAGGER:
			target_hz_vel = -_action_dir * 1.2
			_state_timer -= delta
			if _state_timer <= 0.0:
				_enter_state(State.CHASE)

	if _state != State.POUNCE_AIR:
		var accel := 22.0 if (_state == State.CHASE and dist <= stop_dist) else (18.0 if _state == State.CHASE else 12.0)
		velocity.x = move_toward(velocity.x, target_hz_vel.x + _knockback_vel.x, accel * delta)
		velocity.z = move_toward(velocity.z, target_hz_vel.z + _knockback_vel.z, accel * delta)


func _enter_state(next_st: State, timer_val: float = 0.0) -> void:
	_state = next_st
	_state_timer = timer_val
	_state_dur = maxf(timer_val, 0.05)


func _compute_pounce_landing(player_pos: Vector3) -> Vector3:
	var raw := Vector3(player_pos.x, global_position.y, player_pos.z) - global_position
	raw.y = 0.0
	var d := raw.length()
	var dir_n := raw / d if d > 0.01 else Vector3(_facing_xz.x, 0.0, _facing_xz.y).normalized()
	var stop_buf := maxf(profile.attack_stop_distance, profile.body_radius + 0.85)
	var clamped_d := clampf(d - stop_buf, 0.0, profile.pounce_max_range)
	var dest := global_position + dir_n * clamped_d
	var space := get_world_3d().direct_space_state
	if space != null and clamped_d > 0.05:
		var from_pt := global_position + Vector3(0.0, 0.65, 0.0)
		var q := PhysicsRayQueryParameters3D.create(from_pt, dest + Vector3(0.0, 0.65, 0.0), 65, [get_rid()])
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			var hp_pt: Vector3 = hit["position"]
			dest = hp_pt - dir_n * maxf(0.85, profile.body_radius)
	dest.x = clampf(dest.x, -13.5, 13.5)
	dest.z = clampf(dest.z, -13.5, 13.5)
	dest.y = 0.05
	return dest


func _turn_toward(dir_3d: Vector3, weight: float) -> void:
	var target_xz := Vector2(dir_3d.x, dir_3d.z)
	if target_xz.length_squared() < 0.0001:
		return
	target_xz = target_xz.normalized()
	var ang := _facing_xz.angle_to(target_xz)
	_facing_xz = _facing_xz.rotated(ang * clampf(weight, 0.0, 1.0)).normalized()


func _has_clear_los_to_player() -> bool:
	if _player == null or not is_instance_valid(_player):
		return false
	var space := get_world_3d().direct_space_state
	if space == null:
		return true
	var from_pt := global_position + Vector3(0.0, 0.85, 0.0)
	var to_pt := _player.global_position + Vector3(0.0, 0.85, 0.0)
	var q := PhysicsRayQueryParameters3D.create(from_pt, to_pt, 65, [get_rid(), _player.get_rid()])
	return space.intersect_ray(q).is_empty()


func _apply_aoe_damage(amount: int, radius: float) -> void:
	if _player == null or not is_instance_valid(_player):
		return
	var impact_xz := Vector2(_last_impact_world.x, _last_impact_world.z)
	if impact_xz.length_squared() < 0.001:
		impact_xz = Vector2(global_position.x, global_position.z)
	var p_xz := Vector2(_player.global_position.x, _player.global_position.z)
	var center_xz := Vector2(global_position.x, global_position.z)
	if p_xz.distance_to(impact_xz) <= radius or p_xz.distance_to(center_xz) <= radius * 0.85:
		_try_deal_player_damage(amount)


func _try_deal_player_damage(amount: int) -> void:
	if _player == null or not is_instance_valid(_player):
		return
	if _player.has_method("is_dodging") and bool(_player.call("is_dodging")):
		return
	var d_iframe: Variant = _player.get("_dodge_iframe_timer")
	if d_iframe != null and float(d_iframe) > 0.0:
		return
	if _player.has_method("take_damage"):
		_player.take_damage(amount)


func receive_hitbox_damage(
	amount: int,
	hit_dir: Vector3,
	knockback_force: float,
	is_head: bool,
	multiplier: float,
	hit_world_pos: Vector3
) -> void:
	if _is_dead:
		return
	var dmg := maxi(1, int(round(float(amount) * multiplier)))
	hp = maxi(0, hp - dmg)

	_flash_timer = 0.09
	_set_all_modulate(Color(2.5, 2.2, 2.2, 1.0) if is_head else Color(2.0, 1.7, 1.7, 1.0))
	_spawn_hit_blood(hit_world_pos, is_head)
	_play_sfx(&"enemy_hit", -5.5)

	var flat_dir := Vector3(hit_dir.x, 0.0, hit_dir.z)
	if flat_dir.length_squared() > 0.001:
		var kb_mult := 0.85 if is_head else 0.22
		_knockback_vel = flat_dir.normalized() * (knockback_force * kb_mult)

	if hp <= 0:
		_die()
		return

	if is_head:
		_headshot_stagger_count += 1
		if _headshot_stagger_count >= maxi(1, profile.stagger_headshots_required):
			_headshot_stagger_count = 0
			if _state != State.POUNCE_AIR:
				_action_dir = Vector3(_facing_xz.x, 0.0, _facing_xz.y).normalized()
				_play_sfx(&"enemy_growl", -3.0)
				_enter_state(State.STAGGER, profile.stagger_duration)
	elif _state == State.IDLE or _state == State.PATROL_SHAMBLE:
		_enter_state(State.CHASE)


func _die() -> void:
	if _is_dead:
		return
	_is_dead = true
	_state = State.DEAD
	_death_elapsed = 0.0
	_death_pool_spawned = false
	_death_crash_fx_done = false

	if is_instance_valid(collision_shape):
		collision_shape.set_deferred("disabled", true)
	if is_instance_valid(head_hitbox_shape):
		head_hitbox_shape.set_deferred("disabled", true)
	if is_instance_valid(body_hitbox_shape):
		body_hitbox_shape.set_deferred("disabled", true)
	head_hitbox.collision_layer = 0
	body_hitbox.collision_layer = 0
	collision_layer = 0

	velocity = Vector3.ZERO
	_play_sfx(&"enemy_die", -1.8)
	_spawn_hit_blood(_head_last_world, true)
	_spawn_hit_blood(_torso_last_world, true)
	killed.emit(global_position, profile)


func _step_death_sequence(delta: float) -> void:
	_death_elapsed += delta
	if _death_elapsed >= 0.45 and not _death_crash_fx_done:
		_death_crash_fx_done = true
		_emit_dust_at(Vector3(_torso_last_world.x, 0.05, _torso_last_world.z), true)

	if _death_elapsed >= 0.60 and not _death_pool_spawned:
		_death_pool_spawned = true
		var pool_pt := (_torso_last_world + _head_last_world) * 0.5
		_spawn_ground_stain(Vector3(pool_pt.x, 0.014, pool_pt.z))

	var collapse_dur := 0.85
	var linger_end := collapse_dur + corpse_linger_sec
	var fade_dur := 0.65
	if _death_elapsed >= linger_end:
		var a := clampf(1.0 - (_death_elapsed - linger_end) / fade_dur, 0.0, 1.0)
		var col := profile.tint_color
		col.a = a
		_set_all_modulate(col)
		if _shadow_mat:
			_shadow_mat.set_shader_parameter("shadow_alpha", 0.42 * a)
		if _death_elapsed >= linger_end + fade_dur:
			queue_free()


func _compute_steering(desired_dir: Vector3) -> Vector3:
	var space := get_world_3d().direct_space_state
	if space == null:
		return desired_dir
	var origin := global_position + Vector3(0.0, 0.55, 0.0)
	var test_angles := [0.0, 0.52, -0.52, 0.95, -0.95, 1.35, -1.35]
	var probe_dist := profile.body_radius + 0.95
	for ang in test_angles:
		var cand := desired_dir.rotated(Vector3.UP, ang).normalized()
		var q := PhysicsRayQueryParameters3D.create(origin, origin + cand * probe_dist, 65, [get_rid()])
		if space.intersect_ray(q).is_empty():
			return cand
	return desired_dir


# =========================================================================
# 3D-TO-2D 16-DIR HIERARCHICAL PIVOT RIG & FK/IK ANIMATOR
# =========================================================================
func _smooth_step(u: float) -> float:
	var c := clampf(u, 0.0, 1.0)
	return c * c * (3.0 - 2.0 * c)


func _fk_arm_3d(sh_3d: Vector3, uarm_cw_deg: float, farm_cw_deg: float, l1: float, l2: float, elb_z: float, hand_z: float) -> Array[Vector3]:
	var ur := deg_to_rad(uarm_cw_deg)
	var fr := deg_to_rad(farm_cw_deg)
	var elb := Vector3(sh_3d.x - l1 * sin(ur), sh_3d.y - l1 * cos(ur), elb_z)
	var hand := Vector3(elb.x - l2 * sin(fr), elb.y - l2 * cos(fr), hand_z)
	return [elb, hand]


func _solve_2bone_sagittal_3d(root_3d: Vector3, target_3d: Vector3, l1: float, l2: float, bend_fwd_sign: float, lat_mid_offset: float = 0.0) -> Array[Vector3]:
	var vx := target_3d.x - root_3d.x
	var vy := target_3d.y - root_3d.y
	var eff_d := sqrt(vx * vx + vy * vy)
	var max_d := maxf(6.0, l1 + l2 - 0.5)
	var min_d := absf(l1 - l2) + 2.0
	var tx := target_3d.x
	var ty := target_3d.y
	if eff_d < 0.001:
		vx = 0.0; vy = -min_d; eff_d = min_d
	elif eff_d > max_d:
		var sc := max_d / eff_d
		vx *= sc; vy *= sc; eff_d = max_d
		tx = root_3d.x + vx; ty = root_3d.y + vy
	elif eff_d < min_d:
		var sc := min_d / eff_d
		vx *= sc; vy *= sc; eff_d = min_d
		tx = root_3d.x + vx; ty = root_3d.y + vy

	var cos_a := clampf((l1 * l1 + eff_d * eff_d - l2 * l2) / maxf(0.001, 2.0 * l1 * eff_d), -1.0, 1.0)
	var ang_a := acos(cos_a)
	var base_ang := atan2(vy, vx)
	var c1 := Vector2(root_3d.x + l1 * cos(base_ang + ang_a), root_3d.y + l1 * sin(base_ang + ang_a))
	var c2 := Vector2(root_3d.x + l1 * cos(base_ang - ang_a), root_3d.y + l1 * sin(base_ang - ang_a))
	var mid_x := (root_3d.x + tx) * 0.5
	var j: Vector2
	if bend_fwd_sign >= 0.0:
		j = c1 if (c1.x - mid_x) >= (c2.x - mid_x) else c2
	else:
		j = c1 if (c1.x - mid_x) <= (c2.x - mid_x) else c2
	return [Vector3(j.x, j.y, (root_3d.z + target_3d.z) * 0.5 + lat_mid_offset), Vector3(tx, ty, target_3d.z)]


func _get_part_geometry(part: String, row_9: int, flip: bool) -> Dictionary:
	var parts_dict: Dictionary = _rig_meta.get("parts", {})
	var pinfo: Dictionary = parts_dict.get(part, {})
	var cols: Array = pinfo.get("cols", [])
	var cw := int(pinfo.get("cell_w", 64))
	var ch := int(pinfo.get("cell_h", 64))
	var bx0 := 4; var by0 := 4; var bx1 := cw - 4; var by1 := ch - 4
	if row_9 >= 0 and row_9 < cols.size():
		var col_d: Dictionary = cols[row_9]
		cw = int(col_d.get("cell_w", cw))
		ch = int(col_d.get("cell_h", ch))
		var bb: Array = col_d.get("bbox", [])
		if bb.size() >= 4:
			bx0 = int(bb[0]); by0 = int(bb[1]); bx1 = int(bb[2]); by1 = int(bb[3])

	var cx := float(bx0 + bx1) * 0.5
	var cy := float(by0 + by1) * 0.5
	var px := cx
	var py := cy
	var rest_deg := 0.0
	var blen := 40.0
	var root_overlap_y := 0.0

	if part == "torso":
		blen = 50.0
	elif part == "head":
		const HEAD_BIAS_X: Array[float] = [0.0, -2.0, -3.5, -4.5, -5.0, -4.0, -3.0, -1.5, 0.0]
		px = cx + HEAD_BIAS_X[clampi(row_9, 0, 8)]
		py = float(by1 - 6)
		blen = 28.0
	elif part == "upper_arm":
		# Pivot at upper shoulder ball end (~6.5px into rounded Torso shoulder cap so overhead rotation stays locked)
		py = float(by0 + 6.5)
		blen = maxf(6.0, float(by1 - 4) - py)
		root_overlap_y = 0.0
	elif part == "forearm":
		var fx := cx
		var fy := float(by1 - 3)
		if row_9 == 0 or row_9 == 8:
			py = float(by0 + 7)
		else:
			px = float(bx0 + 10)
			py = float(by0 + 9)
			fx = float(bx1 - 10)
			fy = float(by1 - 4)
		rest_deg = rad_to_deg(atan2(-(fx - px), fy - py))
		blen = maxf(6.0, Vector2(fx - px, fy - py).length())
		root_overlap_y = JOINT_OVERLAP_PX
	elif part == "thigh":
		# Pivot centered at the upper hip joint (~6.5px below top rim -> ~6.5px overlap inside Torso hip socket)
		var kx := cx
		var ky := float(by1 - 5)
		if row_9 == 0 or row_9 == 8:
			py = float(by0 + 6.5)
		else:
			var side_col_w := sin(float(row_9) * PI / 8.0)
			px = lerpf(cx, float(bx0 + 10.5), side_col_w)
			py = float(by0 + 6.5)
			kx = float(bx1 - 7)
			ky = float(by1 - 5)
		rest_deg = rad_to_deg(atan2(-(kx - px), ky - py))
		blen = maxf(6.0, Vector2(kx - px, ky - py).length())
		root_overlap_y = 0.0
	else: # shin_foot
		var fx := cx
		var fy := float(by1 - 3)
		if row_9 == 0 or row_9 == 8:
			py = float(by0 + 7)
		else:
			px = float(bx0 + 12)
			py = float(by0 + 7)
			fx = float(bx0 + 15)
			fy = float(by1 - 2)
		rest_deg = rad_to_deg(atan2(-(fx - px), fy - py))
		blen = maxf(6.0, Vector2(fx - px, fy - py).length())
		root_overlap_y = JOINT_OVERLAP_PX

	var ox := float(cw) * 0.5 - px
	# Shift sprite +5px into its parent socket along local +Y so fast gallop/slam never shows joint gaps
	var oy := (py - float(ch) * 0.5) + root_overlap_y
	if flip:
		ox = -ox
		rest_deg = -rest_deg
	return {
		"offset": Vector2(ox, oy),
		"rest_deg": rest_deg,
		"len_px": blen,
	}


func _update_visual_rig(delta: float) -> void:
	if profile == null:
		return
	var cam := get_viewport().get_camera_3d()
	var cam_fwd := Vector3.FORWARD
	var cam_right := Vector3.RIGHT
	var cam_pos := global_position + Vector3(0.0, 2.5, 6.0)
	var cam_basis := Basis.IDENTITY
	if cam:
		cam_pos = cam.global_position
		var b := cam.global_transform.basis
		var cf := Vector3(-b.z.x, 0.0, -b.z.z)
		if cf.length_squared() > 0.0001:
			cam_fwd = cf.normalized()
		var cr := Vector3(b.x.x, 0.0, b.x.z)
		if cr.length_squared() > 0.0001:
			cam_right = cr.normalized()
		cam_basis = Basis(cam_right, Vector3.UP, -cam_fwd)

	var face_3d := Vector3(_facing_xz.x, 0.0, _facing_xz.y).normalized()
	if face_3d.length_squared() < 0.0001:
		face_3d = Vector3.BACK
	var body_right := face_3d.cross(Vector3.UP).normalized()
	if body_right.length_squared() < 0.0001:
		body_right = Vector3.RIGHT

	var fwd_dot := face_3d.dot(cam_fwd)
	var side_dot := face_3d.dot(cam_right)
	var ang := rad_to_deg(atan2(absf(side_dot), -fwd_dot))
	var cand := clampi(int(round(ang / 22.5)), 0, 8)
	if cand != _row_9:
		if absf(ang - float(_row_9) * 22.5) > 15.25:
			_row_9 = cand
	if _row_9 > 0 and _row_9 < 8:
		if _flip_9 and side_dot > 0.05:
			_flip_9 = false
		elif (not _flip_9) and side_dot < -0.05:
			_flip_9 = true
	else:
		_flip_9 = false

	var side_w := absf(side_dot)
	_breath_phase += delta * (TAU / 1.60)
	if _state == State.CHASE:
		var prev_p := fposmod(_gait_phase / TAU, 1.0)
		_gait_phase += delta * (TAU / 0.72)
		var cur_p := fposmod(_gait_phase / TAU, 1.0)
		if cur_p < prev_p:
			_gallop_catch_dust_done = false
		if not _gallop_catch_dust_done and cur_p >= 0.78:
			_gallop_catch_dust_done = true
			_emit_dust_at(global_position + face_3d * 0.95, false)
	elif _state == State.PATROL_SHAMBLE:
		_gait_phase += delta * (TAU / 1.15)
	else:
		_gait_phase = lerpf(_gait_phase, 0.0, clampf(delta * 8.0, 0.0, 1.0))

	if profile.stance_mode == EnemyProfile.StanceMode.BIPED:
		_update_biped_fallback(cam_pos, cam_fwd, cam_basis, face_3d)
		return

	_update_quadruped_rig(cam_pos, cam_fwd, cam_right, cam_basis, face_3d, body_right, fwd_dot, side_dot, side_w)


func _update_quadruped_rig(
	cam_pos: Vector3,
	cam_fwd: Vector3,
	cam_right: Vector3,
	cam_basis: Basis,
	face_3d: Vector3,
	body_right: Vector3,
	fwd_dot: float,
	side_dot: float,
	side_w: float
) -> void:
	const L_UARM := 30.0
	const L_FARM := 44.0
	const L_THIGH := 31.0
	const L_SHIN := 35.0

	# Camera-relative front/back vs lateral weights (synced 1:1 to rig_sockets_16dir.json v7)
	var fwd_w := -fwd_dot  # +1 facing S (toward camera), 0 E/W, -1 facing N (away)
	var front_back_w := 1.0 - smoothstep(0.0, 0.82, side_w)
	var oblique_w := 1.0 - side_w * side_w
	var sym_sn_w := smoothstep(0.55, 1.0, oblique_w)
	var front_view_w := clampf(fwd_w, 0.0, 1.0) * (1.0 - smoothstep(0.12, 0.76, side_w))

	var sh_lat := lerpf(17.0, 25.0, front_back_w)
	if _state == State.SLAM_WINDUP or _state == State.POUNCE_AIR:
		sh_lat = lerpf(sh_lat, 22.5, front_back_w)
	var hip_lat := lerpf(14.5, 11.0, oblique_w)
	var hand_lat := lerpf(22.0, 35.0, front_back_w)
	var foot_lat := lerpf(18.5, 11.5, oblique_w)
	var elbow_flare := 6.5 * front_back_w
	var ene_paw_drop := -2.0 if (_row_9 == 5 or _row_9 == 6) else 0.0
	var foot_persp_lift := 6.5 * oblique_w * maxf(0.0, fwd_w)

	var body_cx := 0.0
	var body_cy := 52.0
	var torso_pitch_deg := -3.0
	var head_pitch_deg := -8.0
	var torso_sx := 1.0
	var torso_sy := 1.0
	var limbs_limp_roll := 0.0

	var hand_r_3d := Vector3(48.0 + 24.0 * side_w, lerpf(2.5, 2.75, sym_sn_w) + ene_paw_drop, hand_lat)
	var hand_l_3d := Vector3(48.0 - 20.0 * side_w, lerpf(3.0, 2.75, sym_sn_w) + 7.0 * side_w + ene_paw_drop, -hand_lat)
	var foot_near_x := lerpf(lerpf(-70.0, -24.0, oblique_w), -24.0, sym_sn_w)
	var foot_far_x := lerpf(lerpf(-22.0, -24.0, oblique_w), -24.0, sym_sn_w)
	var foot_near_y := 4.5 + foot_persp_lift
	var foot_far_y := 4.0 + foot_persp_lift
	if fwd_w >= 0.0:
		foot_near_y = lerpf(foot_near_y, 7.0, sym_sn_w)
		foot_far_y = lerpf(foot_far_y, 7.0, sym_sn_w)
	else:
		foot_near_x = lerpf(lerpf(-70.0, -40.0, oblique_w), -40.0, sym_sn_w)
		foot_far_x = lerpf(lerpf(-22.0, -40.0, oblique_w), -40.0, sym_sn_w)
		foot_near_y = lerpf(4.5 + foot_persp_lift, 4.2, sym_sn_w)
		foot_far_y = lerpf(4.0 + foot_persp_lift, 4.2, sym_sn_w)
	var foot_r_3d := Vector3(foot_near_x, foot_near_y, foot_lat)
	var foot_l_3d := Vector3(foot_far_x, foot_far_y, -foot_lat)

	if side_dot < -0.05:
		var hr := hand_r_3d; var hl := hand_l_3d
		hand_r_3d = Vector3(hl.x, hl.y, -hl.z)
		hand_l_3d = Vector3(hr.x, hr.y, -hr.z)
		var fr := foot_r_3d; var fl := foot_l_3d
		foot_r_3d = Vector3(fl.x, fl.y, -fl.z)
		foot_l_3d = Vector3(fr.x, fr.y, -fr.z)

	var shadow_scale_x := 1.0
	var shadow_scale_y := 1.0
	var use_fk_arms := false
	var exact_arm_bone := false
	var fk_uarm_r := -40.0; var fk_farm_r := -76.0
	var fk_uarm_l := -34.0; var fk_farm_l := -68.0
	var fk_elb_z_r := hand_lat; var fk_hand_z_r := hand_lat
	var fk_elb_z_l := -hand_lat; var fk_hand_z_l := -hand_lat

	if _is_dead:
		var dt := _death_elapsed
		if dt < 0.22:
			var u := _smooth_step(dt / 0.22)
			body_cx = lerpf(0.0, -14.0, u)
			body_cy = lerpf(52.0, 56.0, u)
			torso_pitch_deg = lerpf(-3.0, 22.0, u)
			head_pitch_deg = lerpf(-8.0, 26.0, u)
			foot_r_3d = Vector3(-46.0, 4.5 + foot_persp_lift, foot_lat)
			foot_l_3d = Vector3(-32.0, 4.0 + foot_persp_lift, -foot_lat)
			hand_r_3d = Vector3(42.0, lerpf(2.5, 20.0, u), hand_lat)
			hand_l_3d = Vector3(36.0, lerpf(3.0, 18.0, u), -hand_lat)
		elif dt < 0.72:
			var u := _smooth_step((dt - 0.22) / 0.50)
			body_cx = lerpf(-14.0, 4.0, u)
			body_cy = lerpf(56.0, 18.0, u)
			torso_pitch_deg = lerpf(22.0, -12.0, u)
			head_pitch_deg = lerpf(26.0, -24.0, u)
			limbs_limp_roll = u * 0.55
			foot_r_3d = Vector3(-54.0, 2.0 + foot_persp_lift * 0.4, foot_lat)
			foot_l_3d = Vector3(-34.0, 2.0 + foot_persp_lift * 0.4, -foot_lat)
			hand_r_3d = Vector3(58.0, 2.0, hand_lat)
			hand_l_3d = Vector3(46.0, 2.0, -hand_lat)
			shadow_scale_x = lerpf(1.0, 1.26, u)
			shadow_scale_y = lerpf(1.0, 1.32, u)
		else:
			body_cx = 4.0; body_cy = 18.0
			torso_pitch_deg = -12.0; head_pitch_deg = -24.0
			limbs_limp_roll = 0.55
			foot_r_3d = Vector3(-54.0, 2.0 + foot_persp_lift * 0.4, foot_lat)
			foot_l_3d = Vector3(-34.0, 2.0 + foot_persp_lift * 0.4, -foot_lat)
			hand_r_3d = Vector3(58.0, 2.0, hand_lat)
			hand_l_3d = Vector3(46.0, 2.0, -hand_lat)
			shadow_scale_x = 1.26; shadow_scale_y = 1.32

	elif _state == State.IDLE:
		var b := sin(_breath_phase)
		body_cy = 52.0 + b * 2.2
		torso_pitch_deg = -3.0 + b * 2.4
		head_pitch_deg = -8.0 + sin(_breath_phase - 0.35) * 4.0
		torso_sx = 1.0 + b * 0.02
		torso_sy = 1.0 + b * 0.028

	elif _state == State.PATROL_SHAMBLE:
		var pw := sin(_gait_phase)
		var pa := absf(pw)
		body_cy = 51.0 + pa * 2.6
		torso_pitch_deg = -3.0 + pw * 3.2
		head_pitch_deg = -8.0 + pw * 4.0
		hand_r_3d = Vector3(62.0 * side_w + 48.0 * (1.0 - side_w) + pw * 12.0, 2.5 + maxf(0.0, pw) * 7.0, hand_lat)
		hand_l_3d = Vector3(42.0 * side_w + 48.0 * (1.0 - side_w) - pw * 12.0, 2.5 + maxf(0.0, -pw) * 7.0, -hand_lat)
		foot_r_3d = Vector3(-58.0 * side_w - 42.0 * (1.0 - side_w) - pw * 11.0, 4.0 + foot_persp_lift + maxf(0.0, -pw) * 6.0, foot_lat)
		foot_l_3d = Vector3(-34.0 * side_w - 42.0 * (1.0 - side_w) + pw * 11.0, 4.0 + foot_persp_lift + maxf(0.0, pw) * 6.0, -foot_lat)

	elif _state == State.CHASE:
		exact_arm_bone = true
		var t := fposmod(_gait_phase / TAU, 1.0)
		var kfs := [
			[0.00, -10.0, 46.0, -5.0,  -8.0, Vector3(44.0,  4.0, hand_lat), Vector3(40.0,  4.0, -hand_lat), Vector3(-42.0, 4.0 + foot_persp_lift, foot_lat), Vector3(-36.0, 4.0 + foot_persp_lift, -foot_lat), 1.04, 1.00, 0.96],
			[0.28,   4.0, 72.0, 16.0,   6.0, Vector3(32.0, 26.0, hand_lat), Vector3(28.0, 24.0, -hand_lat), Vector3(-78.0, 18.0 + foot_persp_lift * 0.5, foot_lat), Vector3(-74.0, 20.0 + foot_persp_lift * 0.5, -foot_lat), 0.78, 0.84, 1.02],
			[0.58,  14.0, 88.0, -8.0, -10.0, Vector3(78.0, 18.0, hand_lat), Vector3(72.0, 16.0, -hand_lat), Vector3(-72.0, 30.0 + foot_persp_lift * 0.3, foot_lat), Vector3(-68.0, 32.0 + foot_persp_lift * 0.3, -foot_lat), 0.56, 0.60, 1.04],
			[0.82,  10.0, 46.0, -12.0, -9.0, Vector3(68.0,  3.0, hand_lat), Vector3(62.0,  3.0, -hand_lat), Vector3(-26.0, 6.0 + foot_persp_lift, foot_lat), Vector3(-22.0, 6.0 + foot_persp_lift, -foot_lat), 0.96, 0.96, 0.95],
		]
		var idx_a := 3
		var u := 0.0
		for ki in range(kfs.size()):
			var nxt: Array = kfs[(ki + 1) % kfs.size()]
			var p0 := float(kfs[ki][0])
			var p1 := float(nxt[0]) if float(nxt[0]) > p0 else 1.0
			if t >= p0 and t < p1:
				idx_a = ki
				u = _smooth_step((t - p0) / maxf(0.0001, p1 - p0))
				break
		var ka: Array = kfs[idx_a]
		var kb: Array = kfs[(idx_a + 1) % kfs.size()]
		body_cx = lerpf(ka[1], kb[1], u)
		body_cy = lerpf(ka[2], kb[2], u)
		torso_pitch_deg = lerpf(ka[3], kb[3], u)
		head_pitch_deg = lerpf(ka[4], kb[4], u)
		hand_r_3d = (ka[5] as Vector3).lerp(kb[5] as Vector3, u)
		hand_l_3d = (ka[6] as Vector3).lerp(kb[6] as Vector3, u)
		foot_r_3d = (ka[7] as Vector3).lerp(kb[7] as Vector3, u)
		foot_l_3d = (ka[8] as Vector3).lerp(kb[8] as Vector3, u)
		shadow_scale_x = lerpf(ka[9], kb[9], u)
		shadow_scale_y = lerpf(ka[10], kb[10], u)
		torso_sx = lerpf(ka[11], kb[11], u)

	elif _state == State.SLAM_WINDUP:
		use_fk_arms = true
		exact_arm_bone = true
		var p := clampf(1.0 - (_state_timer / _state_dur), 0.0, 1.0)
		var e := _smooth_step(p / 0.85)
		torso_pitch_deg = lerpf(-3.0, 56.0, e)
		body_cx = lerpf(0.0, -16.0, e)
		body_cy = lerpf(52.0, 68.0, e) + 22.0 * e * front_back_w
		torso_sy = 1.0 + 0.16 * e * front_back_w
		head_pitch_deg = lerpf(-8.0, 10.0, e)
		foot_r_3d = Vector3(-70.0 * side_w - 46.0 * (1.0 - side_w), 4.5 + foot_persp_lift, foot_lat).lerp(Vector3(-46.0, 4.5 + foot_persp_lift * 0.5, foot_lat + 2.0), e)
		foot_l_3d = Vector3(-22.0 * side_w - 46.0 * (1.0 - side_w), 4.0 + foot_persp_lift, -foot_lat).lerp(Vector3(10.0 * side_w - 38.0 * (1.0 - side_w), 4.0 + foot_persp_lift * 0.5, -foot_lat - 2.0), e)
		# Raise BOTH crimson arms into high overhead V/U (symmetrical when viewed from S/N!)
		var rear_arm_lat := lerpf(24.0, 26.0, front_back_w)
		var rear_hand_lat := lerpf(22.0, 22.0, front_back_w)
		fk_uarm_r = lerpf(-40.0, -142.0, e); fk_farm_r = lerpf(-76.0, -120.0, e)
		fk_uarm_l = lerpf(-34.0, lerpf(-138.0, -142.0, front_back_w), e); fk_farm_l = lerpf(-68.0, lerpf(-116.0, -120.0, front_back_w), e)
		fk_elb_z_r = lerpf(hand_lat, rear_arm_lat, e); fk_hand_z_r = lerpf(hand_lat, rear_hand_lat, e)
		fk_elb_z_l = lerpf(-hand_lat, -rear_arm_lat, e); fk_hand_z_l = lerpf(-hand_lat, -rear_hand_lat, e)
		shadow_scale_x = 1.0 - e * 0.25

	elif _state == State.SLAM_IMPACT:
		use_fk_arms = true
		exact_arm_bone = true
		var s := clampf(1.0 - (_state_timer / _state_dur), 0.0, 1.0)
		var sw := s * s * (0.4 + 0.6 * s)
		torso_pitch_deg = lerpf(56.0, -7.0, sw)
		body_cx = lerpf(-16.0, 14.0, sw)
		body_cy = lerpf(68.0 + 22.0 * front_back_w, 39.0, sw)
		torso_sy = lerpf(1.0 + 0.16 * front_back_w, 0.94, sw)
		head_pitch_deg = lerpf(10.0, -14.0, sw)
		foot_r_3d = Vector3(-46.0, 4.5 + foot_persp_lift * 0.5, foot_lat + 2.0).lerp(Vector3(-64.0, 4.5 + foot_persp_lift, foot_lat), sw)
		foot_l_3d = Vector3(10.0 * side_w - 38.0 * (1.0 - side_w), 4.0 + foot_persp_lift * 0.5, -foot_lat - 2.0).lerp(Vector3(-26.0, 4.0 + foot_persp_lift, -foot_lat), sw)
		var rear_arm_lat := lerpf(24.0, 26.0, front_back_w)
		var rear_hand_lat := lerpf(22.0, 22.0, front_back_w)
		var slam_hand_lat := lerpf(21.0, 31.0, front_back_w)
		fk_uarm_r = lerpf(-142.0, -48.0, sw); fk_farm_r = lerpf(-120.0, -82.0, sw)
		fk_uarm_l = lerpf(lerpf(-138.0, -142.0, front_back_w), lerpf(-54.0, -48.0, front_back_w), sw)
		fk_farm_l = lerpf(lerpf(-116.0, -120.0, front_back_w), lerpf(-80.0, -82.0, front_back_w), sw)
		fk_elb_z_r = lerpf(rear_arm_lat, slam_hand_lat, sw); fk_hand_z_r = lerpf(rear_hand_lat, slam_hand_lat, sw)
		fk_elb_z_l = lerpf(-rear_arm_lat, -slam_hand_lat, sw); fk_hand_z_l = lerpf(-rear_hand_lat, -slam_hand_lat, sw)
		shadow_scale_x = lerpf(0.75, 1.25, sw)

	elif _state == State.SLAM_RECOVER or _state == State.POUNCE_RECOVER:
		use_fk_arms = true
		exact_arm_bone = true
		var r := _smooth_step(1.0 - (_state_timer / _state_dur))
		torso_pitch_deg = lerpf(-7.0, -3.0, r)
		body_cx = lerpf(14.0, 0.0, r)
		body_cy = lerpf(39.0, 52.0, r)
		head_pitch_deg = lerpf(-14.0, -8.0, r)
		foot_r_3d = Vector3(-64.0, 4.5 + foot_persp_lift, foot_lat).lerp(Vector3(-48.0 - 22.0 * side_w, 4.5 + foot_persp_lift, foot_lat), r)
		foot_l_3d = Vector3(-26.0, 4.0 + foot_persp_lift, -foot_lat).lerp(Vector3(-48.0 + 26.0 * side_w, 4.0 + foot_persp_lift, -foot_lat), r)
		var slam_hand_lat := lerpf(21.0, 31.0, front_back_w)
		fk_uarm_r = lerpf(-48.0, -40.0, r); fk_farm_r = lerpf(-82.0, -76.0, r)
		fk_uarm_l = lerpf(-54.0, -34.0, r); fk_farm_l = lerpf(-80.0, -68.0, r)
		fk_elb_z_r = lerpf(slam_hand_lat, hand_lat, r); fk_hand_z_r = lerpf(slam_hand_lat, hand_lat, r)
		fk_elb_z_l = lerpf(-slam_hand_lat, -hand_lat, r); fk_hand_z_l = lerpf(-slam_hand_lat, -hand_lat, r)
		shadow_scale_x = lerpf(1.25, 1.0, r)

	elif _state == State.POUNCE_COIL:
		use_fk_arms = true
		exact_arm_bone = true
		var u := _smooth_step(1.0 - (_state_timer / _state_dur))
		body_cy = lerpf(52.0, 38.0, u)
		torso_pitch_deg = lerpf(-3.0, -10.0, u)
		head_pitch_deg = lerpf(-8.0, -12.0, u)
		torso_sy = lerpf(1.0, 0.93, u)
		foot_r_3d = Vector3(-48.0 - 22.0 * side_w, 4.5 + foot_persp_lift, foot_lat).lerp(Vector3(-42.0, 4.5 + foot_persp_lift, foot_lat), u)
		foot_l_3d = Vector3(-48.0 + 26.0 * side_w, 4.0 + foot_persp_lift, -foot_lat).lerp(Vector3(-30.0, 4.0 + foot_persp_lift, -foot_lat), u)
		fk_uarm_r = lerpf(-40.0, -28.0, u); fk_farm_r = lerpf(-76.0, -56.0, u)
		fk_uarm_l = lerpf(-34.0, -24.0, u); fk_farm_l = lerpf(-68.0, -52.0, u)
		shadow_scale_x = 1.0 + u * 0.14

	elif _state == State.POUNCE_AIR:
		use_fk_arms = true
		exact_arm_bone = true
		var u := clampf(1.0 - (_state_timer / _state_dur), 0.0, 1.0)
		var upr := _smooth_step(u / 0.45)
		body_cx = lerpf(0.0, 6.0, u)
		body_cy = 58.0 + 18.0 * upr * front_back_w
		torso_pitch_deg = lerpf(-10.0, 56.0, upr)
		torso_sy = 1.0 + 0.15 * upr * front_back_w
		head_pitch_deg = lerpf(-12.0, 10.0, upr)
		foot_r_3d = Vector3(-34.0, 14.0 + foot_persp_lift * 0.5, foot_lat)
		foot_l_3d = Vector3(-18.0, 16.0 + foot_persp_lift * 0.5, -foot_lat)
		var rear_arm_lat := lerpf(24.0, 26.0, front_back_w)
		var rear_hand_lat := lerpf(22.0, 22.0, front_back_w)
		fk_uarm_r = lerpf(-28.0, -142.0, upr); fk_farm_r = lerpf(-56.0, -120.0, upr)
		fk_uarm_l = lerpf(-24.0, lerpf(-138.0, -142.0, front_back_w), upr); fk_farm_l = lerpf(-52.0, lerpf(-116.0, -120.0, front_back_w), upr)
		fk_elb_z_r = lerpf(hand_lat, rear_arm_lat, upr); fk_hand_z_r = lerpf(hand_lat, rear_hand_lat, upr)
		fk_elb_z_l = lerpf(-hand_lat, -rear_arm_lat, upr); fk_hand_z_l = lerpf(-hand_lat, -rear_hand_lat, upr)
		shadow_scale_x = 0.62; shadow_scale_y = 0.72

	elif _state == State.POUNCE_CRASH:
		use_fk_arms = true
		exact_arm_bone = true
		var s := clampf(1.0 - (_state_timer / _state_dur), 0.0, 1.0)
		var sw := s * s * (0.35 + 0.65 * s)
		body_cx = lerpf(6.0, 16.0, sw)
		body_cy = lerpf(58.0 + 18.0 * front_back_w, 38.0, sw)
		torso_pitch_deg = lerpf(56.0, -8.0, sw)
		torso_sy = lerpf(1.0 + 0.15 * front_back_w, 0.94, sw)
		head_pitch_deg = lerpf(10.0, -14.0, sw)
		foot_r_3d = Vector3(-34.0, 14.0 + foot_persp_lift * 0.5, foot_lat).lerp(Vector3(-64.0, 4.5 + foot_persp_lift, foot_lat), _smooth_step(s / 0.55))
		foot_l_3d = Vector3(-18.0, 16.0 + foot_persp_lift * 0.5, -foot_lat).lerp(Vector3(-26.0, 4.0 + foot_persp_lift, -foot_lat), _smooth_step(s / 0.55))
		var rear_arm_lat := lerpf(24.0, 26.0, front_back_w)
		var rear_hand_lat := lerpf(22.0, 22.0, front_back_w)
		var slam_hand_lat := lerpf(21.0, 31.0, front_back_w)
		fk_uarm_r = lerpf(-142.0, -48.0, sw); fk_farm_r = lerpf(-120.0, -82.0, sw)
		fk_uarm_l = lerpf(lerpf(-138.0, -142.0, front_back_w), lerpf(-54.0, -48.0, front_back_w), sw)
		fk_farm_l = lerpf(lerpf(-116.0, -120.0, front_back_w), lerpf(-80.0, -82.0, front_back_w), sw)
		fk_elb_z_r = lerpf(rear_arm_lat, slam_hand_lat, sw); fk_hand_z_r = lerpf(rear_hand_lat, slam_hand_lat, sw)
		fk_elb_z_l = lerpf(-rear_arm_lat, -slam_hand_lat, sw); fk_hand_z_l = lerpf(-rear_hand_lat, -slam_hand_lat, sw)
		shadow_scale_x = lerpf(0.72, 1.32, sw)

	elif _state == State.STAGGER:
		var st := sin(clampf(1.0 - (_state_timer / _state_dur), 0.0, 1.0) * PI)
		body_cx = -10.0 * st
		body_cy = 52.0 + 4.0 * st
		torso_pitch_deg = -3.0 + 18.0 * st
		head_pitch_deg = -8.0 + 24.0 * st
		hand_r_3d.x -= 12.0 * st
		hand_r_3d.y += 12.0 * st

	# Pure Hierarchical FK Torso -> Sockets locked to v7 rounded caps & foreshortening so S/N stays symmetric and zero neck/hip gaps!
	var pr := deg_to_rad(torso_pitch_deg * side_w)
	var cp := cos(pr)
	var sp_s := sin(pr)
	var upright_s_w := clampf(torso_pitch_deg / 56.0, 0.0, 1.0) * front_view_w
	var rear_up_w := smoothstep(14.0, 48.0, torso_pitch_deg)
	var neck_x_local := (43.5 - 8.5 * side_w) + 3.5 * rear_up_w * (1.0 - 0.5 * front_back_w)
	var neck_y_local := lerpf(-8.0 - 9.0 * front_view_w, 4.0, upright_s_w) * torso_sy
	var sh_x_local := 20.0 - 4.5 * maxf(0.0, -fwd_w)
	var sh_y_local := lerpf(1.5, lerpf(4.5, 2.5, upright_s_w), front_back_w) * torso_sy
	var hip_x_base := lerpf(-31.0, -18.5, oblique_w)
	var hip_y_local := (lerpf(-11.5, -17.0, oblique_w) - 8.0 * upright_s_w) * torso_sy
	var torso_3d := Vector3(body_cx, body_cy, 0.0)
	var neck_3d := Vector3(body_cx + (neck_x_local * cp - neck_y_local * sp_s) * (1.0 - 0.55 * upright_s_w), body_cy + (neck_x_local * sp_s + neck_y_local * cp), 0.0)
	var sh_r_3d := Vector3(body_cx + (sh_x_local * cp - sh_y_local * sp_s), body_cy + (sh_x_local * sp_s + sh_y_local * cp), sh_lat)
	var sh_l_3d := Vector3(body_cx + (sh_x_local * cp - sh_y_local * sp_s), body_cy + (sh_x_local * sp_s + sh_y_local * cp), -sh_lat)
	var far_tuck_r := 5.5 * side_w if side_dot < -0.05 else 0.0
	var far_tuck_l := 5.5 * side_w if side_dot > 0.05 else 0.0
	var hip_r_3d := Vector3(body_cx + ((hip_x_base + far_tuck_r) * cp - hip_y_local * sp_s), body_cy + ((hip_x_base + far_tuck_r) * sp_s + hip_y_local * cp), hip_lat)
	var hip_l_3d := Vector3(body_cx + ((hip_x_base + far_tuck_l) * cp - hip_y_local * sp_s), body_cy + ((hip_x_base + far_tuck_l) * sp_s + hip_y_local * cp), -hip_lat)

	var elb_r_3d: Vector3
	var elb_l_3d: Vector3
	if use_fk_arms:
		if side_dot < -0.05:
			var tez_r := fk_elb_z_r; fk_elb_z_r = -fk_elb_z_l; fk_elb_z_l = -tez_r
			var thz_r := fk_hand_z_r; fk_hand_z_r = -fk_hand_z_l; fk_hand_z_l = -thz_r
			var fr_sw := foot_r_3d; foot_r_3d = Vector3(foot_l_3d.x, foot_l_3d.y, -foot_l_3d.z); foot_l_3d = Vector3(fr_sw.x, fr_sw.y, -fr_sw.z)
		var ar_r := _fk_arm_3d(sh_r_3d, fk_uarm_r, fk_farm_r, L_UARM, L_FARM, fk_elb_z_r, fk_hand_z_r)
		var ar_l := _fk_arm_3d(sh_l_3d, fk_uarm_l, fk_farm_l, L_UARM, L_FARM, fk_elb_z_l, fk_hand_z_l)
		elb_r_3d = ar_r[0]; hand_r_3d = ar_r[1]
		elb_l_3d = ar_l[0]; hand_l_3d = ar_l[1]
	else:
		var ik_ar := _solve_2bone_sagittal_3d(sh_r_3d, hand_r_3d, L_UARM, L_FARM, -1.0, elbow_flare if sh_r_3d.z >= 0.0 else -elbow_flare)
		var ik_al := _solve_2bone_sagittal_3d(sh_l_3d, hand_l_3d, L_UARM, L_FARM, -1.0, -elbow_flare if sh_l_3d.z <= 0.0 else elbow_flare)
		elb_r_3d = ik_ar[0]; hand_r_3d = ik_ar[1]
		elb_l_3d = ik_al[0]; hand_l_3d = ik_al[1]

	var ik_lr := _solve_2bone_sagittal_3d(hip_r_3d, foot_r_3d, L_THIGH, L_SHIN, 1.0)
	var ik_ll := _solve_2bone_sagittal_3d(hip_l_3d, foot_l_3d, L_THIGH, L_SHIN, 1.0)
	var knee_r_3d: Vector3 = ik_lr[0]; foot_r_3d = ik_lr[1]
	var knee_l_3d: Vector3 = ik_ll[0]; foot_l_3d = ik_ll[1]

	var to_world := func(pt3d: Vector3) -> Vector3:
		return global_position + face_3d * (pt3d.x * _px_sz) + Vector3.UP * (pt3d.y * _px_sz) + body_right * (pt3d.z * _px_sz)

	var torso_w: Vector3 = to_world.call(torso_3d)
	var neck_w: Vector3 = to_world.call(neck_3d)
	var sh_r_w: Vector3 = to_world.call(sh_r_3d)
	var sh_l_w: Vector3 = to_world.call(sh_l_3d)
	var elb_r_w: Vector3 = to_world.call(elb_r_3d)
	var elb_l_w: Vector3 = to_world.call(elb_l_3d)
	var hand_r_w: Vector3 = to_world.call(hand_r_3d)
	var hand_l_w: Vector3 = to_world.call(hand_l_3d)
	var hip_r_w: Vector3 = to_world.call(hip_r_3d)
	var hip_l_w: Vector3 = to_world.call(hip_l_3d)
	var knee_r_w: Vector3 = to_world.call(knee_r_3d)
	var knee_l_w: Vector3 = to_world.call(knee_l_3d)
	var foot_r_w: Vector3 = to_world.call(foot_r_3d)
	var foot_l_w: Vector3 = to_world.call(foot_l_3d)

	_torso_last_world = torso_w
	_last_impact_world = (hand_r_w + hand_l_w) * 0.5

	# Keep GroundShadow flat & crisp on floor
	var air_height := maxf(0.0, global_position.y - 0.05)
	var air_shrink := clampf(1.0 - air_height * 0.22, 0.48, 1.0)
	var sh_w_m := (1.18 + 1.52 * side_w) * profile.visual_scale * shadow_scale_x * air_shrink
	var sh_d_m := (0.95 - 0.16 * side_w) * profile.visual_scale * shadow_scale_y * air_shrink
	ground_shadow.global_position = Vector3(global_position.x + face_3d.x * body_cx * _px_sz, 0.014, global_position.z + face_3d.z * body_cx * _px_sz)
	ground_shadow.global_basis = cam_basis
	if _shadow_mesh:
		_shadow_mesh.size = Vector2(sh_w_m, sh_d_m)
	if _shadow_mat and not _is_dead:
		_shadow_mat.set_shader_parameter("shadow_alpha", 0.42 * air_shrink)

	var use_far_cols := (_row_9 > 0 and _row_9 < 8)
	var z_to_cam_r := (sh_r_w - cam_pos).length()
	var z_to_cam_l := (sh_l_w - cam_pos).length()
	var r_is_far := (z_to_cam_r > z_to_cam_l + 0.02) and use_far_cols
	var l_is_far := (z_to_cam_l > z_to_cam_r + 0.02) and use_far_cols

	var torso_flip := (not _flip_9) if _row_9 == 7 else _flip_9
	var g_head := _get_part_geometry("head", _row_9, _flip_9)
	var g_torso := _get_part_geometry("torso", _row_9, torso_flip)
	var g_ua := _get_part_geometry("upper_arm", _row_9, _flip_9)
	var g_fa := _get_part_geometry("forearm", _row_9, _flip_9)
	var g_th := _get_part_geometry("thigh", _row_9, _flip_9)
	var g_sh := _get_part_geometry("shin_foot", _row_9, _flip_9)

	var screen_dir_roll := func(p0: Vector3, p1: Vector3, rest_deg: float, force_exact: bool) -> float:
		var v := p1 - p0
		var dx_c := v.dot(cam_right)
		var dy_c := v.dot(Vector3.UP)
		var vec_cw_deg := rad_to_deg(atan2(-dx_c, -dy_c))
		var rest_w := 1.0
		if not force_exact:
			var blend := clampf((12.0 + dy_c / _px_sz) / 20.0, 0.0, 1.0)
			rest_w = 0.85 + 0.15 * blend
		return -deg_to_rad(vec_cw_deg - rest_deg * rest_w)

	var seg_scale := func(p0: Vector3, p1: Vector3, nat_len_px: float) -> float:
		var v := p1 - p0
		var d_px := Vector2(v.dot(cam_right), v.dot(Vector3.UP)).length() / maxf(0.001, _px_sz)
		return clampf(d_px / maxf(1.0, nat_len_px), 0.72, 1.14)

	# Multiply torso/head tilt by side_w (|sin(relative_yaw)|) so S/N view NEVER tips sideways during overhead slam!
	var torso_roll := deg_to_rad(torso_pitch_deg * side_dot * side_w)
	var head_roll := deg_to_rad((torso_pitch_deg * 0.60 + head_pitch_deg) * side_dot * side_w)

	var ua_r_roll: float = screen_dir_roll.call(sh_r_w, elb_r_w, float(g_ua["rest_deg"]), exact_arm_bone or front_back_w > 0.35) + limbs_limp_roll * (-1.0 if _flip_9 else 1.0)
	var fa_r_roll: float = screen_dir_roll.call(elb_r_w, hand_r_w, float(g_fa["rest_deg"]), exact_arm_bone or front_back_w > 0.35) + limbs_limp_roll * (-1.0 if _flip_9 else 1.0)
	var ua_l_roll: float = screen_dir_roll.call(sh_l_w, elb_l_w, float(g_ua["rest_deg"]), exact_arm_bone or front_back_w > 0.35) + limbs_limp_roll * (-1.0 if _flip_9 else 1.0)
	var fa_l_roll: float = screen_dir_roll.call(elb_l_w, hand_l_w, float(g_fa["rest_deg"]), exact_arm_bone or front_back_w > 0.35) + limbs_limp_roll * (-1.0 if _flip_9 else 1.0)
	var th_r_roll: float = screen_dir_roll.call(hip_r_w, knee_r_w, float(g_th["rest_deg"]), front_back_w > 0.35)
	var th_l_roll: float = screen_dir_roll.call(hip_l_w, knee_l_w, float(g_th["rest_deg"]), front_back_w > 0.35)
	var sh_r_roll: float = screen_dir_roll.call(knee_r_w, foot_r_w, float(g_sh["rest_deg"]), front_back_w > 0.35)
	var sh_l_roll: float = screen_dir_roll.call(knee_l_w, foot_l_w, float(g_sh["rest_deg"]), front_back_w > 0.35)
	if foot_r_3d.y < 5.0 and front_back_w <= 0.35:
		sh_r_roll *= 0.48
	if foot_l_3d.y < 5.0 and front_back_w <= 0.35:
		sh_l_roll *= 0.48

	# Hind leg perspective shrinking & darkening on S/SSE/SSW and Far legs
	var hind_scale := lerpf(1.0, 0.82, front_view_w)
	var hind_tint_r := Color(0.75, 0.75, 0.78, 1.0) if (r_is_far or front_view_w > 0.45) else Color.WHITE
	var hind_tint_l := Color(0.75, 0.75, 0.78, 1.0) if (l_is_far or front_view_w > 0.45) else Color.WHITE

	# Positive cam_z = further away from camera (+cam_fwd + positive bias_px)
	var cam_z := func(wpt: Vector3, bias_px: float) -> float:
		return (wpt - cam_pos).dot(cam_fwd) + bias_px * _px_sz

	var head_z_bias := -26.0 if _row_9 <= 3 else (-18.0 if _row_9 == 4 else 24.0)
	if _row_9 == 8:
		head_z_bias = 35.0
	var arm_z_r := 18.0 if r_is_far else -6.0
	var arm_z_l := 18.0 if l_is_far else -6.0
	var leg_z_r := 28.0 if (_row_9 <= 1 or r_is_far) else -22.0
	var leg_z_l := 28.0 if (_row_9 <= 1 or l_is_far) else -22.0
	if _row_9 == 0:
		head_z_bias = -30.0
		arm_z_r = -10.0; arm_z_l = -10.0
		leg_z_r = 28.0; leg_z_l = 28.0
	elif _row_9 == 8:
		arm_z_r = 18.0; arm_z_l = 18.0
		leg_z_r = -12.0; leg_z_l = -12.0

	var head_draw_z: float = cam_z.call(neck_w, head_z_bias)
	var arm_r_draw_z: float = cam_z.call(sh_r_w, arm_z_r)
	var arm_l_draw_z: float = cam_z.call(sh_l_w, arm_z_l)
	if _row_9 <= 5 and rear_up_w > 0.01:
		head_draw_z = lerpf(head_draw_z, minf(arm_r_draw_z, arm_l_draw_z) - 10.0 * _px_sz, rear_up_w)

	var hs := profile.head_scale
	# Build parts list with [z_depth, hier_tier, pivot, sprite, world_pt, roll_rad, offset, scale, swap_tex, tint, flip_part]
	var items := [
		[cam_z.call(torso_w, 0.0), 0, torso_pivot, torso_sprite, torso_w, torso_roll, g_torso["offset"], Vector3(torso_sx, torso_sy, 1.0), null, Color.WHITE, torso_flip],
		[head_draw_z, 1, neck_pivot, head_sprite, neck_w, head_roll, g_head["offset"], Vector3(hs, hs, 1.0), null, Color.WHITE, _flip_9],
		[arm_r_draw_z, 1, shoulder_r_pivot, uarm_r_sprite, sh_r_w, ua_r_roll, g_ua["offset"], Vector3(1.0, seg_scale.call(sh_r_w, elb_r_w, float(g_ua["len_px"])), 1.0), _tex_uarm_far if r_is_far else _tex_uarm_near, Color.WHITE, _flip_9],
		[cam_z.call(elb_r_w, arm_z_r - 0.5), 2, elbow_r_pivot, farm_r_sprite, elb_r_w, fa_r_roll, g_fa["offset"], Vector3(1.0, seg_scale.call(elb_r_w, hand_r_w, float(g_fa["len_px"])), 1.0), _tex_farm_far if r_is_far else _tex_farm_near, Color.WHITE, _flip_9],
		[arm_l_draw_z, 1, shoulder_l_pivot, uarm_l_sprite, sh_l_w, ua_l_roll, g_ua["offset"], Vector3(1.0, seg_scale.call(sh_l_w, elb_l_w, float(g_ua["len_px"])), 1.0), _tex_uarm_far if l_is_far else _tex_uarm_near, Color.WHITE, _flip_9],
		[cam_z.call(elb_l_w, arm_z_l - 0.5), 2, elbow_l_pivot, farm_l_sprite, elb_l_w, fa_l_roll, g_fa["offset"], Vector3(1.0, seg_scale.call(elb_l_w, hand_l_w, float(g_fa["len_px"])), 1.0), _tex_farm_far if l_is_far else _tex_farm_near, Color.WHITE, _flip_9],
		[cam_z.call(hip_r_w, leg_z_r), 1, hip_r_pivot, thigh_r_sprite, hip_r_w, th_r_roll, g_th["offset"], Vector3(hind_scale, seg_scale.call(hip_r_w, knee_r_w, float(g_th["len_px"])) * 1.04, 1.0), _tex_thigh_far if r_is_far else _tex_thigh_near, hind_tint_r, _flip_9],
		[cam_z.call(knee_r_w, leg_z_r - 0.5), 2, knee_r_pivot, shin_r_sprite, knee_r_w, sh_r_roll, g_sh["offset"], Vector3(hind_scale, maxf(0.86, seg_scale.call(knee_r_w, foot_r_w, float(g_sh["len_px"])) * 1.04), 1.0), _tex_shin_far if r_is_far else _tex_shin_near, hind_tint_r, _flip_9],
		[cam_z.call(hip_l_w, leg_z_l), 1, hip_l_pivot, thigh_l_sprite, hip_l_w, th_l_roll, g_th["offset"], Vector3(hind_scale, seg_scale.call(hip_l_w, knee_l_w, float(g_th["len_px"])) * 1.04, 1.0), _tex_thigh_far if l_is_far else _tex_thigh_near, hind_tint_l, _flip_9],
		[cam_z.call(knee_l_w, leg_z_l - 0.5), 2, knee_l_pivot, shin_l_sprite, knee_l_w, sh_l_roll, g_sh["offset"], Vector3(hind_scale, maxf(0.86, seg_scale.call(knee_l_w, foot_l_w, float(g_sh["len_px"])) * 1.04), 1.0), _tex_shin_far if l_is_far else _tex_shin_near, hind_tint_l, _flip_9],
	]
	# Pass 1: Sort back-to-front by z_depth to assign monotonic render_priority & depth_bias
	items.sort_custom(func(a: Array, b: Array) -> bool: return float(a[0]) > float(b[0]))
	var count_m1 := maxf(1.0, float(items.size() - 1))
	for rank in range(items.size()):
		items[rank].append(rank)
		items[rank].append(lerpf(0.055, -0.055, float(rank) / count_m1))

	# Pass 2: Apply transforms strictly top-down (Tier 0 Torso -> Tier 1 Shoulders/Hips/Neck -> Tier 2 Elbows/Knees)
	items.sort_custom(func(a: Array, b: Array) -> bool: return int(a[1]) < int(b[1]))
	for it: Array in items:
		var piv: Node3D = it[2]
		var sp: Sprite3D = it[3]
		var wpt: Vector3 = it[4]
		var roll_rad: float = float(it[5])
		var off_v: Vector2 = it[6]
		var sc_v: Vector3 = it[7]
		var swap_tex: Texture2D = it[8]
		var part_tint: Color = it[9]
		var part_flip: bool = bool(it[10])
		var rank_prio: int = int(it[11])
		var d_bias: float = float(it[12])
		if swap_tex != null and sp.texture != swap_tex:
			sp.texture = swap_tex
			if _sprite_mats.has(sp.get_instance_id()):
				(_sprite_mats[sp.get_instance_id()] as ShaderMaterial).set_shader_parameter("albedo_tex", swap_tex)
		sp.frame = _row_9
		sp.flip_h = part_flip
		sp.offset = off_v
		piv.global_position = _depth_pos(wpt, d_bias, torso_w, cam_pos, cam_fwd)
		piv.global_basis = cam_basis * Basis(Vector3.BACK, roll_rad)
		piv.scale = Vector3.ONE
		sp.position = Vector3.ZERO
		sp.basis = Basis.IDENTITY
		sp.scale = sc_v
		sp.render_priority = rank_prio
		var sid := sp.get_instance_id()
		_sprite_tints[sid] = part_tint
		if _sprite_mats.has(sid):
			(_sprite_mats[sid] as ShaderMaterial).set_shader_parameter("modulate_color", _current_modulate * part_tint)

	if is_instance_valid(head_hitbox):
		var hx_x := (0.07 if not _flip_9 else -0.07) if (_row_9 > 0 and _row_9 < 8) else 0.0
		head_hitbox.position = Vector3(hx_x, 0.36, 0.0)
		head_hitbox.scale = Vector3(1.0 / maxf(hs, 0.1), 1.0 / maxf(hs, 0.1), 1.0)
		_head_last_world = head_hitbox.global_position

	if is_instance_valid(body_hitbox):
		body_hitbox.global_position = torso_w
		var spine_dir := (neck_w - (hip_l_w + hip_r_w) * 0.5)
		if spine_dir.length_squared() > 0.001:
			var s_up := spine_dir.normalized()
			var s_ref := Vector3.UP if absf(s_up.dot(Vector3.UP)) < 0.95 else Vector3.FORWARD
			var s_r := s_ref.cross(s_up).normalized()
			var s_f := s_up.cross(s_r).normalized()
			body_hitbox.global_basis = Basis(s_r, s_up, s_f)
			if is_instance_valid(body_hitbox_shape):
				body_hitbox_shape.rotation_degrees = Vector3.ZERO


func _update_biped_fallback(cam_pos: Vector3, cam_fwd: Vector3, cam_basis: Basis, _face_3d: Vector3) -> void:
	var breath := sin(_breath_phase)
	var vs := profile.visual_scale
	var legs_w := global_position
	var torso_w := legs_w + Vector3(0.0, (0.54 + breath * 0.02) * vs, 0.0)
	var neck_w := torso_w + Vector3(0.0, 0.48 * vs, 0.0)
	for sp in [legs_sprite, pelvis_sprite, torso_sprite, head_sprite, arms_sprite]:
		sp.frame = _row_9
		sp.flip_h = _flip_9
		sp.global_basis = cam_basis
	legs_sprite.global_position = _depth_pos(legs_w, 0.02, torso_w, cam_pos, cam_fwd)
	pelvis_sprite.global_position = _depth_pos(torso_w, 0.01, torso_w, cam_pos, cam_fwd)
	torso_pivot.global_position = _depth_pos(torso_w, 0.0, torso_w, cam_pos, cam_fwd)
	neck_pivot.global_position = _depth_pos(neck_w, -0.02, torso_w, cam_pos, cam_fwd)
	arms_sprite.global_position = _depth_pos(torso_w + Vector3(0.0, 0.41 * vs, 0.0), -0.04, torso_w, cam_pos, cam_fwd)
	if is_instance_valid(body_hitbox):
		body_hitbox.global_position = torso_w + Vector3(0.0, 0.16 * vs, 0.0)


func _depth_pos(world_pt: Vector3, depth_bias: float, _ref_pt: Vector3, cam_pos: Vector3, cam_fwd: Vector3) -> Vector3:
	var to_cam := cam_pos - world_pt
	var dir_to_cam := to_cam.normalized() if to_cam.length_squared() > 0.001 else -cam_fwd
	return world_pt - dir_to_cam * depth_bias


func _set_all_modulate(col: Color) -> void:
	_current_modulate = col
	for sp in _all_sprites:
		if is_instance_valid(sp):
			var sid := sp.get_instance_id()
			var p_tint: Color = _sprite_tints.get(sid, Color.WHITE)
			if _sprite_mats.has(sid):
				(_sprite_mats[sid] as ShaderMaterial).set_shader_parameter("modulate_color", col * p_tint)
			else:
				sp.modulate = col * p_tint


func _trigger_slam_impact_fx(is_heavy: bool) -> void:
	var imp := Vector3(_last_impact_world.x, 0.025, _last_impact_world.z)
	_emit_dust_at(imp, is_heavy)
	_spawn_shockwave_ring(imp, profile.pounce_aoe_radius if is_heavy else profile.slam_radius, is_heavy)
	_play_sfx(&"dodge", -0.5)
	if _player and is_instance_valid(_player):
		var cam_rig_n: Node = _player.get("camera_rig")
		if is_instance_valid(cam_rig_n) and cam_rig_n.has_method("add_trauma"):
			var d := global_position.distance_to(_player.global_position)
			if d <= 10.0:
				cam_rig_n.add_trauma(0.42 if is_heavy else 0.28)


func _spawn_shockwave_ring(world_pos: Vector3, radius: float, is_heavy: bool) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.72
	tm.outer_radius = 0.92
	tm.rings = 16
	tm.ring_segments = 6
	var rmat := StandardMaterial3D.new()
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.albedo_color = Color(0.95, 0.36, 0.26, 0.85) if is_heavy else Color(0.88, 0.76, 0.58, 0.78)
	rmat.emission_enabled = true
	rmat.emission = rmat.albedo_color
	rmat.emission_energy_multiplier = 1.6 if is_heavy else 1.2
	tm.material = rmat
	ring.mesh = tm
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent_node.add_child(ring)
	ring.global_position = Vector3(world_pos.x, 0.035, world_pos.z)
	ring.scale = Vector3(0.35, 0.30, 0.35)

	var tw := ring.create_tween().set_parallel(true)
	tw.tween_property(ring, "scale", Vector3(radius, 0.14, radius), 0.34 if is_heavy else 0.28).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(rmat, "albedo_color:a", 0.0, 0.34 if is_heavy else 0.28)
	tw.chain().tween_callback(ring.queue_free)


func _emit_dust_at(pos: Vector3, is_heavy: bool) -> void:
	if is_instance_valid(_dust_fx):
		_dust_fx.amount = 14 if is_heavy else 8
		_dust_fx.global_position = Vector3(pos.x, maxf(0.05, pos.y), pos.z)
		_dust_fx.restart()


func _spawn_hit_blood(pos: Vector3, is_head: bool) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var p := CPUParticles3D.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.92, 0.12, 0.14, 1.0) if is_head else Color(0.58, 0.08, 0.10, 1.0)
	var bm := SphereMesh.new()
	bm.radius = 0.040 if is_head else 0.030
	bm.height = bm.radius * 2.0
	bm.radial_segments = 4; bm.rings = 2
	bm.material = mat
	p.mesh = bm
	p.amount = 12 if is_head else 6
	p.lifetime = 0.36
	p.one_shot = true
	p.explosiveness = 0.92
	p.direction = Vector3(0.0, 1.0, 0.0)
	p.spread = 80.0
	p.initial_velocity_min = 1.6
	p.initial_velocity_max = 3.8
	p.gravity = Vector3(0.0, -8.0, 0.0)
	parent_node.add_child(p)
	p.global_position = pos
	p.emitting = true
	get_tree().create_timer(0.50).timeout.connect(p.queue_free)


func _spawn_ground_stain(pos: Vector3) -> void:
	var parent_node := get_parent()
	if parent_node == null:
		return
	var stain := Node3D.new()
	stain.set_script(STAIN_SCRIPT)
	parent_node.add_child(stain)
	stain.setup(pos, true, profile.death_stain_scale)


func _play_sfx(sfx_name: StringName, db: float) -> void:
	var am := get_node_or_null("/root/AudioManager")
	if am and am.has_method("play_sfx"):
		am.play_sfx(sfx_name, db)


func is_dead() -> bool:
	return _is_dead


func get_state_name() -> String:
	return State.keys()[int(_state)]
