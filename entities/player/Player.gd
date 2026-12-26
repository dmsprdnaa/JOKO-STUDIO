extends CharacterBody3D
## HD-2D player: 60 FPS 3D modular pixel-art rig (EthrA style),
## Low-Ready <-> Combat Aim blending, braced stances & Combat Walk (advance/backpedal/strafe),
## damped-spring recoil, and FPS Tactical Slide / Side-Dash.

signal flashlight_toggled(is_on: bool)
signal stats_changed(hp: int, max_hp: int, stamina: float, max_stamina: float, ammo: int, mag_size: int, reserve: int, is_reloading: bool)
signal camera_preset_changed(preset_name: String)
signal player_hit
signal died
signal shot_fired

enum RollMode { SIDE_ROLL = 0, FORWARD_ROLL = 1, BACKWARD_ROLL = 2 }

const TRACER_SCRIPT: Script = preload("res://world/props/BulletTracer3D.gd")
const SHELL_SCRIPT: Script = preload("res://world/props/ShellCasing3D.gd")

const TEX_HEAD: Texture2D = preload("res://assets/sprites/player/parts/head_sheet.png")
const TEX_TORSO: Texture2D = preload("res://assets/sprites/player/parts/torso_sheet.png")
const TEX_BACKPACK: Texture2D = preload("res://assets/sprites/player/parts/backpack_sheet.png")
const TEX_PELVIS: Texture2D = preload("res://assets/sprites/player/parts/pelvis_sheet.png")
const TEX_UPPER_ARM: Texture2D = preload("res://assets/sprites/player/parts/upper_arm_sheet.png")
const TEX_UPPER_ARM_FAR: Texture2D = preload("res://assets/sprites/player/parts/upper_arm_far_sheet.png")
const TEX_FOREARM: Texture2D = preload("res://assets/sprites/player/parts/forearm_sheet.png")
const TEX_FOREARM_FAR: Texture2D = preload("res://assets/sprites/player/parts/forearm_far_sheet.png")
const TEX_WEAPON: Texture2D = preload("res://assets/sprites/player/parts/weapon_sheet.png")
const TEX_THIGH: Texture2D = preload("res://assets/sprites/player/parts/thigh_sheet.png")
const TEX_THIGH_FAR: Texture2D = preload("res://assets/sprites/player/parts/thigh_far_sheet.png")
const TEX_SHIN_ONLY: Texture2D = preload("res://assets/sprites/player/parts/shin_only_sheet.png")
const TEX_SHIN_ONLY_FAR: Texture2D = preload("res://assets/sprites/player/parts/shin_only_far_sheet.png")
const TEX_BOOT: Texture2D = preload("res://assets/sprites/player/parts/boot_sheet.png")
const TEX_BOOT_FAR: Texture2D = preload("res://assets/sprites/player/parts/boot_far_sheet.png")
const TEX_SHIN_BOOT_CLEAN: Texture2D = preload("res://assets/sprites/player/parts/shin_boot_sheet.png")
const TEX_SHIN_BOOT_CLEAN_FAR: Texture2D = preload("res://assets/sprites/player/parts/shin_boot_far_sheet.png")
const TEX_ELBOW_CAP: Texture2D = preload("res://assets/sprites/player/parts/elbow_cap.png")
const TEX_ELBOW_CAP_FAR: Texture2D = preload("res://assets/sprites/player/parts/elbow_cap_far.png")
const TEX_KNEE_CAP: Texture2D = preload("res://assets/sprites/player/parts/knee_cap.png")
const TEX_KNEE_CAP_FAR: Texture2D = preload("res://assets/sprites/player/parts/knee_cap_far.png")
const TEX_LEGS_WALK_S: Texture2D = preload("res://assets/sprites/player/parts/legs_walk_S_sheet.png")
const TEX_LEGS_WALK_N: Texture2D = preload("res://assets/sprites/player/parts/legs_walk_N_sheet.png")

const MODULAR_PIXEL_SIZE: float = 0.017
const HEAD_PIXEL_SIZE: float = 0.0158
const WEAPON_PIXEL_SIZE: float = 0.0155
const THIGH_LEN: float = 0.200      # ~11.8 px * 0.017 (~3 px pelvis & knee overlap)
const SHIN_LEN: float = 0.168       # ~9.9 px * 0.017 (tucks ~2 px inside boot collar)
const BOOT_SOLE_LEN: float = 0.119  # 7.0 px * 0.017 from ankle collar pivot to sole bottom
const HIP_BASE_Y: float = 0.490     # Chunky leg ratio ~33-35% total char height
const TORSO_HIP_OFFSET_Y: float = 0.034
const HEAD_TORSO_OFFSET_Y: float = 0.505
const SHOULDER_Y: float = 0.444     # Upper vest armhole beside built-in torso collar (zero shoulder gap)
const SHOULDER_HALF_W: float = 0.138
const SHOULDER_REAR_INWARD: float = -0.040
const SHOULDER_REAR_DROP_Y: float = -0.020
const HIP_HALF_W: float = 0.105
const UPPER_ARM_RAW_M: float = 0.206  # 12.1 px * 0.017 shoulder -> elbow skin dome
const UPPER_ARM_LEN: float = 0.180    # 0.206 * 0.874 (~2-3 px elbow overlap)
const FOREARM_RAW_BONE_M: float = 0.212 # 12.44 px * 0.017 elbow -> fist center
const FOREARM_FIST_BONE_M: float = 0.204 # Exact 12.0 px * 0.017 elbow (y=3) -> fist center (y=15)
const FOREARM_VISUAL_SCALE: float = 0.94
const FOREARM_LEN: float = 0.186      # 0.212 * 0.877 (~2-3 px wrist/fist overlap)
const IK_MAX_REACH_RATIO: float = 0.94
const IK_ELBOW_FLEX_MIN_DEG: float = 15.0
const IK_ELBOW_FLEX_MAX_DEG: float = 125.0
const WALK_CYCLE_SOLE_BELOW_HIP: float = 0.502
const PELVIS_CHUNKY_SCALE: Vector3 = Vector3(0.82, 0.68, 1.0)
const PELVIS_TUCK_UP_M: float = 0.048

const LOW_READY_ANGLE_DEG: float = 72.0
const COMBAT_AIM_SPEED_MULT: float = 0.90

const WALK_N_ORDER: Array[int] = [0, 1, 2, 3]
const UPPER_ARM_REST_SCREEN_DEG: Array[float] = [-95.55, -100.18, -97.93, -82.87, -84.45]
const UPPER_ARM_FAR_REST_SCREEN_DEG: Array[float] = [-95.55, -100.18, -97.93, -82.87, -84.45]
const FOREARM_REST_SCREEN_DEG: Array[float] = [-87.88, -85.9, -84.24, -83.53, -91.32]
# Per-column brown grip anchor offsets on weapon_sheet.png (44x24, base center 22,12) so fist wraps lower-mid brown grip below cylinder
const WEAPON_GRIP_OFFSET_PX: Array[Vector2] = [
	Vector2(-0.5, 5.0), # 0: S grip center (22.5, 17.0 - below cylinder!)
	Vector2(1.0, 5.2),  # 1: SE grip center (21.0, 17.2 - cleanly below cylinder!)
	Vector2(1.2, 4.6),  # 2: E grip center (20.8, 16.6)
	Vector2(1.0, 4.8),  # 3: NE grip center (21.0, 16.8)
	Vector2(-0.5, 4.4), # 4: N grip center (22.5, 16.4)
]
const WEAPON_MUZZLE_PX: Array[Vector2] = [
	Vector2(22.5, 7.5),
	Vector2(38.5, 7.5),
	Vector2(40.5, 7.5),
	Vector2(37.5, 8.5),
	Vector2(22.5, 6.0),
]
const WEAPON_CYLINDER_PX: Array[Vector2] = [
	Vector2(22.5, 8.5),
	Vector2(26.5, 8.5),
	Vector2(27.5, 8.5),
	Vector2(26.0, 9.5),
	Vector2(22.5, 8.5),
]

@export var move_speed: float = 6.2
@export var acceleration: float = 48.0
@export var deceleration: float = 52.0
@export var turn_momentum_factor: float = 1.35
@export var dodge_control_blend: float = 0.22
@export var facing_turn_rate_move: float = 13.5
@export var facing_turn_rate_combat: float = 24.0
@export var max_lean_deg: float = 6.5
@export var aim_hold_duration: float = 0.72
@export var aim_raise_time: float = 0.08
@export var aim_lower_time: float = 0.22
@export var combat_aim_lock_duration: float = 0.72
@export var dodge_speed: float = 13.5
@export var dodge_duration: float = 0.42
@export var dodge_cooldown: float = 0.55
@export var dodge_cost: float = 30.0
@export var dodge_iframe_duration: float = 0.24
@export var dodge_fov_punch: float = 4.5
@export var dodge_forward_dip_y: float = -0.14
@export var dodge_side_roll_deg: float = 2.0
@export var hit_iframe_duration: float = 0.52
@export var max_stamina: float = 100.0
@export var stamina_regen_rate: float = 24.0
@export var mag_size: int = 6
@export var initial_reserve_ammo: int = 18
@export var weapon_damage: int = 38
@export var fire_cooldown: float = 0.22
@export var reload_duration: float = 1.35
@export var fire_stance_duration: float = 0.40
@export_group("Jump, Crouch & Contextual Roll")
@export var jump_velocity: float = 5.6
@export var jump_gravity: float = 16.5
@export var coyote_time: float = 0.11
@export var jump_buffer_time: float = 0.12
@export var air_control_factor: float = 0.65
@export var crouch_toggle_mode: bool = true
@export var crouch_speed_mult: float = 0.50
@export var crouch_hip_drop_m: float = 0.095
@export var slide_speed_threshold: float = 3.4
@export var sprint_stick_threshold: float = 0.56
@export_group("Mantle / Climb")
@export var min_climb_height: float = 0.4
@export var max_climb_height: float = 1.65
@export var climb_check_distance: float = 0.50
@export var climb_duration: float = 0.60
@export_group("Asset Overrides (Optional)")
@export var body_sprite_override: Texture2D
@export var weapon_sprite_override: Texture2D
@export_range(0.0, 1.0) var sprite_up_normal_bias: float = 0.72
@export var use_split_ankle: bool = true
@export var debug_draw_ik: bool = false

var hp: int = 100
var max_hp: int = 100
var stamina: float = 100.0
var ammo: int = 6
var reserve_ammo: int = 18
var is_reloading: bool = false
var gameplay_active: bool = false
var training_mode: bool = false
var is_crouching: bool = false
var aim_weight: float = 0.0
var aim_hold_timer: float = 0.0
var fire_stance_timer: float = 0.0

var _crouch_blend: float = 0.0
var _coyote_timer: float = 0.0
var _jump_buffer_timer: float = 0.0
var _was_on_floor: bool = true
var _last_floor_y: float = 0.0
var _air_time: float = 0.0
var _standing_capsule_height: float = 1.48
var _standing_capsule_y: float = 0.74
var _dodge_iframe_timer: float = 0.0
var _dodge_land_dust_emitted: bool = false
var _active_roll_mode: int = RollMode.SIDE_ROLL
var _is_climbing: bool = false
var _climb_timer: float = 0.0
var _climb_start_pos: Vector3 = Vector3.ZERO
var _climb_ledge_pos: Vector3 = Vector3.ZERO
var _climb_edge_grab_pos: Vector3 = Vector3.ZERO
var _climb_wall_pos: Vector3 = Vector3.ZERO
var _climb_dir: Vector3 = Vector3.FORWARD
var _climb_shadow_y: float = 0.015

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _aim_dir_xz: Vector2 = Vector2.DOWN
var _aim_world_point: Vector3 = Vector3(0.0, 0.85, 2.0)
var _aim_target_is_enemy: bool = false
var _aim_elevation_deg: float = 0.0
var _body_facing_xz: Vector2 = Vector2.DOWN
var _combat_aim_lock_timer: float = 0.0
var _facing_row: int = 0
var _facing_flip: bool = false
var _walk_phase: float = 0.0
var _prev_step_half: int = 0
var _dodge_timer: float = 0.0
var _dodge_cd_timer: float = 0.0
var _dodge_dir: Vector3 = Vector3.BACK
var _dodge_is_side_dash: bool = false
var _dodge_side_sign: float = 1.0
var _dodge_afterimage_stage: int = 0
var _stamina_regen_delay: float = 0.0
var _fire_cd_timer: float = 0.0
var _muzzle_timer: float = 0.0
var _recoil_kick_dist: float = 0.0
var _recoil_kick_vel: float = 0.0
var _muzzle_flip_deg: float = 0.0
var _muzzle_flip_vel: float = 0.0
var _torso_recoil_deg: float = 0.0
var _torso_recoil_vel: float = 0.0
var _hip_recoil_offset: Vector3 = Vector3.ZERO
var _weapon_contrast_tint: Color = Color.WHITE
var _debug_ik_mesh_inst: MeshInstance3D
var _debug_ik_mesh: ImmediateMesh
var _lean_smooth_deg: float = 0.0
var _torso_lean_forward_rad: float = 0.0
var _step_dust: CPUParticles3D
var _grass_trail_pos: Vector3 = Vector3.ZERO
var _grass_dodge_boost: float = 0.0
var _is_dead: bool = false
var _hit_flash_timer: float = 0.0
var _iframe_timer: float = 0.0
var _return_to_move_delay: float = 0.0
var _was_combat_locked: bool = false
var _fire_block_timer: float = 0.0
var _occluded_objs: Array[Node] = []
var _squash_tween: Tween
var _night_tween: Tween
var _env_tint_tween: Tween
var _env_tint: Color = Color(1.0, 0.98, 0.94, 1.0)
var _body_modulate: Color = Color.WHITE
var _was_moving: bool = false
var _was_dodging: bool = false
var _peak_speed_before_stop: float = 0.0
var _reload_shells_ejected: bool = false
var _last_foot_tip_l_y: float = 0.0
var _last_foot_tip_r_y: float = 0.0
var _last_ground_lift_y: float = 0.0
var _last_body_roll_deg: float = 0.0
var _all_part_sprites: Array[Sprite3D] = []
var _shoulder_cap_l: Sprite3D
var _shoulder_cap_r: Sprite3D
var _atmo_preset: int = 0
var _beam_cone: MeshInstance3D
var _beam_cone_cross: Node3D
var _beam_cone_mat: ShaderMaterial
var _beam_quad_mat: ShaderMaterial
var _weapon_led_dot: MeshInstance3D
var _flashlight_mount: Node3D
var _flashlight_lens_tip: Marker3D
var _shadow_caster_root: Node3D
var _shadow_mirrors: Dictionary = {}
var _sun_horiz_dir: Vector3 = Vector3(-0.573, 0.0, -0.819).normalized()
var _last_weap_world_dir: Vector3 = Vector3.BACK
var auto_turntable_enabled: bool = false
var _turntable_angle_rad: float = 0.0
var _smooth_roll_uarm_l: float = 0.0
var _smooth_roll_uarm_r: float = 0.0
var _smooth_roll_farm_l: float = 0.0
var _smooth_roll_farm_r: float = 0.0
var _smooth_roll_weapon: float = 0.0
var _arm_roll_snap: bool = true
var _last_roll_smooth_t: float = 1.0
var _flashlight_dir: Vector3 = Vector3.BACK

@onready var health_comp: HealthComponent = $HealthComponent
@onready var collision_shape: CollisionShape3D = $CollisionShape3D
@onready var input_ctrl: InputController = $InputController
@onready var rig_root: Node3D = $RigRoot
@onready var ground_shadow: MeshInstance3D = $RigRoot/GroundShadow
@onready var hip_pivot: Node3D = $RigRoot/HipPivot
@onready var body_plane_root: Node3D = $RigRoot/HipPivot/BodyPlaneRoot
@onready var pelvis_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/PelvisSprite
@onready var legs_walk_s_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/LegsWalkSSprite
@onready var legs_walk_n_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/LegsWalkNSprite
@onready var torso_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot
@onready var torso_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/TorsoSprite
@onready var backpack_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/BackpackSprite
@onready var head_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/HeadPivot
@onready var head_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/HeadPivot/HeadSprite
@onready var shoulder_l_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderLPivot
@onready var upper_arm_l_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderLPivot/UpperArmLSprite
@onready var elbow_l_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderLPivot/ElbowLPivot
@onready var elbow_cap_l: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderLPivot/ElbowLPivot/ElbowCapL
@onready var forearm_l_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderLPivot/ElbowLPivot/ForearmLSprite
@onready var shoulder_r_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderRPivot
@onready var upper_arm_r_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderRPivot/UpperArmRSprite
@onready var elbow_r_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderRPivot/ElbowRPivot
@onready var elbow_cap_r: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderRPivot/ElbowRPivot/ElbowCapR
@onready var forearm_r_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/ShoulderRPivot/ElbowRPivot/ForearmRSprite
@onready var weapon_pivot: Node3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot
@onready var weapon_sprite: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/WeaponSprite
@onready var grip_target_r: Marker3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/GripTargetR
@onready var grip_target_l: Marker3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/GripTargetL
@onready var muzzle_point: Marker3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/WeaponSprite/MuzzlePoint
@onready var muzzle_flash: Sprite3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/WeaponSprite/MuzzlePoint/MuzzleFlash
@onready var muzzle_light: OmniLight3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/WeaponSprite/MuzzlePoint/MuzzleLight
@onready var casing_eject_point: Marker3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/WeaponSprite/CasingEjectPoint
@onready var hip_l_pivot: Node3D = $RigRoot/HipPivot/HipLPivot
@onready var thigh_l_sprite: Sprite3D = $RigRoot/HipPivot/HipLPivot/ThighLSprite
@onready var knee_l_pivot: Node3D = $RigRoot/HipPivot/HipLPivot/KneeLPivot
@onready var knee_cap_l: Sprite3D = $RigRoot/HipPivot/HipLPivot/KneeLPivot/KneeCapL
@onready var shin_l_sprite: Sprite3D = $RigRoot/HipPivot/HipLPivot/KneeLPivot/ShinLSprite
@onready var ankle_l_pivot: Node3D = $RigRoot/HipPivot/HipLPivot/KneeLPivot/AnkleLPivot
@onready var boot_l_sprite: Sprite3D = $RigRoot/HipPivot/HipLPivot/KneeLPivot/AnkleLPivot/BootLSprite
@onready var hip_r_pivot: Node3D = $RigRoot/HipPivot/HipRPivot
@onready var thigh_r_sprite: Sprite3D = $RigRoot/HipPivot/HipRPivot/ThighRSprite
@onready var knee_r_pivot: Node3D = $RigRoot/HipPivot/HipRPivot/KneeRPivot
@onready var knee_cap_r: Sprite3D = $RigRoot/HipPivot/HipRPivot/KneeRPivot/KneeCapR
@onready var shin_r_sprite: Sprite3D = $RigRoot/HipPivot/HipRPivot/KneeRPivot/ShinRSprite
@onready var ankle_r_pivot: Node3D = $RigRoot/HipPivot/HipRPivot/KneeRPivot/AnkleRPivot
@onready var boot_r_sprite: Sprite3D = $RigRoot/HipPivot/HipRPivot/KneeRPivot/AnkleRPivot/BootRSprite
@onready var night_fill_light: OmniLight3D = $NightFillLight
@onready var flashlight: SpotLight3D = $RigRoot/HipPivot/BodyPlaneRoot/TorsoPivot/WeaponPivot/WeaponFlashlight
@onready var dust_particles: CPUParticles3D = $DustParticles
@onready var reload_bar_3d: Node3D = $ReloadBar3D
@onready var reload_bg: MeshInstance3D = $ReloadBar3D/BgMesh
@onready var reload_fill: MeshInstance3D = $ReloadBar3D/FillMesh
@onready var camera_rig: CameraRig = $CameraRig
@onready var camera: Camera3D = $CameraRig/SpringArm3D/Camera3D
@onready var reload_timer: Timer = $ReloadTimer


func _ready() -> void:
	add_to_group("player")
	if is_instance_valid(collision_shape) and collision_shape.shape is CapsuleShape3D:
		collision_shape.shape = (collision_shape.shape as CapsuleShape3D).duplicate()
		_standing_capsule_height = (collision_shape.shape as CapsuleShape3D).height
		_standing_capsule_y = collision_shape.position.y
	_apply_asset_hooks()
	health_comp.setup(max_hp)
	health_comp.health_changed.connect(_on_health_changed)
	health_comp.died.connect(_on_health_died)
	input_ctrl.dodge_triggered.connect(try_dodge)
	input_ctrl.jump_triggered.connect(request_jump)
	input_ctrl.crouch_slide_triggered.connect(_on_crouch_slide_input_pressed)
	input_ctrl.crouch_released.connect(_on_crouch_input_released)
	input_ctrl.reload_triggered.connect(try_reload)
	input_ctrl.flashlight_toggled_input.connect(toggle_flashlight)
	input_ctrl.fire_triggered.connect(func() -> void: _try_fire(false))
	camera_rig.preset_changed.connect(func(p_name: String) -> void: camera_preset_changed.emit(p_name))
	hp = health_comp.current_health
	ammo = mag_size
	reserve_ammo = initial_reserve_ammo
	reload_timer.wait_time = reload_duration
	camera_rig.setup(self, get_rid())
	_setup_reload_bar_materials()
	_setup_step_dust_particles()
	_setup_weapon_flashlight_fx()
	_setup_shadow_caster_rig()
	_update_flashlight_weather_visuals(true)
	_grass_trail_pos = global_position
	RenderingServer.global_shader_parameter_set("player_pos", global_position)
	RenderingServer.global_shader_parameter_set("player_trail_pos", _grass_trail_pos)
	RenderingServer.global_shader_parameter_set("grass_dodge_boost", 0.0)
	flashlight_toggled.emit(flashlight.visible)
	_emit_stats()


func _apply_asset_hooks() -> void:
	_ensure_shoulder_caps()
	_all_part_sprites = [
		pelvis_sprite,
		legs_walk_s_sprite,
		legs_walk_n_sprite,
		torso_sprite,
		backpack_sprite,
		head_sprite,
		_shoulder_cap_l,
		upper_arm_l_sprite,
		elbow_cap_l,
		forearm_l_sprite,
		_shoulder_cap_r,
		upper_arm_r_sprite,
		elbow_cap_r,
		forearm_r_sprite,
		weapon_sprite,
		thigh_l_sprite,
		knee_cap_l,
		shin_l_sprite,
		boot_l_sprite,
		thigh_r_sprite,
		knee_cap_r,
		shin_r_sprite,
		boot_r_sprite,
	]

	pelvis_sprite.texture = TEX_PELVIS
	legs_walk_s_sprite.texture = TEX_LEGS_WALK_S
	legs_walk_n_sprite.texture = TEX_LEGS_WALK_N
	torso_sprite.texture = TEX_TORSO
	backpack_sprite.texture = TEX_BACKPACK
	head_sprite.texture = TEX_HEAD
	upper_arm_l_sprite.texture = TEX_UPPER_ARM
	elbow_cap_l.texture = TEX_ELBOW_CAP
	forearm_l_sprite.texture = TEX_FOREARM
	upper_arm_r_sprite.texture = TEX_UPPER_ARM
	elbow_cap_r.texture = TEX_ELBOW_CAP
	forearm_r_sprite.texture = TEX_FOREARM
	weapon_sprite.texture = weapon_sprite_override if weapon_sprite_override != null else TEX_WEAPON
	thigh_l_sprite.texture = TEX_THIGH
	knee_cap_l.texture = TEX_KNEE_CAP
	shin_l_sprite.texture = TEX_SHIN_ONLY if use_split_ankle else TEX_SHIN_BOOT_CLEAN
	boot_l_sprite.texture = TEX_BOOT
	thigh_r_sprite.texture = TEX_THIGH
	knee_cap_r.texture = TEX_KNEE_CAP
	shin_r_sprite.texture = TEX_SHIN_ONLY if use_split_ankle else TEX_SHIN_BOOT_CLEAN
	boot_r_sprite.texture = TEX_BOOT
	_configure_head_torso_pack_hooks()

	var single_frame_sprites := [elbow_cap_l, elbow_cap_r, knee_cap_l, knee_cap_r, _shoulder_cap_l, _shoulder_cap_r]
	var walk4_sprites := [legs_walk_s_sprite, legs_walk_n_sprite]
	for sp in _all_part_sprites:
		sp.visible = not walk4_sprites.has(sp)
		if single_frame_sprites.has(sp):
			sp.hframes = 1
		elif walk4_sprites.has(sp):
			sp.hframes = 4
		elif _is_16dir_rig():
			sp.hframes = 9
		else:
			sp.hframes = 5
		sp.vframes = 1
		sp.pixel_size = HEAD_PIXEL_SIZE if sp == head_sprite else (WEAPON_PIXEL_SIZE if sp == weapon_sprite else MODULAR_PIXEL_SIZE)
		sp.shaded = false
		sp.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		sp.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		sp.material_override = null
		# Manual camera-aligned Y-billboard (BILLBOARD_DISABLED) lets Torso/Head/Backpack lean during slides
		sp.billboard = BaseMaterial3D.BILLBOARD_DISABLED
		sp.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD

	_set_body_modulate(Color.WHITE)


func _set_body_modulate(col: Color) -> void:
	_body_modulate = col
	_apply_combined_modulate()


func _apply_combined_modulate() -> void:
	var combined := Color(
		_env_tint.r * _body_modulate.r,
		_env_tint.g * _body_modulate.g,
		_env_tint.b * _body_modulate.b,
		clampf(_body_modulate.a, 0.0, 1.0)
	)
	var use_alpha_blend := combined.a < 0.99
	for sp in _all_part_sprites:
		if not is_instance_valid(sp):
			continue
		if sp == weapon_sprite:
			sp.modulate = Color(
				combined.r * _weapon_contrast_tint.r,
				combined.g * _weapon_contrast_tint.g,
				combined.b * _weapon_contrast_tint.b,
				combined.a
			)
		else:
			sp.modulate = combined
		sp.alpha_cut = SpriteBase3D.ALPHA_CUT_DISABLED if use_alpha_blend else SpriteBase3D.ALPHA_CUT_DISCARD


func _setup_step_dust_particles() -> void:
	_step_dust = CPUParticles3D.new()
	_step_dust.name = "StepDustParticles"
	_step_dust.position = Vector3(0.0, 0.05, 0.0)
	_step_dust.emitting = false
	_step_dust.amount = 6
	_step_dust.lifetime = 0.28
	_step_dust.one_shot = true
	_step_dust.explosiveness = 0.92
	_step_dust.local_coords = false
	var step_mesh := BoxMesh.new()
	step_mesh.size = Vector3(0.075, 0.075, 0.075)
	var step_mat := StandardMaterial3D.new()
	step_mat.albedo_color = Color(0.64, 0.54, 0.42, 0.72)
	step_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	step_mat.roughness = 0.95
	step_mesh.material = step_mat
	_step_dust.mesh = step_mesh
	_step_dust.direction = Vector3(0.0, 0.8, 0.0)
	_step_dust.spread = 55.0
	_step_dust.gravity = Vector3(0.0, -4.0, 0.0)
	_step_dust.initial_velocity_min = 0.65
	_step_dust.initial_velocity_max = 1.45
	_step_dust.scale_amount_min = 0.65
	_step_dust.scale_amount_max = 1.15
	add_child(_step_dust)


func _setup_reload_bar_materials() -> void:
	var bg_mat := StandardMaterial3D.new()
	bg_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bg_mat.albedo_color = Color(0.06, 0.08, 0.07, 0.85)
	bg_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bg_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	reload_bg.material_override = bg_mat

	var fill_mat := StandardMaterial3D.new()
	fill_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fill_mat.albedo_color = Color(0.95, 0.78, 0.25, 0.95)
	fill_mat.emission_enabled = true
	fill_mat.emission = Color(0.95, 0.78, 0.25, 1.0)
	fill_mat.emission_energy_multiplier = 1.25
	fill_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	reload_fill.material_override = fill_mat


func set_gameplay_active(active: bool) -> void:
	gameplay_active = active
	camera.current = active
	camera_rig.set_orbit_enabled(active and not _is_dead)


func set_training_mode(enabled: bool) -> void:
	training_mode = enabled
	if enabled:
		hp = max_hp
		stamina = max_stamina
		_dodge_cd_timer = 0.0
		_stamina_regen_delay = 0.0
		reserve_ammo = maxi(reserve_ammo, initial_reserve_ammo)
		_emit_stats()


func block_fire_briefly(duration: float = 0.2) -> void:
	_fire_block_timer = maxf(_fire_block_timer, duration)


func is_dodging() -> bool:
	return _dodge_timer > 0.0


func _clear_afterimages() -> void:
	for node in get_tree().get_nodes_in_group("dodge_afterimages"):
		if is_instance_valid(node):
			node.queue_free()


func reset_for_menu() -> void:
	gameplay_active = false
	_is_dead = false
	is_reloading = false
	reload_timer.stop()
	global_position = Vector3(0.0, 0.1, 2.0)
	velocity = Vector3.ZERO
	aim_weight = 0.0
	aim_hold_timer = 0.0
	fire_stance_timer = 0.0
	_is_climbing = false
	_climb_timer = 0.0
	_climb_start_pos = Vector3.ZERO
	_climb_ledge_pos = Vector3.ZERO
	_climb_edge_grab_pos = Vector3.ZERO
	_climb_dir = Vector3.FORWARD
	_climb_shadow_y = 0.015
	if is_instance_valid(collision_shape):
		collision_shape.disabled = false
	_dodge_timer = 0.0
	_dodge_cd_timer = 0.0
	_dodge_iframe_timer = 0.0
	_dodge_land_dust_emitted = false
	_dodge_afterimage_stage = 0
	is_crouching = false
	_crouch_blend = 0.0
	_coyote_timer = 0.0
	_jump_buffer_timer = 0.0
	_was_on_floor = true
	_last_floor_y = 0.1
	_air_time = 0.0
	_update_crouch_collision(0.0)
	_fire_cd_timer = 0.0
	_iframe_timer = 0.0
	_muzzle_timer = 0.0
	_hit_flash_timer = 0.0
	muzzle_flash.visible = false
	muzzle_light.visible = false
	reload_bar_3d.visible = false
	flashlight.visible = false
	_update_flashlight_weather_visuals(true)
	camera_rig.set_orbit_enabled(false)
	camera_rig.reset_orientation()
	camera.current = false
	_reset_rig_transforms()
	_set_body_modulate(Color.WHITE)
	_aim_dir_xz = Vector2.DOWN
	_aim_world_point = global_position + Vector3(0.0, 0.85, 4.0)
	_aim_target_is_enemy = false
	_aim_elevation_deg = 0.0
	_body_facing_xz = Vector2.DOWN
	_combat_aim_lock_timer = 0.0
	auto_turntable_enabled = false
	_turntable_angle_rad = 0.0
	_return_to_move_delay = 0.0
	_was_combat_locked = false
	_facing_row = 0
	_facing_flip = false
	dust_particles.emitting = false
	if _step_dust:
		_step_dust.emitting = false
	_was_moving = false
	_was_dodging = false
	_peak_speed_before_stop = 0.0
	_walk_phase = 0.0
	_prev_step_half = 0
	_reload_shells_ejected = false
	_reset_recoil_springs()
	_lean_smooth_deg = 0.0
	_torso_lean_forward_rad = 0.0
	_grass_trail_pos = global_position
	_grass_dodge_boost = 0.0
	_clear_occluded_objects()
	_clear_afterimages()
	input_ctrl.reset_inputs()
	RenderingServer.global_shader_parameter_set("player_pos", global_position)
	RenderingServer.global_shader_parameter_set("player_trail_pos", _grass_trail_pos)
	RenderingServer.global_shader_parameter_set("grass_dodge_boost", 0.0)
	_update_procedural_anim(0.016)


func reset_for_gameplay() -> void:
	_is_dead = false
	is_reloading = false
	reload_timer.stop()
	global_position = Vector3(0.0, 0.1, 2.0)
	velocity = Vector3.ZERO
	health_comp.setup(max_hp)
	hp = health_comp.current_health
	stamina = max_stamina
	ammo = mag_size
	reserve_ammo = initial_reserve_ammo
	aim_weight = 0.0
	aim_hold_timer = 0.0
	fire_stance_timer = 0.0
	_is_climbing = false
	_climb_timer = 0.0
	_climb_start_pos = Vector3.ZERO
	_climb_ledge_pos = Vector3.ZERO
	_climb_edge_grab_pos = Vector3.ZERO
	_climb_dir = Vector3.FORWARD
	_climb_shadow_y = 0.015
	if is_instance_valid(collision_shape):
		collision_shape.disabled = false
	_dodge_timer = 0.0
	_dodge_cd_timer = 0.0
	_dodge_iframe_timer = 0.0
	_dodge_land_dust_emitted = false
	_dodge_afterimage_stage = 0
	is_crouching = false
	_crouch_blend = 0.0
	_coyote_timer = 0.0
	_jump_buffer_timer = 0.0
	_was_on_floor = true
	_last_floor_y = 0.1
	_air_time = 0.0
	_update_crouch_collision(0.0)
	_fire_cd_timer = 0.0
	_iframe_timer = 0.0
	_muzzle_timer = 0.0
	_hit_flash_timer = 0.0
	_stamina_regen_delay = 0.0
	muzzle_flash.visible = false
	muzzle_light.visible = false
	reload_bar_3d.visible = false
	flashlight.visible = (_atmo_preset == 2)
	_update_flashlight_weather_visuals(true)
	flashlight_toggled.emit(flashlight.visible)
	_reset_rig_transforms()
	_set_body_modulate(Color.WHITE)
	_aim_dir_xz = Vector2.DOWN
	_aim_world_point = global_position + Vector3(0.0, 0.85, 4.0)
	_aim_target_is_enemy = false
	_aim_elevation_deg = 0.0
	_body_facing_xz = Vector2.DOWN
	_combat_aim_lock_timer = 0.0
	auto_turntable_enabled = false
	_turntable_angle_rad = 0.0
	_return_to_move_delay = 0.0
	_was_combat_locked = false
	_facing_row = 0
	_facing_flip = false
	dust_particles.emitting = false
	if _step_dust:
		_step_dust.emitting = false
	_was_moving = false
	_was_dodging = false
	_peak_speed_before_stop = 0.0
	_walk_phase = 0.0
	_prev_step_half = 0
	_reload_shells_ejected = false
	_reset_recoil_springs()
	_lean_smooth_deg = 0.0
	_torso_lean_forward_rad = 0.0
	_grass_trail_pos = global_position
	_grass_dodge_boost = 0.0
	_clear_occluded_objects()
	_clear_afterimages()
	input_ctrl.reset_inputs()
	RenderingServer.global_shader_parameter_set("player_pos", global_position)
	RenderingServer.global_shader_parameter_set("player_trail_pos", _grass_trail_pos)
	RenderingServer.global_shader_parameter_set("grass_dodge_boost", 0.0)
	camera_rig.reset_orientation()
	set_gameplay_active(true)
	block_fire_briefly(0.22)
	call_deferred("sync_initial_aim_and_pose")
	_emit_stats()


func _reset_recoil_springs() -> void:
	_recoil_kick_dist = 0.0
	_recoil_kick_vel = 0.0
	_muzzle_flip_deg = 0.0
	_muzzle_flip_vel = 0.0
	_torso_recoil_deg = 0.0
	_torso_recoil_vel = 0.0
	_hip_recoil_offset = Vector3.ZERO


func _reset_rig_transforms() -> void:
	_arm_roll_snap = true
	_smooth_roll_uarm_l = 0.0
	_smooth_roll_uarm_r = 0.0
	_smooth_roll_farm_l = 0.0
	_smooth_roll_farm_r = 0.0
	_smooth_roll_weapon = 0.0
	rig_root.position = Vector3.ZERO
	rig_root.scale = Vector3.ONE
	ground_shadow.position = Vector3(0.0, 0.012, 0.0)
	ground_shadow.scale = Vector3.ONE
	hip_pivot.position = Vector3(0.0, HIP_BASE_Y, 0.0)
	body_plane_root.position = Vector3.ZERO
	body_plane_root.rotation = Vector3.ZERO
	body_plane_root.scale = Vector3.ONE
	torso_pivot.position = Vector3(0.0, TORSO_HIP_OFFSET_Y, 0.0)
	head_pivot.position = Vector3(0.0, HEAD_TORSO_OFFSET_Y, 0.0)
	for sp in _all_part_sprites:
		if is_instance_valid(sp):
			sp.frame = 0
			sp.flip_h = false
			sp.position = Vector3.ZERO
			sp.rotation = Vector3.ZERO
			sp.scale = Vector3.ONE


func sync_initial_aim_and_pose() -> void:
	if not is_inside_tree() or not gameplay_active or _is_dead:
		return
	_arm_roll_snap = true
	camera_rig.snap_to_target()
	input_ctrl.update_inputs()
	_update_aim_and_facing(true)
	camera_rig.set_aim_hint(_aim_dir_xz)
	_update_procedural_anim(0.016)


func cycle_camera_preset() -> String:
	return camera_rig.cycle_preset()


func set_camera_preset(idx: int) -> void:
	camera_rig.apply_preset(idx, false)


func set_night_fill_active(is_night: bool) -> void:
	var target_e := 0.20 if is_night else 0.0
	if _night_tween and _night_tween.is_valid():
		_night_tween.kill()
	_night_tween = create_tween()
	_night_tween.tween_property(night_fill_light, "light_energy", target_e, 0.75)


func set_atmosphere_mood(preset: int, instant: bool = false) -> void:
	var prev_preset := _atmo_preset
	_atmo_preset = preset
	if preset == 2 and prev_preset != 2:
		if not flashlight.visible:
			flashlight.visible = true
			flashlight_toggled.emit(true)
	var target := Color(1.0, 0.98, 0.94, 1.0)
	if preset == 1: # BERKABUT
		target = Color(0.84, 0.90, 0.90, 1.0)
	elif preset == 2: # MALAM
		target = Color(0.58, 0.65, 0.78, 1.0)
	_update_flashlight_weather_visuals(instant)
	if _env_tint_tween and _env_tint_tween.is_valid():
		_env_tint_tween.kill()
	if instant:
		_set_env_tint(target)
	else:
		_env_tint_tween = create_tween()
		_env_tint_tween.tween_method(_set_env_tint, _env_tint, target, 0.75)


func _set_env_tint(col: Color) -> void:
	_env_tint = col
	_apply_combined_modulate()


func take_damage(amount: int) -> void:
	if _is_dead or training_mode or _dodge_iframe_timer > 0.0 or _iframe_timer > 0.0 or amount <= 0:
		return
	_iframe_timer = hit_iframe_duration
	_hit_flash_timer = 0.14
	_set_body_modulate(Color(2.2, 0.52, 0.52, 1.0))
	camera_rig.add_trauma(0.38)
	AudioManager.play_sfx(&"player_hurt", -1.5)
	player_hit.emit()
	health_comp.take_damage(amount)


func add_ammo(amount: int) -> bool:
	if _is_dead or amount <= 0:
		return false
	reserve_ammo += amount
	_emit_stats()
	return true


func heal_hp(amount: int) -> int:
	if _is_dead or amount <= 0:
		return 0
	return health_comp.heal(amount)


func _on_health_changed(current_hp: int, new_max: int) -> void:
	hp = current_hp
	max_hp = new_max
	_emit_stats()


func _on_health_died() -> void:
	if _is_dead:
		return
	_is_dead = true
	_is_climbing = false
	if is_instance_valid(collision_shape):
		collision_shape.disabled = false
	died.emit()


func _unhandled_input(event: InputEvent) -> void:
	if not gameplay_active or _is_dead:
		return
	input_ctrl.handle_unhandled_input(event)


func toggle_flashlight() -> void:
	if not gameplay_active or _is_dead:
		return
	flashlight.visible = not flashlight.visible
	_update_flashlight_weather_visuals(true)
	AudioManager.play_sfx(&"flashlight", -4.0)
	flashlight_toggled.emit(flashlight.visible)


func can_dodge_cooldown() -> bool:
	return _dodge_timer <= 0.0 and _dodge_cd_timer <= 0.0 and not _is_climbing


func can_jump_now() -> bool:
	return gameplay_active and not _is_dead and not _is_climbing and (_coyote_timer > 0.0 or is_on_floor())


func request_jump() -> bool:
	if not gameplay_active or _is_dead or _is_climbing:
		return false
	if _try_start_climb():
		return true
	_jump_buffer_timer = jump_buffer_time
	return true


func set_crouch_pressed(active: bool) -> void:
	if not gameplay_active or _is_dead or _is_climbing:
		return
	if active:
		if is_above_slide_threshold() and can_dodge_cooldown() and (training_mode or stamina >= dodge_cost):
			is_crouching = false
			_try_dodge()
		else:
			is_crouching = true
	else:
		is_crouching = false


func toggle_crouch() -> void:
	if not gameplay_active or _is_dead or _dodge_timer > 0.0 or _is_climbing:
		return
	is_crouching = not is_crouching


func request_roll_or_crouch() -> String:
	if not gameplay_active or _is_dead or _is_climbing:
		return "none"
	if is_above_slide_threshold() and can_dodge_cooldown() and (training_mode or stamina >= dodge_cost):
		is_crouching = false
		_try_dodge()
		return "roll"
	toggle_crouch()
	return "crouch" if is_crouching else "stand"


func request_slide_or_crouch() -> String:
	return request_roll_or_crouch()


func is_above_slide_threshold() -> bool:
	if _dodge_timer > 0.0:
		return false
	var horiz_speed := Vector2(velocity.x, velocity.z).length()
	var stick_mag := input_ctrl.move_vector.length()
	var moving_input := stick_mag >= sprint_stick_threshold
	var shift_sprint := input_ctrl.is_sprinting and stick_mag > 0.05
	if is_crouching and not shift_sprint:
		return false
	return ((horiz_speed >= slide_speed_threshold or stick_mag >= 0.85) and moving_input) or shift_sprint


func get_contextual_crouch_action() -> String:
	if is_above_slide_threshold() and can_dodge_cooldown() and (training_mode or stamina >= dodge_cost):
		return "ROLL"
	return "BERDIRI" if is_crouching else "JONGKOK"


func _on_crouch_slide_input_pressed() -> void:
	if crouch_toggle_mode:
		request_roll_or_crouch()
	else:
		set_crouch_pressed(true)


func _on_crouch_input_released() -> void:
	if not crouch_toggle_mode:
		set_crouch_pressed(false)


func _update_crouch_collision(drop_blend: float) -> void:
	if not is_instance_valid(collision_shape) or not (collision_shape.shape is CapsuleShape3D):
		return
	var cap := collision_shape.shape as CapsuleShape3D
	var min_h := cap.radius * 2.0
	var crouch_h := maxf(min_h, _standing_capsule_height - 0.32)
	var target_h := lerpf(_standing_capsule_height, crouch_h, clampf(drop_blend, 0.0, 1.0))
	cap.height = target_h
	collision_shape.position.y = target_h * 0.5


func _physics_process(delta: float) -> void:
	if _fire_block_timer > 0.0:
		_fire_block_timer = maxf(0.0, _fire_block_timer - delta)
	if not gameplay_active or _is_dead:
		RenderingServer.global_shader_parameter_set("player_pos", global_position)
		return
	if _hit_flash_timer > 0.0:
		_hit_flash_timer -= delta
		if _hit_flash_timer <= 0.0:
			_set_body_modulate(Color(1.0, 1.0, 1.0, _body_modulate.a))
	if _iframe_timer > 0.0:
		_iframe_timer = maxf(0.0, _iframe_timer - delta)
		var next_a := 1.0
		if _iframe_timer > 0.0:
			next_a = 0.58 if int(_iframe_timer * 18.0) % 2 == 0 else 1.0
		_set_body_modulate(Color(_body_modulate.r, _body_modulate.g, _body_modulate.b, next_a))

	if _is_climbing:
		input_ctrl.update_inputs()
		_climb_timer += delta
		var climb_t := clampf(_climb_timer / maxf(climb_duration, 0.05), 0.0, 1.0)
		var wants_move_climb := input_ctrl.move_vector.length() > 0.05
		var pullup_y := maxf(_climb_start_pos.y + 0.03, _climb_ledge_pos.y - 0.36)

		var cur_xz: Vector3
		var cur_y: float
		if climb_t < 0.22:
			# Fase 1 (0.00 -> 0.22): Reach & Grab - pull flush against obstacle face
			var f1 := smoothstep(0.0, 0.22, climb_t)
			cur_xz = _climb_start_pos.lerp(_climb_wall_pos, f1)
			cur_y = _climb_start_pos.y + sin(f1 * PI * 0.5) * 0.03
		elif climb_t < 0.52:
			# Fase 2 (0.22 -> 0.52): Pull-Up - lift chest to obstacle lip
			var f2 := smoothstep(0.22, 0.52, climb_t)
			cur_xz = _climb_wall_pos
			cur_y = lerpf(_climb_start_pos.y + 0.03, pullup_y, f2)
		elif climb_t < 0.80:
			# Fase 3 (0.52 -> 0.80): Knee-Up / Step Over - drive onto ledge_top_pos
			var f3 := smoothstep(0.52, 0.80, climb_t)
			cur_xz = _climb_wall_pos.lerp(_climb_ledge_pos, f3)
			cur_y = lerpf(pullup_y, _climb_ledge_pos.y + 0.04, f3)
		else:
			# Fase 4 (0.80 -> 1.00): Stand & Recover cleanly on top
			var f4 := smoothstep(0.80, 1.0, climb_t)
			cur_xz = _climb_ledge_pos
			cur_y = lerpf(_climb_ledge_pos.y + 0.04, _climb_ledge_pos.y, f4)

		global_position = Vector3(cur_xz.x, cur_y, cur_xz.z)
		velocity = Vector3.ZERO
		_body_facing_xz = Vector2(_climb_dir.x, _climb_dir.z).normalized()
		aim_hold_timer = 0.0
		fire_stance_timer = 0.0
		if climb_t >= 0.80 and wants_move_climb:
			aim_weight = move_toward(aim_weight, 1.0, delta / maxf(aim_raise_time, 0.01))
		else:
			aim_weight = move_toward(aim_weight, 0.0, delta / maxf(aim_lower_time, 0.01))

		var sp_climb := get_world_3d().direct_space_state
		if sp_climb != null:
			var sh_q := PhysicsRayQueryParameters3D.create(
				Vector3(global_position.x, maxf(global_position.y, _climb_ledge_pos.y) + 0.25, global_position.z),
				Vector3(global_position.x, minf(_climb_start_pos.y, 0.0) - 0.5, global_position.z),
				97,
				[get_rid()]
			)
			var sh_hit := sp_climb.intersect_ray(sh_q)
			_climb_shadow_y = float(sh_hit.position.y) if not sh_hit.is_empty() else _climb_start_pos.y

		if climb_t >= 1.0:
			_is_climbing = false
			global_position = _climb_ledge_pos
			velocity = Vector3.ZERO
			_last_floor_y = _climb_ledge_pos.y
			_was_on_floor = true
			_coyote_timer = coyote_time
			if is_instance_valid(collision_shape):
				collision_shape.disabled = false
			_trigger_squash(1.12, 0.88, 0.14)
			AudioManager.play_sfx(&"footstep", -4.0)
			if _step_dust:
				_step_dust.position = Vector3(0.0, 0.05, 0.0)
				_step_dust.restart()

		_grass_trail_pos = _grass_trail_pos.lerp(global_position, clampf(delta * 4.5, 0.0, 1.0))
		_grass_dodge_boost = lerpf(_grass_dodge_boost, 0.0, clampf(delta * 5.2, 0.0, 1.0))
		RenderingServer.global_shader_parameter_set("player_pos", global_position)
		RenderingServer.global_shader_parameter_set("player_trail_pos", _grass_trail_pos)
		RenderingServer.global_shader_parameter_set("grass_dodge_boost", _grass_dodge_boost)
		_step_rig_extension(delta, false)
		_update_aim_and_facing(true)
		camera_rig.set_motion_hint(_aim_dir_xz, velocity)
		_update_procedural_anim(delta)
		_update_muzzle_flash(delta)
		_update_reload_bar()
		_update_camera_occlusion()
		return

	var on_floor_now := is_on_floor()
	if on_floor_now:
		_last_floor_y = global_position.y
		_coyote_timer = coyote_time
		if not _was_on_floor and _air_time > 0.08:
			_trigger_squash(1.13, 0.87, 0.16)
			AudioManager.play_sfx(&"footstep", -4.0)
			if _step_dust:
				_step_dust.position = Vector3(0.0, 0.05, 0.0)
				_step_dust.restart()
		_air_time = 0.0
		velocity.y = 0.0
	else:
		_air_time += delta
		_coyote_timer = maxf(0.0, _coyote_timer - delta)
		velocity.y -= jump_gravity * delta
	_was_on_floor = on_floor_now

	if _jump_buffer_timer > 0.0:
		_jump_buffer_timer = maxf(0.0, _jump_buffer_timer - delta)
		if _try_start_climb():
			_jump_buffer_timer = 0.0
			return
		if _coyote_timer > 0.0:
			velocity.y = jump_velocity
			_jump_buffer_timer = 0.0
			_coyote_timer = 0.0
			_was_on_floor = false
			is_crouching = false
			if _dodge_timer > 0.0:
				_dodge_timer = 0.0
				_was_dodging = false
				_dodge_afterimage_stage = 0
				camera_rig.set_dodge_camera_effect(0.0, 0.0, 0.0)
			_trigger_squash(0.90, 1.12, 0.14)
			AudioManager.play_sfx(&"dodge", -7.5)
			if _step_dust:
				_step_dust.position = Vector3(0.0, 0.05, 0.0)
				_step_dust.restart()

	var crouch_target := 1.0 if (is_crouching and on_floor_now and _dodge_timer <= 0.0) else 0.0
	_crouch_blend = move_toward(_crouch_blend, crouch_target, delta / 0.14)
	_update_crouch_collision(1.0 if _dodge_timer > 0.0 else _crouch_blend)

	if _fire_cd_timer > 0.0:
		_fire_cd_timer = maxf(0.0, _fire_cd_timer - delta)
	if _dodge_cd_timer > 0.0:
		_dodge_cd_timer = maxf(0.0, _dodge_cd_timer - delta)
	if _dodge_iframe_timer > 0.0:
		_dodge_iframe_timer = maxf(0.0, _dodge_iframe_timer - delta)
	if _combat_aim_lock_timer > 0.0:
		_combat_aim_lock_timer = maxf(0.0, _combat_aim_lock_timer - delta)

	# Damped-spring recoil update (~0.14-0.18 s smooth decay)
	_step_recoil_springs(delta)

	# Stamina regeneration (infinite instant full in Training mode)
	if training_mode:
		if stamina < max_stamina:
			stamina = max_stamina
			_emit_stats()
	elif _stamina_regen_delay > 0.0:
		_stamina_regen_delay -= delta
	elif stamina < max_stamina:
		stamina = minf(max_stamina, stamina + stamina_regen_rate * delta)
		_emit_stats()

	input_ctrl.update_inputs()
	var move_vec := _camera_xz_from_input(input_ctrl.move_vector)
	if move_vec.length_squared() > 1.0:
		move_vec = move_vec.normalized()

	var pre_speed := Vector2(velocity.x, velocity.z).length()
	var raw_mag := clampf(input_ctrl.move_vector.length(), 0.0, 1.0)
	var wants_move := raw_mag > 0.032 and move_vec.length_squared() > 0.001

	var holding_desktop_fire := input_ctrl.aim_mode == InputController.AimMode.MOUSE_RAYCAST and Input.is_action_pressed("fire") and _fire_block_timer <= 0.0
	var holding_fire_input := holding_desktop_fire or input_ctrl.is_firing
	if holding_fire_input:
		fire_stance_timer = fire_stance_duration
		_combat_aim_lock_timer = combat_aim_lock_duration
	elif fire_stance_timer > 0.0:
		fire_stance_timer = maxf(0.0, fire_stance_timer - delta)

	var is_fire_override := holding_fire_input or (fire_stance_timer > 0.0)
	var is_standing_moving := (not is_crouching) and (_crouch_blend < 0.35) and (wants_move or pre_speed > 0.35)
	if (is_fire_override or is_standing_moving) and _dodge_timer <= 0.0 and not _is_climbing:
		aim_hold_timer = 0.05
		aim_weight = move_toward(aim_weight, 1.0, delta / maxf(aim_raise_time, 0.01))
	else:
		aim_hold_timer = 0.0
		aim_weight = move_toward(aim_weight, 0.0, delta / maxf(aim_lower_time, 0.01))

	var is_stick_sprinting := raw_mag >= sprint_stick_threshold or (input_ctrl.is_sprinting and raw_mag > 0.05)
	var base_target_speed := move_speed
	if is_crouching:
		base_target_speed = move_speed * crouch_speed_mult
	elif wants_move and not is_stick_sprinting:
		var walk_t := clampf(raw_mag / maxf(sprint_stick_threshold, 0.01), 0.0, 1.0)
		base_target_speed = lerpf(1.4, slide_speed_threshold * 0.84, walk_t)
	elif input_ctrl.is_sprinting and not is_crouching:
		base_target_speed = move_speed * 1.10
	if move_vec.length_squared() > 0.0001:
		move_vec = move_vec.normalized()
	var eff_move_speed := base_target_speed * (COMBAT_AIM_SPEED_MULT if (fire_stance_timer > 0.0 and not is_crouching) else 1.0)

	if _dodge_timer > 0.0:
		_dodge_timer = maxf(0.0, _dodge_timer - delta)
		var pct := clampf(1.0 - (_dodge_timer / maxf(dodge_duration, 0.01)), 0.0, 1.0)
		var t_sec := pct * dodge_duration
		# Ease-out dodge roll impulse: quick push-off -> tight 360 roll -> smooth braking landing
		var speed_curve := clampf(1.0 - pow(pct, 1.55) * 0.82, 0.18, 1.0)
		var steer_dir := _dodge_dir
		if wants_move:
			steer_dir = (_dodge_dir + move_vec * dodge_control_blend).normalized()
		var cur_dodge_spd := dodge_speed * speed_curve
		velocity.x = steer_dir.x * cur_dodge_spd
		velocity.z = steer_dir.z * cur_dodge_spd
		_was_dodging = true

		# Subtle tactical camera dip & pulse during roll
		var fov_env := sin(pct * PI)
		var roll_dip := sin(pct * PI) * dodge_forward_dip_y
		camera_rig.set_dodge_camera_effect(dodge_fov_punch * fov_env, roll_dip, 0.0)

		# Takeoff dust burst & landing dust burst
		dust_particles.global_position = Vector3(global_position.x, global_position.y + 0.06, global_position.z)
		dust_particles.direction = (-steer_dir * 0.65 + Vector3(0.0, 0.35, 0.0)).normalized()
		dust_particles.emitting = (t_sec <= 0.10 or pct >= 0.78)
		if pct >= 0.78 and not _dodge_land_dust_emitted:
			_dodge_land_dust_emitted = true
			if _step_dust:
				_step_dust.position = Vector3(0.0, 0.05, 0.0)
				_step_dust.restart()
		var next_stage := 0
		if t_sec >= 0.06: next_stage = 1
		if t_sec >= 0.16: next_stage = 2
		if t_sec >= 0.26: next_stage = 3
		if next_stage > _dodge_afterimage_stage:
			_dodge_afterimage_stage = next_stage
			_spawn_dodge_afterimage()
	else:
		if _was_dodging:
			_was_dodging = false
			_dodge_afterimage_stage = 0
			_arm_roll_snap = true
			camera_rig.set_dodge_camera_effect(0.0, 0.0, 0.0)
			_trigger_squash(1.12, 0.88, 0.15)
		dust_particles.emitting = false
		var ctrl_mult := 1.0 if on_floor_now else air_control_factor
		if wants_move:
			var cur_horiz := Vector2(velocity.x, velocity.z)
			var want_horiz := Vector2(move_vec.x, move_vec.z)
			var opp_dot := cur_horiz.normalized().dot(want_horiz) if pre_speed > 0.4 else 1.0
			var eff_accel := acceleration * (turn_momentum_factor if opp_dot < 0.0 else 1.0) * ctrl_mult
			velocity.x = move_toward(velocity.x, move_vec.x * eff_move_speed, eff_accel * delta)
			velocity.z = move_toward(velocity.z, move_vec.z * eff_move_speed, eff_accel * delta)
			_peak_speed_before_stop = maxf(_peak_speed_before_stop, Vector2(velocity.x, velocity.z).length())
			if not _was_moving and pre_speed < 0.9 and on_floor_now and not is_crouching:
				_trigger_squash(0.93, 1.08, 0.14)
			_was_moving = true
		else:
			var eff_decel := deceleration * (1.0 if on_floor_now else air_control_factor * 0.45)
			velocity.x = move_toward(velocity.x, 0.0, eff_decel * delta)
			velocity.z = move_toward(velocity.z, 0.0, eff_decel * delta)
			if _was_moving:
				_was_moving = false
				if _peak_speed_before_stop >= move_speed * 0.55 and on_floor_now and not is_crouching:
					_trigger_squash(1.08, 0.92, 0.15)
				_peak_speed_before_stop = 0.0

	move_and_slide()

	# Smooth weighted slerp for facing_dir (locks to aim_dir when Combat Aiming / Standing Moving / Firing)
	if aim_hold_timer > 0.0 or aim_weight > 0.25 or _combat_aim_lock_timer > 0.0:
		_was_combat_locked = true
		_return_to_move_delay = 0.0
		_body_facing_xz = _slerp_vec2(_body_facing_xz, _aim_dir_xz, clampf(delta * facing_turn_rate_combat, 0.0, 1.0))
	else:
		if _was_combat_locked:
			_was_combat_locked = false
			_return_to_move_delay = 0.16
		if _return_to_move_delay > 0.0:
			_return_to_move_delay = maxf(0.0, _return_to_move_delay - delta)
		if _dodge_timer > 0.0:
			var dash_face := _aim_dir_xz if aim_weight > 0.25 else Vector2(_dodge_dir.x, _dodge_dir.z).normalized()
			_body_facing_xz = _slerp_vec2(_body_facing_xz, dash_face, clampf(delta * 24.0, 0.0, 1.0))
		elif wants_move:
			var target_move_xz := Vector2(move_vec.x, move_vec.z).normalized()
			var ease_mult := lerpf(0.35, 1.0, 1.0 - (_return_to_move_delay / 0.16))
			_body_facing_xz = _slerp_vec2(_body_facing_xz, target_move_xz, clampf(delta * facing_turn_rate_move * ease_mult, 0.0, 1.0))
		elif Vector2(velocity.x, velocity.z).length() < 0.12 and _return_to_move_delay <= 0.0:
			_body_facing_xz = _slerp_vec2(_body_facing_xz, _aim_dir_xz, clampf(delta * 6.5, 0.0, 1.0))

	_grass_trail_pos = _grass_trail_pos.lerp(global_position, clampf(delta * 4.5, 0.0, 1.0))
	_grass_dodge_boost = lerpf(_grass_dodge_boost, 0.0, clampf(delta * 5.2, 0.0, 1.0))
	RenderingServer.global_shader_parameter_set("player_pos", global_position)
	RenderingServer.global_shader_parameter_set("player_trail_pos", _grass_trail_pos)
	RenderingServer.global_shader_parameter_set("grass_dodge_boost", _grass_dodge_boost)

	if training_mode and auto_turntable_enabled:
		var dt_ang := delta * 0.90
		_turntable_angle_rad = fmod(_turntable_angle_rad + dt_ang, TAU)
		var cam_fwd := camera_rig.get_horizontal_forward()
		var t_dir_3d := (-cam_fwd).rotated(Vector3.UP, _turntable_angle_rad).normalized()
		var t_xz := Vector2(t_dir_3d.x, t_dir_3d.z).normalized()
		_aim_dir_xz = t_xz
		_body_facing_xz = t_xz
	_step_rig_extension(delta, wants_move)
	_update_aim_and_facing()
	if training_mode and auto_turntable_enabled:
		_step_turntable_debug_logger(delta * 0.90)
	camera_rig.set_motion_hint(_aim_dir_xz, velocity)
	if input_ctrl.is_firing:
		_try_fire(true)
	_update_procedural_anim(delta)
	_update_muzzle_flash(delta)
	_update_reload_bar()
	_update_camera_occlusion()


func _is_16dir_rig() -> bool:
	return false


func _configure_head_torso_pack_hooks() -> void:
	pass


func _step_rig_extension(_delta: float, _wants_move: bool) -> void:
	pass


func _get_visual_facing_xz() -> Vector2:
	return _body_facing_xz


func _get_anim_delta_for_visual(delta: float) -> float:
	return delta


func _get_turn_in_place_step() -> Dictionary:
	return {}


func _apply_custom_9dir_frames_and_depth(_row_5: int, _flip_5: bool, d_pack: float) -> float:
	return d_pack


func _apply_shadow_9dir_frames(_face_3d: Vector3, _sun_fwd: Vector3, _sun_right: Vector3) -> void:
	pass


func _get_custom_hide_far_arm(default_hide: bool) -> bool:
	return default_hide


func _get_custom_pack_off(default_off: Vector3, _face_3d: Vector3, _side_w: float) -> Vector3:
	return default_off


func _get_custom_forearm_foreshorten_x(_is_far: bool) -> float:
	return 1.0


func _get_custom_16dir_depths(_r_is_near: bool) -> Dictionary:
	return {}


func _get_boot_texture(is_far: bool) -> Texture2D:
	return TEX_BOOT_FAR if is_far else TEX_BOOT


func _get_upper_arm_texture(is_far: bool) -> Texture2D:
	return TEX_UPPER_ARM_FAR if is_far else TEX_UPPER_ARM


func _get_forearm_texture(is_far: bool) -> Texture2D:
	return TEX_FOREARM_FAR if is_far else TEX_FOREARM


func _get_thigh_texture(is_far: bool) -> Texture2D:
	return TEX_THIGH_FAR if is_far else TEX_THIGH


func _get_shin_texture(is_far: bool, use_split: bool) -> Texture2D:
	var shin_tex := TEX_SHIN_ONLY if use_split else TEX_SHIN_BOOT_CLEAN
	var shin_tex_far := TEX_SHIN_ONLY_FAR if use_split else TEX_SHIN_BOOT_CLEAN_FAR
	return shin_tex_far if is_far else shin_tex


func _get_weapon_row_override(default_row: int, is_low_s: bool) -> int:
	return 1 if is_low_s else default_row


func _get_weapon_grip_off_px(weap_row: int) -> Vector2:
	return WEAPON_GRIP_OFFSET_PX[clampi(weap_row, 0, WEAPON_GRIP_OFFSET_PX.size() - 1)]


func _get_weapon_muzzle_px(weap_row: int) -> Vector2:
	return WEAPON_MUZZLE_PX[clampi(weap_row, 0, WEAPON_MUZZLE_PX.size() - 1)]


func _get_weapon_cylinder_px(weap_row: int) -> Vector2:
	return WEAPON_CYLINDER_PX[clampi(weap_row, 0, WEAPON_CYLINDER_PX.size() - 1)]


func _get_flashlight_hidden_rear_row() -> int:
	return 4


func _get_custom_weapon_flashlight_local_pos(_weap_row: int, _weap_flip: bool, _actual_grip_px: Vector2) -> Variant:
	return null


func _get_custom_hip_width_m(default_w: float) -> float:
	return default_w


func _get_custom_arm_weapon_pose(
	_torso_ref: Vector3,
	_face_3d: Vector3,
	_arm_aim_3d: Vector3,
	_arm_right: Vector3,
	_char_right: Vector3,
	shoulder_l_pos: Vector3,
	shoulder_r_pos: Vector3,
	target_ready_pos: Vector3,
	target_ready_dir: Vector3,
	_aim_weight: float,
	_near_is_right: bool
) -> Dictionary:
	return {
		"shoulder_l": shoulder_l_pos,
		"shoulder_r": shoulder_r_pos,
		"ready_pos": target_ready_pos,
		"ready_dir": target_ready_dir,
		"front_s_override": -1.0,
		"near_shoulder_pull": Vector3.ZERO,
	}


var _tt_last_key: String = ""
var _tt_seen_cols: Dictionary = {}
var _tt_seen_sectors: Array[String] = []
var _tt_accum_rad: float = 0.0
var _tt_complete_printed: bool = false


func reset_turntable_tracking() -> void:
	_tt_last_key = ""
	_tt_seen_cols.clear()
	_tt_seen_sectors.clear()
	_tt_accum_rad = 0.0
	_tt_complete_printed = false


func get_turntable_debug_info() -> Dictionary:
	var cam_fwd := camera_rig.get_horizontal_forward() if is_instance_valid(camera_rig) else Vector3.FORWARD
	var cam_right := camera_rig.get_horizontal_right() if is_instance_valid(camera_rig) else Vector3.RIGHT
	var vis := _get_visual_facing_xz()
	var face_3d := Vector3(vis.x, 0.0, vis.y).normalized()
	if face_3d.length_squared() < 0.0001:
		face_3d = Vector3.BACK
	var fwd_dot := face_3d.dot(cam_fwd)
	var side_dot := face_3d.dot(cam_right)
	var deg := fposmod(rad_to_deg(atan2(side_dot, -fwd_dot)), 360.0)
	var flip_b := _facing_flip if (_facing_row > 0 and _facing_row < 4) else false
	const LABELS_8_L: Array[String] = ["S", "SW", "W", "NW", "N"]
	const LABELS_8_R: Array[String] = ["S", "SE", "E", "NE", "N"]
	var lbl := LABELS_8_L[_facing_row] if flip_b else LABELS_8_R[_facing_row]
	return {
		"rig_name": "8-DIR",
		"angle_deg": deg,
		"sector_label": lbl,
		"frame_idx": _facing_row,
		"flip_h": flip_b,
	}


func _step_turntable_debug_logger(step_rad: float) -> void:
	_tt_accum_rad += step_rad
	var info := get_turntable_debug_info()
	var lbl := str(info.get("sector_label", "S"))
	var fidx := int(info.get("frame_idx", 0))
	var fl := bool(info.get("flip_h", false))
	var key := "%s_%d_%s" % [lbl, fidx, str(fl)]
	_tt_seen_cols[fidx] = true
	if not _tt_seen_sectors.has(lbl):
		_tt_seen_sectors.append(lbl)
	if key != _tt_last_key:
		_tt_last_key = key
		print("[F4 TURNTABLE] rig=%s angle=%.1f deg sector=%s frame_idx=%d flip_h=%s" % [str(info.get("rig_name", "8-DIR")), float(info.get("angle_deg", 0.0)), lbl, fidx, str(fl).to_lower()])
	if _tt_accum_rad >= TAU - 0.02 and not _tt_complete_printed:
		_tt_complete_printed = true
		var cols_sorted := _tt_seen_cols.keys()
		cols_sorted.sort()
		print("[F4 360 COMPLETE] rig=%s visited_frame_idx=%s sectors=%s" % [str(info.get("rig_name", "8-DIR")), str(cols_sorted), str(_tt_seen_sectors)])


func _step_recoil_springs(delta: float) -> void:
	# Snappy tactical snap-back recoil (~0.11-0.13 s)
	var acc_p := -680.0 * _recoil_kick_dist - 42.0 * _recoil_kick_vel
	_recoil_kick_vel += acc_p * delta
	_recoil_kick_dist = maxf(0.0, _recoil_kick_dist + _recoil_kick_vel * delta)
	if absf(_recoil_kick_dist) < 0.0005 and absf(_recoil_kick_vel) < 0.005:
		_recoil_kick_dist = 0.0
		_recoil_kick_vel = 0.0

	# Fast muzzle-rise flip (~10-14 deg)
	var acc_m := -700.0 * _muzzle_flip_deg - 42.0 * _muzzle_flip_vel
	_muzzle_flip_vel += acc_m * delta
	_muzzle_flip_deg += _muzzle_flip_vel * delta
	if absf(_muzzle_flip_deg) < 0.02 and absf(_muzzle_flip_vel) < 0.1:
		_muzzle_flip_deg = 0.0
		_muzzle_flip_vel = 0.0

	# Subtle torso & shoulder kick (~4-6 deg)
	var acc_t := -620.0 * _torso_recoil_deg - 38.0 * _torso_recoil_vel
	_torso_recoil_vel += acc_t * delta
	_torso_recoil_deg += _torso_recoil_vel * delta
	if absf(_torso_recoil_deg) < 0.02 and absf(_torso_recoil_vel) < 0.1:
		_torso_recoil_deg = 0.0
		_torso_recoil_vel = 0.0

	_hip_recoil_offset = _hip_recoil_offset.lerp(Vector3.ZERO, clampf(delta * 26.0, 0.0, 1.0))


func _camera_xz_from_input(vec_2d: Vector2) -> Vector3:
	if vec_2d.length_squared() <= 0.0001:
		return Vector3.ZERO
	return camera_rig.get_horizontal_right() * vec_2d.x + camera_rig.get_horizontal_forward() * (-vec_2d.y)


func _update_aim_and_facing(instant_snap: bool = false) -> void:
	if not (training_mode and auto_turntable_enabled):
		if input_ctrl.aim_mode == InputController.AimMode.MOUSE_RAYCAST:
			var vp := get_viewport()
			if vp and is_instance_valid(camera):
				var mouse_pos := vp.get_mouse_position()
				var ray_origin := camera.project_ray_origin(mouse_pos)
				var ray_dir := camera.project_ray_normal(mouse_pos)
				var target_pt := global_position + Vector3(_aim_dir_xz.x, 0.85, _aim_dir_xz.y) * 14.0
				var hit_enemy := false
				var valid_3d_hit := false

				var sp := get_world_3d().direct_space_state
				if sp != null:
					# Mask 1 (Ground/Obstacles) | 16 (Enemy Hurtbox) | 64 (Trees) = 81
					var q := PhysicsRayQueryParameters3D.create(ray_origin, ray_origin + ray_dir * 85.0, 81, [get_rid()])
					q.collide_with_areas = true
					q.collide_with_bodies = true
					q.hit_from_inside = false
					var r_hit := sp.intersect_ray(q)
					if not r_hit.is_empty():
						valid_3d_hit = true
						var col = r_hit.get("collider")
						var is_hurtbox := false
						if col is CollisionObject3D:
							is_hurtbox = ((col as CollisionObject3D).collision_layer & 16) != 0
						if (col and col.has_method("take_damage")) or is_hurtbox:
							hit_enemy = true
							var col_node := col as Node3D
							var hs := col_node.get_node_or_null("HurtboxShape") if col_node else null
							var y_off := (hs as Node3D).position.y if (hs is Node3D) else 0.90
							target_pt = Vector3(col_node.global_position.x, col_node.global_position.y + y_off, col_node.global_position.z)
						else:
							target_pt = r_hit["position"]

				if not valid_3d_hit:
					var muzzle_h := muzzle_point.global_position.y if is_instance_valid(muzzle_point) else (global_position.y + lerpf(0.85, 0.78, _crouch_blend))
					var aim_plane := Plane(Vector3.UP, muzzle_h)
					var plane_hit: Variant = aim_plane.intersects_ray(ray_origin, ray_dir)
					var valid_plane := false
					if plane_hit is Vector3:
						var cand: Vector3 = plane_hit
						var flat_dist := Vector2(cand.x - global_position.x, cand.z - global_position.z).length()
						if (cand - ray_origin).dot(ray_dir) > 0.0 and flat_dist <= 50.0:
							target_pt = cand
							valid_plane = true
					if not valid_plane:
						var flat_ray := Vector3(ray_dir.x, 0.0, ray_dir.z)
						if flat_ray.length_squared() > 0.0001:
							flat_ray = flat_ray.normalized()
							target_pt = Vector3(global_position.x, muzzle_h, global_position.z) + flat_ray * 16.0

				_aim_world_point = target_pt
				_aim_target_is_enemy = hit_enemy
				var delta_xz := Vector2(target_pt.x - global_position.x, target_pt.z - global_position.z)
				if delta_xz.length_squared() > 0.06:
					_aim_dir_xz = delta_xz.normalized()
		else:
			if input_ctrl.aim_vector.length_squared() > 0.01:
				var world_aim := _camera_xz_from_input(input_ctrl.aim_vector)
				var base_xz := Vector2(world_aim.x, world_aim.z).normalized()
				_aim_dir_xz = _apply_soft_aim_assist(base_xz)
			else:
				_aim_target_is_enemy = false
				var fh := global_position + Vector3(_aim_dir_xz.x * 12.0, lerpf(0.85, 0.78, _crouch_blend), _aim_dir_xz.y * 12.0)
				_aim_world_point = fh
	else:
		_aim_target_is_enemy = false
		_aim_world_point = global_position + Vector3(_aim_dir_xz.x * 12.0, lerpf(0.85, 0.78, _crouch_blend), _aim_dir_xz.y * 12.0)

	var cam_basis := camera_rig.global_transform.basis
	var cam_forward := Vector3(-cam_basis.z.x, 0.0, -cam_basis.z.z).normalized()
	var cam_right := Vector3(cam_basis.x.x, 0.0, cam_basis.x.z).normalized()
	if _is_climbing and _climb_dir.length_squared() > 0.001:
		_body_facing_xz = Vector2(_climb_dir.x, _climb_dir.z).normalized()
	elif _combat_aim_lock_timer > 0.0 or aim_hold_timer > 0.0 or instant_snap:
		_body_facing_xz = _aim_dir_xz
	var facing_dir := Vector3(_body_facing_xz.x, 0.0, _body_facing_xz.y).normalized()
	var forward_dot := facing_dir.dot(cam_forward)
	var side_dot := facing_dir.dot(cam_right)
	var angle_deg := rad_to_deg(atan2(absf(side_dot), -forward_dot))

	var candidate_row := clampi(int(round(angle_deg / 45.0)), 0, 4)
	if instant_snap:
		_facing_row = candidate_row
		_arm_roll_snap = true
	elif candidate_row != _facing_row:
		var current_center := float(_facing_row) * 45.0
		# Wider +-9.5 deg hysteresis around N <-> NE/NW to prevent upper-strafing sprite flicker
		var hyst_edge := 32.0 if (_facing_row == 4 or candidate_row == 4) else 30.0
		if absf(angle_deg - current_center) > hyst_edge:
			_facing_row = candidate_row

	if _facing_row > 0 and _facing_row < 4:
		if instant_snap:
			_facing_flip = side_dot < 0.0
		elif _facing_flip and side_dot > 0.10:
			_facing_flip = false
		elif not _facing_flip and side_dot < -0.10:
			_facing_flip = true
	else:
		_facing_flip = false

	night_fill_light.position = Vector3(0.0, 1.0, 0.0) - cam_forward * 1.0


func _apply_soft_aim_assist(base_dir: Vector2) -> Vector2:
	var best_dir := base_dir
	var best_score := cos(deg_to_rad(12.5))
	var max_range_sq := 18.0 * 18.0
	var matched_enemy_pt: Variant = null
	var origin_y := global_position.y + lerpf(0.85, 0.78, _crouch_blend)
	for enemy in get_tree().get_nodes_in_group("enemies"):
		if not is_instance_valid(enemy) or not (enemy is Node3D):
			continue
		if enemy.has_method("is_dead") and enemy.is_dead():
			continue
		var enemy_pos: Vector3 = (enemy as Node3D).global_position
		var to_enemy := Vector2(enemy_pos.x - global_position.x, enemy_pos.z - global_position.z)
		var dist_sq := to_enemy.length_squared()
		if dist_sq < 0.25 or dist_sq > max_range_sq:
			continue
		var dist := sqrt(dist_sq)
		var d := to_enemy / dist
		var dot_val := base_dir.dot(d)
		var elev_ok := absf(enemy_pos.y + 0.90 - origin_y) <= dist * 1.15
		if dot_val > best_score and elev_ok:
			best_score = dot_val
			best_dir = base_dir.lerp(d, 0.65).normalized()
			var hb := (enemy as Node3D).get_node_or_null("Hurtbox")
			var hs := hb.get_node_or_null("HurtboxShape") if hb else null
			var y_c := (hs as Node3D).position.y if (hs is Node3D) else 0.90
			matched_enemy_pt = Vector3(enemy_pos.x, enemy_pos.y + y_c, enemy_pos.z)

	if matched_enemy_pt is Vector3:
		_aim_target_is_enemy = true
		_aim_world_point = matched_enemy_pt
	else:
		_aim_target_is_enemy = false
		_aim_world_point = Vector3(global_position.x + best_dir.x * 14.0, origin_y, global_position.z + best_dir.y * 14.0)
	return best_dir


func _update_procedural_anim(delta: float) -> void:
	var cam_basis := camera.global_transform.basis if is_instance_valid(camera) else camera_rig.global_transform.basis
	var cam_forward := camera_rig.get_horizontal_forward()
	var cam_right := camera_rig.get_horizontal_right()

	var vis_xz := _get_visual_facing_xz()
	var face_3d := Vector3(vis_xz.x, 0.0, vis_xz.y).normalized()
	if face_3d.length_squared() < 0.0001:
		face_3d = Vector3.BACK
	var char_right := face_3d.cross(Vector3.UP).normalized()
	if char_right.length_squared() < 0.0001:
		char_right = Vector3.RIGHT

	var aim_3d := Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y).normalized()
	if aim_3d.length_squared() < 0.0001:
		aim_3d = face_3d

	var horiz_speed := Vector2(velocity.x, velocity.z).length()
	var speed_ratio := clampf(horiz_speed / maxf(move_speed, 0.1), 0.0, 1.35)
	var row := clampi(_facing_row, 0, 4)
	var flip := _facing_flip if (row > 0 and row < 4) else false
	var is_dodge_active := _dodge_timer > 0.0
	var dodge_slide_pose := false
	var roll_mode: int = RollMode.SIDE_ROLL
	var is_side_roll := false
	var d_dir_vis := face_3d
	var d_lat_dot_vis := 0.0
	var slide_blend := 1.0
	var tuck_w := 0.0
	var duck_w := 0.0
	var peak_w := 0.0
	var roll_spin_rad := 0.0
	var roll_pct := 0.0
	if is_dodge_active:
		dodge_slide_pose = true
		roll_pct = clampf(1.0 - (_dodge_timer / maxf(dodge_duration, 0.01)), 0.0, 1.0)
		tuck_w = smoothstep(0.0, 0.16, roll_pct) * (1.0 - smoothstep(0.76, 1.0, roll_pct))
		duck_w = smoothstep(0.0, 0.25, roll_pct) * (1.0 - smoothstep(0.70, 1.0, roll_pct))
		peak_w = sin(clampf((roll_pct - 0.25) / 0.45, 0.0, 1.0) * PI)
		var spin_t := smoothstep(0.04, 0.92, roll_pct)
		slide_blend = tuck_w

		var d_dir_raw := _dodge_dir.normalized() if _dodge_dir.length_squared() > 0.01 else face_3d
		d_dir_vis = d_dir_raw
		d_lat_dot_vis = d_dir_raw.dot(cam_right)
		var roll_fwd_dot := d_dir_raw.dot(cam_forward)
		var roll_cam_z := -roll_fwd_dot # <0 North/away, >0 South/toward camera
		if absf(d_lat_dot_vis) >= absf(roll_cam_z) * 0.85:
			roll_mode = RollMode.SIDE_ROLL
		elif roll_cam_z < 0.0:
			roll_mode = RollMode.FORWARD_ROLL
		else:
			roll_mode = RollMode.BACKWARD_ROLL
		_active_roll_mode = roll_mode
		is_side_roll = (roll_mode == RollMode.SIDE_ROLL)

		var roll_ang := rad_to_deg(atan2(absf(d_lat_dot_vis), -roll_fwd_dot))
		row = clampi(int(round(roll_ang / 45.0)), 0, 4)
		flip = (d_lat_dot_vis < 0.0) if (row > 0 and row < 4) else false
		face_3d = d_dir_vis
		char_right = face_3d.cross(Vector3.UP).normalized()
		if char_right.length_squared() < 0.0001:
			char_right = Vector3.RIGHT

		if is_side_roll:
			# Positive angle around +Z_cam rotates UP -> LEFT (rolling left); negative rotates UP -> RIGHT (rolling right)
			var roll_lat_dir := 1.0 if d_lat_dot_vis >= 0.0 else -1.0
			if absf(d_lat_dot_vis) < 0.12:
				roll_lat_dir = -1.0 if (flip or aim_3d.dot(cam_right) < -0.05) else 1.0
			roll_spin_rad = -roll_lat_dir * spin_t * TAU
		else:
			# Vertical somersault (Forward/Backward): NO 360 rotation.z, only max +-13 deg tilt when diagonal
			var diag_tilt_deg := clampf(-d_lat_dot_vis * 14.0, -14.0, 14.0)
			roll_spin_rad = deg_to_rad(diag_tilt_deg) * sin(roll_pct * PI)

	var climb_active := _is_climbing
	var climb_pct := clampf(_climb_timer / maxf(climb_duration, 0.05), 0.0, 1.0) if climb_active else 0.0
	if climb_active:
		face_3d = Vector3(_climb_dir.x, 0.0, _climb_dir.z).normalized()
		if face_3d.length_squared() < 0.0001:
			face_3d = Vector3.FORWARD
		char_right = face_3d.cross(Vector3.UP).normalized()
		if char_right.length_squared() < 0.0001:
			char_right = Vector3.RIGHT

	var is_front_rear := (row == 0 or row == 4)

	# =========================================================================
	# 1. LOWER BODY & TORSO KINEMATICS (Priority: Dodge Lock > Combat/Run > Stance)
	# =========================================================================
	var hip_y := HIP_BASE_Y
	var hip_offset_l := -char_right * HIP_HALF_W
	var hip_offset_r := char_right * HIP_HALF_W
	var thigh_dir_l := Vector3.DOWN
	var shin_dir_l := Vector3.DOWN
	var thigh_dir_r := Vector3.DOWN
	var shin_dir_r := Vector3.DOWN
	var boot_pitch_l := 0.0
	var boot_pitch_r := 0.0
	var leg_scale_l := 1.0
	var leg_scale_r := 1.0
	var target_lean_forward_rad := 0.0
	var target_side_lean_deg := 0.0
	var lean_axis_dir := face_3d
	var torso_slide_roll_rad := 0.0
	var shadow_scale := 1.0
	var low_ready_bob_y := 0.0
	var stance_recoil_shift := _hip_recoil_offset

	var anim_dt := _get_anim_delta_for_visual(delta)
	# Evaluate Idle / Run / Combat Walk first, then let Dodge strictly lock pose below
	if climb_active:
		if climb_pct < 0.22:
			# Fase 1 (0.00 -> 0.22): Reach & Grab - lean forward, knee pre-load
			var f1 := smoothstep(0.0, 0.22, climb_pct)
			hip_y = HIP_BASE_Y - 0.032 * sin(f1 * PI)
			thigh_dir_l = (face_3d * (0.20 * f1) - char_right * 0.11 + Vector3.DOWN * 0.98).normalized()
			shin_dir_l = (-face_3d * (0.18 * f1) + Vector3.DOWN * 0.98).normalized()
			thigh_dir_r = (-face_3d * (0.14 * f1) + char_right * 0.11 + Vector3.DOWN * 0.98).normalized()
			shin_dir_r = (-face_3d * (0.16 * f1) + Vector3.DOWN * 0.98).normalized()
			boot_pitch_l = deg_to_rad(-12.0 * f1)
			boot_pitch_r = deg_to_rad(-14.0 * f1)
			target_lean_forward_rad = deg_to_rad(13.0 * f1)
		elif climb_pct < 0.52:
			# Fase 2 (0.22 -> 0.52): Pull-Up - bend both knees hanging slightly backward
			var f2 := smoothstep(0.22, 0.52, climb_pct)
			var hang_w := sin(minf(f2 * 1.15, 1.0) * PI * 0.5)
			hip_y = HIP_BASE_Y - 0.055 * hang_w
			thigh_dir_l = (-face_3d * (0.24 * hang_w) - char_right * 0.115 + Vector3.DOWN * 0.96).normalized()
			shin_dir_l = (-face_3d * (0.64 * hang_w) + Vector3.DOWN * 0.77).normalized()
			thigh_dir_r = (-face_3d * (0.28 * hang_w) + char_right * 0.115 + Vector3.DOWN * 0.95).normalized()
			shin_dir_r = (-face_3d * (0.68 * hang_w) + Vector3.DOWN * 0.73).normalized()
			boot_pitch_l = deg_to_rad(-28.0 * hang_w)
			boot_pitch_r = deg_to_rad(-30.0 * hang_w)
			target_lean_forward_rad = deg_to_rad(15.0)
		elif climb_pct < 0.80:
			# Fase 3 (0.52 -> 0.80): Knee-Up / Step Over - drive left knee & boot up onto ledge, torso & head lean forward
			var f3 := smoothstep(0.52, 0.80, climb_pct)
			var knee_arc := sin(f3 * PI)
			hip_y = HIP_BASE_Y - lerpf(0.055, 0.082, knee_arc)
			thigh_dir_l = (face_3d * lerpf(0.65, 0.88, knee_arc) - char_right * 0.12 + Vector3.UP * (0.30 * knee_arc) + Vector3.DOWN * (1.0 - 0.72 * knee_arc)).normalized()
			shin_dir_l = (-face_3d * 0.14 + Vector3.DOWN * 0.99).normalized()
			thigh_dir_r = (-face_3d * lerpf(0.28, -0.18, f3) + char_right * 0.12 + Vector3.DOWN * 0.95).normalized()
			shin_dir_r = (-face_3d * lerpf(0.64, 0.18, f3) + Vector3.DOWN * 0.88).normalized()
			boot_pitch_l = deg_to_rad(16.0 * knee_arc)
			boot_pitch_r = deg_to_rad(-24.0 * (1.0 - f3))
			target_lean_forward_rad = deg_to_rad(18.0 * sin(f3 * PI) + 10.0 * (1.0 - f3))
		else:
			# Fase 4 (0.80 -> 1.00): Stand & Recover - second leg plants & settles smoothly
			var f4 := smoothstep(0.80, 1.0, climb_pct)
			hip_y = HIP_BASE_Y - 0.045 * sin(f4 * PI)
			thigh_dir_l = (face_3d * (0.35 * (1.0 - f4)) - char_right * 0.105 + Vector3.DOWN * 0.95).normalized()
			shin_dir_l = (-face_3d * (0.14 * (1.0 - f4)) + Vector3.DOWN * 0.99).normalized()
			thigh_dir_r = (face_3d * (0.15 * (1.0 - f4)) + char_right * 0.105 + Vector3.DOWN * 0.98).normalized()
			shin_dir_r = (-face_3d * (0.18 * (1.0 - f4)) + Vector3.DOWN * 0.98).normalized()
			boot_pitch_l = 0.0
			boot_pitch_r = deg_to_rad(-10.0 * (1.0 - f4))
			target_lean_forward_rad = deg_to_rad(8.0 * (1.0 - f4))
		shadow_scale = 1.0 - 0.14 * sin(climb_pct * PI)
	elif not is_dodge_active and horiz_speed > 0.35:
		var move_dir_3d := Vector3(velocity.x, 0.0, velocity.z).normalized()
		var move_dot := Vector2(move_dir_3d.x, move_dir_3d.z).dot(_aim_dir_xz.normalized())
		var is_combat_walk := (aim_weight > 0.35)
		var is_strafe := is_combat_walk and (absf(move_dot) <= 0.35)
		var is_backpedal := is_combat_walk and (move_dot < -0.35)

		var base_rate := 1.95
		if is_strafe:
			base_rate = 2.35
		elif is_backpedal:
			base_rate = -1.65
		elif is_combat_walk:
			base_rate = 1.75

		_walk_phase += anim_dt * clampf(speed_ratio, 0.25, 1.25) * TAU * base_rate
		var half_step := int(floor(_walk_phase / PI))
		if half_step != _prev_step_half:
			_prev_step_half = half_step
			if is_on_floor():
				AudioManager.play_sfx(&"footstep", -7.5)
				if _step_dust:
					_step_dust.position = Vector3(-move_dir_3d.x * 0.20, 0.05, -move_dir_3d.z * 0.20)
					_step_dust.restart()

		var p_l := _walk_phase
		var p_r := _walk_phase + PI
		var combat_blend := clampf(aim_weight, 0.0, 1.0)
		var stride_mult := lerpf(1.0, 0.80 if not is_strafe else 0.54, combat_blend)
		var swing_amp := deg_to_rad(35.0) * stride_mult * clampf(speed_ratio, 0.35, 1.0)
		var knee_amp := deg_to_rad(52.0) * (1.12 if is_combat_walk else 1.0) * clampf(speed_ratio, 0.4, 1.0)

		var rot_axis := char_right
		if is_strafe:
			rot_axis = move_dir_3d.cross(Vector3.UP).normalized()
			if rot_axis.length_squared() < 0.001:
				rot_axis = char_right
			hip_offset_l = -char_right * lerpf(HIP_HALF_W, 0.13, combat_blend)
			hip_offset_r = char_right * lerpf(HIP_HALF_W, 0.13, combat_blend)
		else:
			hip_offset_l = -char_right * lerpf(HIP_HALF_W, 0.11, combat_blend)
			hip_offset_r = char_right * lerpf(HIP_HALF_W, 0.11, combat_blend)

		var hip_ang_l := sin(p_l) * swing_amp
		var hip_ang_r := sin(p_r) * swing_amp
		var knee_l := maxf(0.0, -sin(p_l - 0.65)) * knee_amp
		var knee_r := maxf(0.0, -sin(p_r - 0.65)) * knee_amp
		if is_backpedal:
			knee_l = maxf(0.0, sin(p_l - 0.55)) * knee_amp * 0.85
			knee_r = maxf(0.0, sin(p_r - 0.55)) * knee_amp * 0.85

		thigh_dir_l = Vector3.DOWN.rotated(rot_axis, hip_ang_l).normalized()
		shin_dir_l = Vector3.DOWN.rotated(rot_axis, hip_ang_l - knee_l).normalized()
		thigh_dir_r = Vector3.DOWN.rotated(rot_axis, hip_ang_r).normalized()
		shin_dir_r = Vector3.DOWN.rotated(rot_axis, hip_ang_r - knee_r).normalized()

		# Subtle heel-to-toe ankle roll for SE/E/NE/SW/W/NW gait
		if not is_front_rear and not is_strafe:
			var dir_sgn := -1.0 if is_backpedal else 1.0
			boot_pitch_l = deg_to_rad(clampf(sin(p_l) * 20.0 * dir_sgn, -24.0, 18.0)) * clampf(speed_ratio, 0.4, 1.0)
			boot_pitch_r = deg_to_rad(clampf(sin(p_r) * 20.0 * dir_sgn, -24.0, 18.0)) * clampf(speed_ratio, 0.4, 1.0)

		if is_front_rear and not is_strafe:
			leg_scale_l = clampf(1.0 - maxf(0.0, sin(p_l)) * 0.20, 0.78, 1.0)
			leg_scale_r = clampf(1.0 - maxf(0.0, sin(p_r)) * 0.20, 0.78, 1.0)

		var bounce_wave := 1.0 - absf(sin(_walk_phase))
		var walk_base_hip_y := lerpf(HIP_BASE_Y, HIP_BASE_Y - 0.060, combat_blend)
		var bounce_amp := lerpf(0.050, 0.032, combat_blend)
		hip_y = walk_base_hip_y + (bounce_wave * bounce_amp - 0.016) * clampf(speed_ratio, 0.35, 1.0)
		low_ready_bob_y = (bounce_wave - 0.5) * 0.022 * (1.0 - combat_blend)

		lean_axis_dir = move_dir_3d if not is_combat_walk else face_3d
		target_lean_forward_rad = deg_to_rad(lerpf(9.5, 4.5 if not is_backpedal else -3.0, combat_blend)) * clampf(speed_ratio, 0.2, 1.0)
		var side_vel := velocity.dot(cam_right)
		target_side_lean_deg = clampf(-side_vel / maxf(move_speed, 0.1), -1.0, 1.0) * max_lean_deg
		shadow_scale = 1.0 - bounce_wave * 0.08
	else:
		# IDLE KUDA-KUDA STANCE (tight athletic stance)
		_walk_phase = 0.0
		_prev_step_half = 0
		var st_dir := face_3d.lerp(aim_3d, aim_weight).normalized()
		var st_right := st_dir.cross(Vector3.UP).normalized()
		if st_right.length_squared() < 0.001:
			st_right = char_right

		var width_w := _get_custom_hip_width_m(lerpf(0.105, 0.110, aim_weight))
		hip_offset_l = -st_right * width_w
		hip_offset_r = st_right * width_w

		var front_spread := lerpf(0.08, 0.22, aim_weight)
		var back_spread := lerpf(0.08, 0.14, aim_weight)
		hip_y = lerpf(HIP_BASE_Y - 0.008, HIP_BASE_Y - 0.024, aim_weight)

		var tip_step := _get_turn_in_place_step()
		if tip_step.get("active", false):
			var tip_ph: float = tip_step.get("phase", 0.0)
			var tip_alt: float = float(tip_step.get("alt", 1.0))
			var tip_w: float = sin(tip_ph * PI)
			var tip_sw: float = sin(tip_ph * TAU) * 0.22 * tip_alt
			front_spread += tip_sw
			back_spread -= tip_sw
			hip_y += tip_w * 0.022

		thigh_dir_l = (st_dir * front_spread + Vector3.DOWN * 0.96).normalized()
		thigh_dir_r = (-st_dir * back_spread + Vector3.DOWN * 0.98).normalized()

		var knee_yl := hip_y + thigh_dir_l.y * THIGH_LEN
		var shin_target_l := maxf(0.10, knee_yl - BOOT_SOLE_LEN)
		var shin_yl := -clampf(shin_target_l / SHIN_LEN, 0.86, 1.0)
		var shin_hl := sqrt(maxf(0.0, 1.0 - shin_yl * shin_yl))
		shin_dir_l = Vector3(st_dir.x * shin_hl, shin_yl, st_dir.z * shin_hl).normalized()

		var knee_yr := hip_y + thigh_dir_r.y * THIGH_LEN
		var shin_target_r := maxf(0.10, knee_yr - BOOT_SOLE_LEN)
		var shin_yr := -clampf(shin_target_r / SHIN_LEN, 0.90, 1.0)
		var shin_hr := sqrt(maxf(0.0, 1.0 - shin_yr * shin_yr))
		shin_dir_r = Vector3(-st_dir.x * shin_hr, shin_yr, -st_dir.z * shin_hr).normalized()
		if tip_step.get("active", false):
			var tip_w2: float = sin(float(tip_step.get("phase", 0.0)) * PI)
			var tip_alt2: float = float(tip_step.get("alt", 1.0))
			if tip_alt2 >= 0.0:
				shin_dir_r = (shin_dir_r - st_dir * (0.28 * tip_w2)).normalized()
			else:
				shin_dir_l = (shin_dir_l - st_dir * (0.28 * tip_w2)).normalized()

	if not dodge_slide_pose and _crouch_blend > 0.001:
		var crouch_dir := (Vector3(velocity.x, 0.0, velocity.z).normalized() if (horiz_speed > 0.35 and aim_weight < 0.35) else face_3d.lerp(aim_3d, aim_weight)).normalized()
		if crouch_dir.length_squared() < 0.0001:
			crouch_dir = face_3d
		var crouch_r := crouch_dir.cross(Vector3.UP).normalized()
		if crouch_r.length_squared() < 0.001:
			crouch_r = char_right
		var crouch_hip_y := HIP_BASE_Y - crouch_hip_drop_m
		if horiz_speed > 0.35:
			crouch_hip_y += (1.0 - absf(sin(_walk_phase))) * 0.015
		hip_y = lerpf(hip_y, crouch_hip_y, _crouch_blend)

		var gait_sw := sin(_walk_phase) * 0.22 if horiz_speed > 0.35 else 0.0
		var c_thigh_l := (crouch_dir * (0.56 + gait_sw) - crouch_r * 0.16 + Vector3.DOWN * 0.81).normalized()
		var c_thigh_r := (crouch_dir * (0.30 - gait_sw) + crouch_r * 0.16 + Vector3.DOWN * 0.92).normalized()

		var c_knee_yl := hip_y + c_thigh_l.y * THIGH_LEN
		var c_shin_tar_l := clampf(c_knee_yl - BOOT_SOLE_LEN, 0.085, SHIN_LEN)
		var c_shin_yl := -clampf(c_shin_tar_l / SHIN_LEN, 0.50, 1.0)
		var c_shin_hl := sqrt(maxf(0.0, 1.0 - c_shin_yl * c_shin_yl))
		var c_shin_l := Vector3(-crouch_dir.x * c_shin_hl, c_shin_yl, -crouch_dir.z * c_shin_hl).normalized()

		var c_knee_yr := hip_y + c_thigh_r.y * THIGH_LEN
		var c_shin_tar_r := clampf(c_knee_yr - BOOT_SOLE_LEN, 0.085, SHIN_LEN)
		var c_shin_yr := -clampf(c_shin_tar_r / SHIN_LEN, 0.48, 1.0)
		var c_shin_hr := sqrt(maxf(0.0, 1.0 - c_shin_yr * c_shin_yr))
		var c_shin_r := Vector3(-crouch_dir.x * c_shin_hr, c_shin_yr, -crouch_dir.z * c_shin_hr).normalized()

		thigh_dir_l = thigh_dir_l.slerp(c_thigh_l, _crouch_blend).normalized()
		shin_dir_l = shin_dir_l.slerp(c_shin_l, _crouch_blend).normalized()
		thigh_dir_r = thigh_dir_r.slerp(c_thigh_r, _crouch_blend).normalized()
		shin_dir_r = shin_dir_r.slerp(c_shin_r, _crouch_blend).normalized()
		boot_pitch_l = lerpf(boot_pitch_l, deg_to_rad(8.0), _crouch_blend)
		boot_pitch_r = lerpf(boot_pitch_r, deg_to_rad(-16.0), _crouch_blend)
		target_lean_forward_rad += deg_to_rad(7.0) * _crouch_blend
		shadow_scale = lerpf(shadow_scale, 1.12, _crouch_blend)

	if not dodge_slide_pose and not is_on_floor():
		var air_h := maxf(0.0, global_position.y - _last_floor_y)
		var air_w := clampf(smoothstep(0.02, 0.16, air_h) + clampf(absf(velocity.y) / 5.0, 0.0, 0.45), 0.0, 1.0)
		var rise_t := clampf((velocity.y + 1.5) / maxf(jump_velocity, 0.1), 0.0, 1.0)
		var air_tuck_l := (face_3d * lerpf(0.28, 0.58, rise_t) - char_right * 0.10 + Vector3.DOWN * lerpf(0.95, 0.80, rise_t)).normalized()
		var air_shin_l := (-face_3d * lerpf(0.26, 0.62, rise_t) + Vector3.DOWN * lerpf(0.96, 0.78, rise_t)).normalized()
		var air_tuck_r := (-face_3d * 0.16 + char_right * 0.10 + Vector3.DOWN * 0.98).normalized()
		var air_shin_r := (-face_3d * lerpf(0.32, 0.68, rise_t) + Vector3.DOWN * lerpf(0.94, 0.73, rise_t)).normalized()
		hip_y += 0.032 * air_w * rise_t
		thigh_dir_l = thigh_dir_l.slerp(air_tuck_l, air_w).normalized()
		shin_dir_l = shin_dir_l.slerp(air_shin_l, air_w).normalized()
		thigh_dir_r = thigh_dir_r.slerp(air_tuck_r, air_w).normalized()
		shin_dir_r = shin_dir_r.slerp(air_shin_r, air_w).normalized()
		boot_pitch_l = lerpf(boot_pitch_l, deg_to_rad(-16.0 * rise_t + 8.0 * (1.0 - rise_t)), air_w)
		boot_pitch_r = lerpf(boot_pitch_r, deg_to_rad(-22.0 * rise_t + 4.0 * (1.0 - rise_t)), air_w)

	if dodge_slide_pose:
		var base_hip_l := thigh_dir_l
		var base_shin_l := shin_dir_l
		var base_hip_r := thigh_dir_r
		var base_shin_r := shin_dir_r
		var base_hip_y := hip_y
		var roll_arc := sin(roll_pct * PI)

		if is_side_roll:
			# Mode 1: SIDE_ROLL -> curl compactly around pelvis center & spin 360 around cam Z
			hip_offset_l = hip_offset_l.lerp(-char_right * 0.085, tuck_w)
			hip_offset_r = hip_offset_r.lerp(char_right * 0.085, tuck_w)
			hip_y = lerpf(base_hip_y, 0.45, roll_arc * 0.92 + tuck_w * 0.08)

			var tuck_thigh_fwd := (face_3d * 0.86 + Vector3.UP * 0.51).normalized()
			var tuck_shin_back := (-face_3d * 0.84 + Vector3.DOWN * 0.54).normalized()
			thigh_dir_l = base_hip_l.slerp(tuck_thigh_fwd, tuck_w).normalized()
			shin_dir_l = base_shin_l.slerp(tuck_shin_back, tuck_w).normalized()
			thigh_dir_r = base_hip_r.slerp(tuck_thigh_fwd, tuck_w).normalized()
			shin_dir_r = base_shin_r.slerp(tuck_shin_back, tuck_w).normalized()
			leg_scale_l = lerpf(1.0, 0.84, tuck_w)
			leg_scale_r = lerpf(1.0, 0.84, tuck_w)
			boot_pitch_l = deg_to_rad(-28.0) * tuck_w
			boot_pitch_r = deg_to_rad(-28.0) * tuck_w
		elif roll_mode == RollMode.FORWARD_ROLL:
			# Mode 2: FORWARD_ROLL -> tuck head low-down, backpack at top apex, legs sweep up & flip over back
			hip_offset_l = hip_offset_l.lerp(-char_right * 0.095, duck_w)
			hip_offset_r = hip_offset_r.lerp(char_right * 0.095, duck_w)
			hip_y = lerpf(base_hip_y, 0.30, duck_w)

			var kick_w := sin(clampf((roll_pct - 0.18) / 0.60, 0.0, 1.0) * PI)
			var f_thigh := (face_3d * lerpf(0.75, -0.35, kick_w) + Vector3.UP * lerpf(0.45, 0.88, kick_w)).normalized()
			var f_shin := (-face_3d * 0.65 + Vector3.UP * lerpf(-0.62, 0.72, kick_w)).normalized()
			thigh_dir_l = base_hip_l.slerp(f_thigh, duck_w).normalized()
			shin_dir_l = base_shin_l.slerp(f_shin, duck_w).normalized()
			thigh_dir_r = base_hip_r.slerp(f_thigh, duck_w).normalized()
			shin_dir_r = base_shin_r.slerp(f_shin, duck_w).normalized()
			leg_scale_l = lerpf(1.0, 0.72, peak_w)
			leg_scale_r = lerpf(1.0, 0.72, peak_w)
			boot_pitch_l = deg_to_rad(36.0) * peak_w
			boot_pitch_r = deg_to_rad(36.0) * peak_w
		else:
			# Mode 3: BACKWARD_ROLL -> hip drops fast, pelvis + legs kick HIGH in front of chest
			hip_offset_l = hip_offset_l.lerp(-char_right * 0.105, duck_w)
			hip_offset_r = hip_offset_r.lerp(char_right * 0.105, duck_w)
			hip_y = lerpf(base_hip_y, 0.25, duck_w) + 0.11 * peak_w

			var b_thigh := (-cam_forward * lerpf(0.45, 0.58, peak_w) + Vector3.UP * lerpf(0.25, 0.82, peak_w)).normalized()
			var b_shin := (-cam_forward * lerpf(0.35, 0.78, peak_w) + Vector3.UP * lerpf(-0.45, 0.60, peak_w)).normalized()
			thigh_dir_l = base_hip_l.slerp(b_thigh, duck_w).normalized()
			shin_dir_l = base_shin_l.slerp(b_shin, duck_w).normalized()
			thigh_dir_r = base_hip_r.slerp(b_thigh, duck_w).normalized()
			shin_dir_r = base_shin_r.slerp(b_shin, duck_w).normalized()
			leg_scale_l = lerpf(1.0, 0.74, peak_w)
			leg_scale_r = lerpf(1.0, 0.74, peak_w)
			boot_pitch_l = deg_to_rad(-42.0) * peak_w
			boot_pitch_r = deg_to_rad(-42.0) * peak_w

		torso_slide_roll_rad = roll_spin_rad
		lean_axis_dir = d_dir_vis
		shadow_scale = 1.0 + 0.20 * roll_arc

	_torso_lean_forward_rad = lerpf(_torso_lean_forward_rad, 0.0 if dodge_slide_pose else target_lean_forward_rad, clampf(delta * 14.0, 0.0, 1.0))
	_lean_smooth_deg = lerpf(_lean_smooth_deg, target_side_lean_deg, clampf(delta * 14.0, 0.0, 1.0))

	var using_walk_sheet := (not dodge_slide_pose) and (not climb_active) and is_on_floor() and (_crouch_blend < 0.25) and (horiz_speed > 0.35) and is_front_rear

	# Ground Clamp: lift entire RigRoot if lowest sole or knee drops below y = 0.008m
	var knee_l_y := hip_y + thigh_dir_l.y * THIGH_LEN
	var knee_r_y := hip_y + thigh_dir_r.y * THIGH_LEN
	var foot_tip_l_y: float
	var foot_tip_r_y: float
	var lowest_y: float
	if using_walk_sheet:
		foot_tip_l_y = hip_y - WALK_CYCLE_SOLE_BELOW_HIP
		foot_tip_r_y = foot_tip_l_y
		lowest_y = foot_tip_l_y
	else:
		var ankle_l_y := knee_l_y + shin_dir_l.y * SHIN_LEN * leg_scale_l
		var ankle_r_y := knee_r_y + shin_dir_r.y * SHIN_LEN * leg_scale_r
		var sole_drop_l := BOOT_SOLE_LEN * maxf(0.45, absf(cos(boot_pitch_l))) + 0.048 * absf(sin(boot_pitch_l))
		var sole_drop_r := BOOT_SOLE_LEN * maxf(0.45, absf(cos(boot_pitch_r))) + 0.048 * absf(sin(boot_pitch_r))
		foot_tip_l_y = ankle_l_y - sole_drop_l
		foot_tip_r_y = ankle_r_y - sole_drop_r
		lowest_y = minf(minf(foot_tip_l_y, foot_tip_r_y), minf(knee_l_y - 0.024, knee_r_y - 0.024))
	var ground_lift_y := maxf(0.0, -lowest_y + 0.008) if (lowest_y < 0.008 and is_on_floor() and not dodge_slide_pose and not climb_active) else 0.0
	var air_h_shadow := maxf(0.0, global_position.y - (_climb_shadow_y if climb_active else _last_floor_y))
	var air_shadow_scale := clampf(1.0 - air_h_shadow * 0.42, 0.48, 1.0)
	rig_root.position = Vector3(0.0, ground_lift_y, 0.0)
	# GroundShadow NEVER rotates 360 and always remains pinned flat on floor / ledge top
	ground_shadow.position = Vector3(0.0, 0.015 - ground_lift_y - air_h_shadow, 0.0)
	ground_shadow.rotation = Vector3.ZERO
	ground_shadow.scale = Vector3(shadow_scale * air_shadow_scale, 1.0, shadow_scale * air_shadow_scale)
	_last_foot_tip_l_y = foot_tip_l_y + ground_lift_y
	_last_foot_tip_r_y = foot_tip_r_y + ground_lift_y
	_last_ground_lift_y = ground_lift_y

	hip_pivot.position = Vector3(0.0, hip_y, 0.0) + stance_recoil_shift

	hip_l_pivot.position = hip_offset_l
	hip_r_pivot.position = hip_offset_r
	knee_l_pivot.position = thigh_dir_l * THIGH_LEN
	knee_r_pivot.position = thigh_dir_r * THIGH_LEN
	ankle_l_pivot.position = shin_dir_l * (SHIN_LEN * leg_scale_l)
	ankle_r_pivot.position = shin_dir_r * (SHIN_LEN * leg_scale_r)

	# =========================================================================
	# 2. UNIFIED BODY PLANE ROOT + NECK + SHOULDERS + RELOAD / AIM + 2-BONE IK
	# =========================================================================
	var arm_dir_xz := _aim_dir_xz if ((aim_weight > 0.05 or is_dodge_active or _combat_aim_lock_timer > 0.0 or is_reloading) and not climb_active) else _body_facing_xz
	if arm_dir_xz.length_squared() < 0.0001:
		arm_dir_xz = Vector2.DOWN
	var arm_aim_3d := Vector3(arm_dir_xz.x, 0.0, arm_dir_xz.y).normalized()
	if dodge_slide_pose or climb_active:
		arm_aim_3d = face_3d
	var arm_right := arm_aim_3d.cross(Vector3.UP).normalized()
	if arm_right.length_squared() < 0.0001:
		arm_right = char_right

	var reload_pct := clampf(1.0 - (reload_timer.time_left / maxf(reload_duration, 0.01)), 0.0, 1.0) if is_reloading else 0.0
	var reload_work_wave := sin(reload_pct * PI) if is_reloading else 0.0
	var reload_roll_rad := deg_to_rad(5.5 * sin(reload_pct * TAU)) if is_reloading else 0.0
	var recoil_tilt_dir := -aim_3d.dot(cam_right) * deg_to_rad(_torso_recoil_deg * 0.65)
	var upright_roll_rad := 0.0 if is_side_roll else (roll_spin_rad if dodge_slide_pose else (deg_to_rad(_lean_smooth_deg) + recoil_tilt_dir + reload_roll_rad))
	var body_roll_rad := torso_slide_roll_rad if dodge_slide_pose else upright_roll_rad
	_last_body_roll_deg = rad_to_deg(body_roll_rad)
	var hip_hinge := hip_pivot.global_position
	var upright_basis := Basis(cam_right, Vector3.UP, -cam_forward).orthonormalized() * Basis(Vector3.BACK, upright_roll_rad)
	var body_basis := upright_basis * Basis(Vector3.BACK, roll_spin_rad) if is_side_roll else upright_basis

	var vert_roll_scale := Vector3.ONE
	if dodge_slide_pose and not is_side_roll:
		vert_roll_scale = Vector3(1.0 + 0.08 * peak_w, clampf(1.0 - 0.35 * peak_w - 0.10 * duck_w * (1.0 - peak_w), 0.62, 1.0), 1.0)

	body_plane_root.global_position = hip_hinge
	body_plane_root.global_basis = body_basis
	body_plane_root.scale = Vector3.ONE

	var recoil_lean_shift := -aim_3d * (sin(deg_to_rad(_torso_recoil_deg)) * 0.14) if not dodge_slide_pose else Vector3.ZERO
	var tuck_torso_drop := (0.11 * tuck_w if is_side_roll else 0.07 * duck_w) if dodge_slide_pose else 0.0
	var tuck_head_drop := (0.14 * tuck_w if is_side_roll else (0.34 * duck_w + 0.16 * peak_w)) if dodge_slide_pose else 0.0
	var torso_ref := hip_hinge + upright_basis.y * (TORSO_HIP_OFFSET_Y * vert_roll_scale.y - tuck_torso_drop - 0.012 * reload_work_wave) + recoil_lean_shift
	var head_world := torso_ref + upright_basis.y * (HEAD_TORSO_OFFSET_Y * vert_roll_scale.y - tuck_head_drop - 0.018 * reload_work_wave) + face_3d * (0.05 * tuck_w)
	head_pivot.global_position = head_world

	var arm_fwd_dot := arm_aim_3d.dot(cam_forward)
	var arm_lat_dot := arm_aim_3d.dot(cam_right)
	var front_s := smoothstep(-0.62, -0.92, arm_fwd_dot)
	var diag_rear_blend := smoothstep(0.15, 0.75, arm_fwd_dot)
	var rear_blend := smoothstep(0.45, 0.88, arm_fwd_dot)
	var r_is_near := (not is_front_rear) and (char_right.dot(cam_forward) <= 0.0)
	var hide_far_arm := _get_custom_hide_far_arm((not is_front_rear) and (absf(arm_lat_dot) > 0.45 or row in [1, 2, 3]))
	var near_is_right := r_is_near or is_front_rear

	var shoulder_w := SHOULDER_HALF_W + SHOULDER_REAR_INWARD * diag_rear_blend - (0.018 * tuck_w if dodge_slide_pose else 0.0)
	var shoulder_y := SHOULDER_Y * vert_roll_scale.y + SHOULDER_REAR_DROP_Y * rear_blend + (0.016 * sin(reload_pct * TAU) * rear_blend) - (0.035 * tuck_w if dodge_slide_pose else 0.0)
	var shoulder_fwd := lerpf(-0.005, 0.016, aim_weight) * (1.0 - rear_blend) - 0.022 * rear_blend
	var sh_off_l := -char_right * shoulder_w + face_3d * shoulder_fwd
	var sh_off_r := char_right * shoulder_w + face_3d * shoulder_fwd

	var shoulder_l_pos := torso_ref + upright_basis.x * sh_off_l.dot(cam_right) + upright_basis.y * shoulder_y + cam_forward * sh_off_l.dot(cam_forward)
	var shoulder_r_pos := torso_ref + upright_basis.x * sh_off_r.dot(cam_right) + upright_basis.y * shoulder_y + cam_forward * sh_off_r.dot(cam_forward)
	var weapon_world_pos: Vector3
	var grip_r_world: Vector3
	var grip_l_world: Vector3
	var weap_dir: Vector3

	var ready_w := 0.0 if (dodge_slide_pose or (climb_active and climb_pct < 0.80)) else aim_weight
	var lr_rad := deg_to_rad(LOW_READY_ANGLE_DEG)
	var low_fwd := lerpf(0.092, 0.118, front_s)
	var arm_reach := UPPER_ARM_LEN + FOREARM_LEN
	var combat_fwd := lerpf(arm_reach * 0.93, arm_reach * 0.72, front_s)
	var sh_mid_y := torso_ref.y + SHOULDER_Y * vert_roll_scale.y
	var elev_dx := Vector2(_aim_world_point.x - global_position.x, _aim_world_point.z - global_position.z).length()
	var raw_elev_rad := atan2(_aim_world_point.y - sh_mid_y, maxf(elev_dx, 0.25))
	var can_elev := (ready_w > 0.05) and (not dodge_slide_pose) and (not climb_active) and (not is_reloading)
	var combat_pitch_rad := clampf(raw_elev_rad, deg_to_rad(-42.0), deg_to_rad(38.0)) * (ready_w if can_elev else 0.0)
	_aim_elevation_deg = rad_to_deg(combat_pitch_rad)
	var aim_3d_pitched := (arm_aim_3d * cos(combat_pitch_rad) + Vector3.UP * sin(combat_pitch_rad)).normalized()

	var low_dir_fwd := face_3d.slerp(arm_aim_3d, front_s).normalized()
	var side_sym := -1.0 if flip else 1.0
	var lr_hip_side := arm_right * (0.042 * front_s * (1.0 - ready_w))
	var low_y_h := lerpf(0.112, 0.102, front_s) + 0.045 * _crouch_blend
	var low_pos := torso_ref + low_dir_fwd * low_fwd + lr_hip_side + upright_basis.y * (low_y_h + low_ready_bob_y)
	var combat_pos := torso_ref + arm_aim_3d * (combat_fwd * cos(combat_pitch_rad)) + upright_basis.y * (0.395 * vert_roll_scale.y + combat_fwd * sin(combat_pitch_rad) * 0.88)
	var target_ready_pos := low_pos.lerp(combat_pos, ready_w)
	var low_weap := (low_dir_fwd * cos(lr_rad) + Vector3(0.0, -sin(lr_rad), 0.0) - cam_right * (0.32 * front_s * side_sym)).normalized()
	if dodge_slide_pose:
		# Curled chest carry during roll
		var roll_chest_pos := torso_ref + face_3d * 0.13 + upright_basis.y * (0.16 * vert_roll_scale.y)
		target_ready_pos = target_ready_pos.lerp(roll_chest_pos, tuck_w)
		low_weap = (face_3d * 0.92 + Vector3(0.0, -0.22, 0.0)).normalized()
	var target_ready_dir := low_weap.slerp(aim_3d_pitched, ready_w).normalized()

	var arm_pose_ov := _get_custom_arm_weapon_pose(torso_ref, face_3d, arm_aim_3d, arm_right, char_right, shoulder_l_pos, shoulder_r_pos, target_ready_pos, target_ready_dir, ready_w, near_is_right)
	shoulder_l_pos = arm_pose_ov.get("shoulder_l", shoulder_l_pos)
	shoulder_r_pos = arm_pose_ov.get("shoulder_r", shoulder_r_pos)
	if not dodge_slide_pose:
		target_ready_pos = arm_pose_ov.get("ready_pos", target_ready_pos)
		target_ready_dir = arm_pose_ov.get("ready_dir", target_ready_dir)
	var eff_front_s := front_s
	var ov_fs := float(arm_pose_ov.get("front_s_override", -1.0))
	if ov_fs >= 0.0:
		eff_front_s = ov_fs
	shoulder_l_pivot.global_position = shoulder_l_pos
	shoulder_r_pivot.global_position = shoulder_r_pos

	if climb_active:
		var climb_reach := (UPPER_ARM_LEN + FOREARM_LEN) * 0.94
		var edge_target_c := _climb_edge_grab_pos + Vector3(0.0, 0.04, 0.0)
		var tuck_hip_pos := torso_ref + face_3d * 0.06 + char_right * 0.10 + upright_basis.y * 0.12
		var tuck_weap_dir := (face_3d * 0.22 + Vector3.DOWN * 0.97).normalized()
		var grab_l := edge_target_c - char_right * 0.125
		var grab_r := edge_target_c + char_right * 0.125
		var high_l := shoulder_l_pos + face_3d * 0.22 + Vector3(0.0, 0.26, 0.0)
		var high_r := shoulder_r_pos + face_3d * 0.22 + Vector3(0.0, 0.26, 0.0)
		var hand_l: Vector3
		var hand_r: Vector3
		var weap_tuck_w := 1.0
		if climb_pct < 0.22:
			# Fase 1: Reach & Grab from low side/hip up onto obstacle lip
			var f1 := smoothstep(0.0, 0.22, climb_pct)
			var dst_l := high_l.lerp(grab_l, 0.55)
			var dst_r := high_r.lerp(grab_r, 0.55)
			hand_l = target_ready_pos.lerp(dst_l, f1)
			hand_r = target_ready_pos.lerp(dst_r, f1)
			weap_tuck_w = f1
		elif climb_pct < 0.52:
			# Fase 2: Pull-Up - keep fists anchored at obstacle lip as chest pulls up past edge
			hand_l = grab_l
			hand_r = grab_r
			weap_tuck_w = 1.0
		elif climb_pct < 0.80:
			# Fase 3: Step-Over - push downward on edge behind/under chest then release
			var f3 := smoothstep(0.52, 0.80, climb_pct)
			var push_l := torso_ref + face_3d * 0.16 - char_right * 0.14 + Vector3(0.0, 0.18, 0.0)
			var push_r := torso_ref + face_3d * 0.16 + char_right * 0.14 + Vector3(0.0, 0.18, 0.0)
			hand_l = grab_l.lerp(push_l, f3)
			hand_r = grab_r.lerp(push_r, f3)
			weap_tuck_w = 1.0 - f3 * 0.35
		else:
			# Fase 4: Stand & Recover - return hands & revolver cleanly to LOW_READY or SIAGA
			var f4 := smoothstep(0.80, 1.0, climb_pct)
			var push_l := torso_ref + face_3d * 0.16 - char_right * 0.14 + Vector3(0.0, 0.18, 0.0)
			var push_r := torso_ref + face_3d * 0.16 + char_right * 0.14 + Vector3(0.0, 0.18, 0.0)
			hand_l = push_l.lerp(target_ready_pos, f4)
			hand_r = push_r.lerp(target_ready_pos, f4)
			weap_tuck_w = 0.65 * (1.0 - f4)

		if (hand_l - shoulder_l_pos).length() > climb_reach:
			hand_l = shoulder_l_pos + (hand_l - shoulder_l_pos).normalized() * climb_reach
		if (hand_r - shoulder_r_pos).length() > climb_reach:
			hand_r = shoulder_r_pos + (hand_r - shoulder_r_pos).normalized() * climb_reach
		grip_l_world = hand_l
		grip_r_world = hand_r
		weapon_world_pos = target_ready_pos.lerp(tuck_hip_pos, weap_tuck_w)
		weap_dir = target_ready_dir.slerp(tuck_weap_dir, weap_tuck_w).normalized()
		_weapon_contrast_tint = Color.WHITE
	elif is_reloading:
		var pct := reload_pct
		var near_shoulder := shoulder_r_pos if near_is_right else shoulder_l_pos
		var max_reload_r := (UPPER_ARM_LEN + FOREARM_LEN) * 0.90
		if is_front_rear:
			# 2-handed S/N Reload choreography clamped strictly inside 0.90*(L1+L2)
			var out_side := arm_right * (0.036 * (1.0 - rear_blend))
			var chest_work_pos := torso_ref + arm_aim_3d * 0.20 + out_side + Vector3(0.0, 0.305, 0.0)
			var rel_tilt_dir := (arm_aim_3d * cos(deg_to_rad(36.0)) + Vector3(0.0, -sin(deg_to_rad(36.0)), 0.0) - arm_right * (0.28 * (1.0 - rear_blend))).normalized()
			var belt_pouch_pt := torso_ref + arm_aim_3d * 0.11 - arm_right * (0.075 * (1.0 - (1.0 - rear_blend) * 0.25)) + Vector3(0.0, 0.140, 0.0)
			var max_belt_r := (UPPER_ARM_LEN + FOREARM_LEN) * 0.88
			var to_belt := belt_pouch_pt - shoulder_l_pos
			if to_belt.length() > max_belt_r:
				belt_pouch_pt = shoulder_l_pos + to_belt.normalized() * max_belt_r

			if pct < 0.20:
				var t := smoothstep(0.0, 0.20, pct)
				weapon_world_pos = target_ready_pos.lerp(chest_work_pos, t)
				weap_dir = target_ready_dir.slerp(rel_tilt_dir, t).normalized()
				grip_r_world = weapon_world_pos
				grip_l_world = weapon_world_pos + Vector3(0.0, -0.024, 0.0)
			elif pct < 0.45:
				if pct >= 0.21 and not _reload_shells_ejected:
					_reload_shells_ejected = true
					_eject_reload_shells()
				var open_w := sin(smoothstep(0.20, 0.45, pct) * PI)
				var reach_belt := smoothstep(0.20, 0.36, pct)
				weapon_world_pos = chest_work_pos + arm_right * (0.024 * open_w)
				weap_dir = (rel_tilt_dir + arm_right * (0.14 * open_w)).normalized()
				grip_r_world = weapon_world_pos
				var cyl_pt := weapon_world_pos + Vector3(0.0, -0.012, 0.0) - arm_right * 0.012
				grip_l_world = cyl_pt.lerp(belt_pouch_pt, reach_belt)
			elif pct < 0.75:
				var load_up := smoothstep(0.45, 0.64, pct)
				var push_pulse := sin(smoothstep(0.62, 0.75, pct) * PI)
				weapon_world_pos = chest_work_pos + Vector3(0.0, 0.028 * push_pulse, 0.0)
				weap_dir = (rel_tilt_dir + Vector3(0.0, 0.14 * push_pulse, 0.0) + arm_right * 0.10).normalized()
				grip_r_world = weapon_world_pos
				var cyl_pt := weapon_world_pos + Vector3(0.0, 0.012, 0.0) - arm_right * 0.014
				grip_l_world = belt_pouch_pt.lerp(cyl_pt, load_up)
			else:
				var snap_w := sin(smoothstep(0.75, 0.88, pct) * PI)
				var ret_t := smoothstep(0.75, 1.0, pct)
				weapon_world_pos = chest_work_pos.lerp(target_ready_pos, ret_t) + Vector3(0.0, 0.020 * snap_w, 0.0)
				weap_dir = rel_tilt_dir.slerp(target_ready_dir, ret_t).normalized()
				grip_r_world = weapon_world_pos
				grip_l_world = weapon_world_pos + Vector3(0.0, -0.022, 0.0)
		else:
			# 1-handed tactical side reload (FarArm stays hidden!): tilt ~30 deg -> dump casings -> load beat -> snap return
			var side_work_pos := torso_ref + arm_aim_3d * 0.22 + Vector3(0.0, 0.300, 0.0)
			var side_tilt_dir := (arm_aim_3d * cos(deg_to_rad(30.0)) + Vector3(0.0, -sin(deg_to_rad(30.0)), 0.0)).normalized()
			if pct < 0.20:
				var t := smoothstep(0.0, 0.20, pct)
				weapon_world_pos = target_ready_pos.lerp(side_work_pos, t)
				weap_dir = target_ready_dir.slerp(side_tilt_dir, t).normalized()
			elif pct < 0.45:
				if pct >= 0.21 and not _reload_shells_ejected:
					_reload_shells_ejected = true
					_eject_reload_shells()
				var open_w := sin(smoothstep(0.20, 0.45, pct) * PI)
				weapon_world_pos = side_work_pos + Vector3(0.0, -0.022 * open_w, 0.0)
				weap_dir = (side_tilt_dir + Vector3(0.0, -0.14 * open_w, 0.0)).normalized()
			elif pct < 0.75:
				var load_beat := sin(smoothstep(0.45, 0.75, pct) * PI * 2.0)
				weapon_world_pos = side_work_pos + Vector3(0.0, 0.022 * load_beat, 0.0) + arm_aim_3d * (0.014 * load_beat)
				weap_dir = (side_tilt_dir + Vector3(0.0, 0.16 * maxf(load_beat, -0.35), 0.0)).normalized()
			else:
				var snap_w := sin(smoothstep(0.75, 0.88, pct) * PI)
				var ret_t := smoothstep(0.75, 1.0, pct)
				weapon_world_pos = side_work_pos.lerp(target_ready_pos, ret_t) + Vector3(0.0, 0.024 * snap_w, 0.0)
				weap_dir = side_tilt_dir.slerp(target_ready_dir, ret_t).normalized()
			grip_r_world = weapon_world_pos
			grip_l_world = weapon_world_pos

		var to_wp := weapon_world_pos - near_shoulder
		if to_wp.length() > max_reload_r:
			weapon_world_pos = near_shoulder + to_wp.normalized() * max_reload_r
		if near_is_right:
			grip_r_world = weapon_world_pos
		else:
			grip_l_world = weapon_world_pos
		if is_front_rear:
			var to_gl := grip_l_world - shoulder_l_pos
			if to_gl.length() > max_reload_r:
				grip_l_world = shoulder_l_pos + to_gl.normalized() * max_reload_r
		_weapon_contrast_tint = Color.WHITE
	else:
		weapon_world_pos = target_ready_pos - arm_aim_3d * _recoil_kick_dist
		if hide_far_arm:
			# Identical 1-handed side grip on BOTH East and West (0 asymmetry!)
			grip_l_world = weapon_world_pos
			grip_r_world = weapon_world_pos
		else:
			var s_sym := -1.0 if flip else 1.0
			if near_is_right:
				grip_r_world = weapon_world_pos + arm_right * (0.004 * s_sym * (1.0 - eff_front_s))
				grip_l_world = weapon_world_pos + Vector3(0.0, -0.022, 0.0) - arm_right * (0.006 * s_sym * (1.0 - eff_front_s))
			else:
				grip_l_world = weapon_world_pos + arm_right * (0.004 * s_sym * (1.0 - eff_front_s))
				grip_r_world = weapon_world_pos + Vector3(0.0, -0.022, 0.0) - arm_right * (0.006 * s_sym * (1.0 - eff_front_s))
		weap_dir = target_ready_dir
		_weapon_contrast_tint = Color.WHITE.lerp(Color(1.18, 1.16, 1.12, 1.0), eff_front_s * (1.0 - aim_weight))

	# Unambiguous world-DOWN + gentle backward/outward pole vectors (never swings elbow sideways across backpack!)
	var elbow_bend_sign := 1.0 if arm_lat_dot >= 0.0 else -1.0
	var lat_out := cam_right * elbow_bend_sign
	var pole_y := lerpf(-0.90, -0.64, aim_weight)
	var back_bias := -arm_aim_3d * lerpf(0.32, 0.24, aim_weight)
	var pole_r := (Vector3(0.0, pole_y, 0.0) + back_bias + char_right * 0.16).normalized()
	var pole_l := (Vector3(0.0, pole_y, 0.0) + back_bias - char_right * 0.16).normalized()
	if not is_front_rear:
		var near_pole := (Vector3(0.0, pole_y, 0.0) + back_bias + lat_out * 0.10).normalized()
		var far_out_pole := (Vector3.DOWN * 0.90 + lat_out * 0.44).normalized()
		if near_is_right:
			pole_r = near_pole
			pole_l = far_out_pole
		else:
			pole_l = near_pole
			pole_r = far_out_pole

	if climb_active:
		pole_r = (Vector3.DOWN * 0.58 - face_3d * 0.52 + char_right * 0.36).normalized()
		pole_l = (Vector3.DOWN * 0.58 - face_3d * 0.52 - char_right * 0.36).normalized()

	var far_min_drop := 0.036 if (not is_front_rear and not hide_far_arm and not climb_active) else 0.0
	var r_drop := far_min_drop if not near_is_right else 0.0
	var l_drop := far_min_drop if near_is_right else 0.0
	var ik_r := _solve_2bone_ik(shoulder_r_pos, grip_r_world, UPPER_ARM_LEN, FOREARM_LEN, pole_r, elbow_bend_sign, cam_right, r_drop)
	var ik_l := _solve_2bone_ik(shoulder_l_pos, grip_l_world, UPPER_ARM_LEN, FOREARM_LEN, pole_l, elbow_bend_sign, cam_right, l_drop)

	# Keep WeaponPivot locked strictly onto near visible fist endpoint (0.00m hand-to-grip error!)
	var solved_gr_r: Vector3 = ik_r["target"]
	var solved_gr_l: Vector3 = ik_l["target"]
	if near_is_right:
		if solved_gr_r.distance_squared_to(grip_r_world) > 0.00001:
			var delta_snap := solved_gr_r - grip_r_world
			weapon_world_pos += delta_snap
			if not is_reloading:
				solved_gr_l += delta_snap
				ik_l = _solve_2bone_ik(shoulder_l_pos, solved_gr_l, UPPER_ARM_LEN, FOREARM_LEN, pole_l, elbow_bend_sign, cam_right, l_drop)
				solved_gr_l = ik_l["target"]
	else:
		if solved_gr_l.distance_squared_to(grip_l_world) > 0.00001:
			weapon_world_pos += (solved_gr_l - grip_l_world)

	weapon_pivot.global_position = weapon_world_pos
	grip_target_r.global_position = solved_gr_r
	grip_target_l.global_position = solved_gr_l

	var elbow_r_pos: Vector3 = ik_r["elbow"]
	var elbow_l_pos: Vector3 = ik_l["elbow"]
	var uarm_r_vec: Vector3 = elbow_r_pos - shoulder_r_pos
	var uarm_l_vec: Vector3 = elbow_l_pos - shoulder_l_pos
	var farm_r_vec: Vector3 = (ik_r["target"] as Vector3) - elbow_r_pos
	var farm_l_vec: Vector3 = (ik_l["target"] as Vector3) - elbow_l_pos

	elbow_r_pivot.global_position = elbow_r_pos
	elbow_l_pivot.global_position = elbow_l_pos

	if debug_draw_ik:
		_update_ik_debug_draw(shoulder_l_pos, elbow_l_pos, solved_gr_l, shoulder_r_pos, elbow_r_pos, solved_gr_r, shin_dir_l * leg_scale_l, shin_dir_r * leg_scale_r)
	elif is_instance_valid(_debug_ik_mesh_inst):
		_debug_ik_mesh_inst.visible = false

	# =========================================================================
	# 3. FRAMES, FAR-ARM HIDE, PELVIS SLIM DEPTH & WEAPON GRIP LAYERING
	# =========================================================================
	var use_far_for_l := (not is_front_rear) and r_is_near
	var use_far_for_r := (not is_front_rear) and (not r_is_near)
	var uarm_is_far_l := use_far_for_l
	var uarm_is_far_r := use_far_for_r

	upper_arm_l_sprite.texture = _get_upper_arm_texture(uarm_is_far_l)
	elbow_cap_l.texture = TEX_ELBOW_CAP_FAR if uarm_is_far_l else TEX_ELBOW_CAP
	forearm_l_sprite.texture = _get_forearm_texture(uarm_is_far_l)
	thigh_l_sprite.texture = _get_thigh_texture(use_far_for_l)
	knee_cap_l.texture = TEX_KNEE_CAP_FAR if use_far_for_l else TEX_KNEE_CAP
	shin_l_sprite.texture = _get_shin_texture(use_far_for_l, use_split_ankle)
	boot_l_sprite.texture = _get_boot_texture(use_far_for_l)

	upper_arm_r_sprite.texture = _get_upper_arm_texture(uarm_is_far_r)
	elbow_cap_r.texture = TEX_ELBOW_CAP_FAR if uarm_is_far_r else TEX_ELBOW_CAP
	forearm_r_sprite.texture = _get_forearm_texture(uarm_is_far_r)
	thigh_r_sprite.texture = _get_thigh_texture(use_far_for_r)
	knee_cap_r.texture = TEX_KNEE_CAP_FAR if use_far_for_r else TEX_KNEE_CAP
	shin_r_sprite.texture = _get_shin_texture(use_far_for_r, use_split_ankle)
	boot_r_sprite.texture = _get_boot_texture(use_far_for_r)

	var single_frame_sprites := [elbow_cap_l, elbow_cap_r, knee_cap_l, knee_cap_r, _shoulder_cap_l, _shoulder_cap_r]
	var walk4_sprites := [legs_walk_s_sprite, legs_walk_n_sprite]
	for sp in _all_part_sprites:
		if not single_frame_sprites.has(sp) and not walk4_sprites.has(sp):
			sp.frame = row
		if not walk4_sprites.has(sp):
			sp.flip_h = flip

	# Toggle between full 4-frame S/N walk sheets and modular legs cleanly
	pelvis_sprite.visible = not using_walk_sheet
	thigh_l_sprite.visible = not using_walk_sheet
	knee_cap_l.visible = not using_walk_sheet
	shin_l_sprite.visible = not using_walk_sheet
	thigh_r_sprite.visible = not using_walk_sheet
	knee_cap_r.visible = not using_walk_sheet
	shin_r_sprite.visible = not using_walk_sheet
	boot_l_sprite.visible = (not using_walk_sheet) and use_split_ankle
	boot_r_sprite.visible = (not using_walk_sheet) and use_split_ankle

	var show_arm_l := (not hide_far_arm) or (not r_is_near)
	var show_arm_r := (not hide_far_arm) or r_is_near
	_shoulder_cap_l.visible = show_arm_l and (row != 4)
	upper_arm_l_sprite.visible = show_arm_l
	elbow_cap_l.visible = show_arm_l
	forearm_l_sprite.visible = show_arm_l
	_shoulder_cap_r.visible = show_arm_r and (row != 4)
	upper_arm_r_sprite.visible = show_arm_r
	elbow_cap_r.visible = show_arm_r
	forearm_r_sprite.visible = show_arm_r

	if using_walk_sheet:
		var step_idx := posmod(int(floor(_walk_phase / (TAU * 0.25))), 4)
		legs_walk_s_sprite.visible = (row == 0)
		legs_walk_n_sprite.visible = (row == 4)
		legs_walk_s_sprite.frame = step_idx
		legs_walk_n_sprite.frame = WALK_N_ORDER[step_idx]
		legs_walk_s_sprite.flip_h = false
		legs_walk_n_sprite.flip_h = false
	else:
		legs_walk_s_sprite.visible = false
		legs_walk_n_sprite.visible = false

	var d_pack: float
	var d_pelvis: float
	var d_torso: float = 0.0
	var d_head: float
	var d_thigh_l: float
	var d_shin_l: float
	var d_thigh_r: float
	var d_shin_r: float
	var d_uarm_l: float
	var d_farm_l: float
	var d_uarm_r: float
	var d_farm_r: float
	var d_weap: float

	var d_arms_rear := 0.088
	if row == 0: # S (0 deg): Both arms & slim pelvis tucked cleanly below belt
		d_pack = 0.12
		d_thigh_l = 0.022; d_shin_l = 0.022
		d_thigh_r = 0.022; d_shin_r = 0.022
		d_torso = 0.00
		d_pelvis = 0.010
		d_head = -0.045
		d_uarm_l = -0.055; d_uarm_r = -0.055
		d_farm_l = -0.078
		d_weap = -0.090
		d_farm_r = -0.098
	elif row == 4: # N (180 deg): Weapon & arms cleanly behind torso & backpack
		d_weap = 0.105
		d_uarm_l = d_arms_rear;  d_uarm_r = d_arms_rear
		d_farm_l = d_arms_rear;  d_farm_r = d_arms_rear
		d_thigh_l = 0.025 if use_far_for_l else 0.015
		d_shin_l = d_thigh_l
		d_thigh_r = 0.025 if use_far_for_r else 0.015
		d_shin_r = d_thigh_r
		d_torso = 0.00
		d_pelvis = 0.012
		d_pack = -0.070
		d_head = -0.085
	elif row == 3: # NE / NW: FarLeg -> Pelvis(+0.024) -> NearThigh(+0.008) -> Torso(0) | Weapon(-0.032) -> NearForearm(-0.040)
		d_torso = 0.00
		d_pelvis = 0.024
		d_pack = -0.070
		d_head = -0.085
		d_thigh_l = 0.075 if use_far_for_l else 0.008
		d_shin_l = d_thigh_l
		d_thigh_r = 0.075 if use_far_for_r else 0.008
		d_shin_r = d_thigh_r
		d_weap = -0.032
		if r_is_near:
			d_uarm_r = -0.024; d_farm_r = -0.040
			d_uarm_l = 0.065;  d_farm_l = 0.055
		else:
			d_uarm_l = -0.024; d_farm_l = -0.040
			d_uarm_r = 0.065;  d_farm_r = 0.055
	else: # SE / E & SW / W: FarLeg(+0.075) -> Pelvis(+0.024) -> NearThigh(+0.008) -> Torso(0.00) | Weapon(-0.078) -> NearForearm(-0.086)
		d_pack = 0.045
		d_torso = 0.00
		d_pelvis = 0.024
		d_head = -0.045
		d_weap = -0.078
		if r_is_near:
			d_thigh_l = 0.075;  d_shin_l = 0.075
			d_thigh_r = 0.008;  d_shin_r = 0.008
		else:
			d_thigh_r = 0.075;  d_shin_r = 0.075
			d_thigh_l = 0.008;  d_shin_l = 0.008
		if r_is_near:
			d_uarm_l = 0.055;  d_farm_l = 0.045
			d_uarm_r = -0.056; d_farm_r = -0.086
		else:
			d_uarm_r = 0.055;  d_farm_r = 0.045
			d_uarm_l = -0.056; d_farm_l = -0.086

	var cam_pos := camera.global_position if is_instance_valid(camera) else (torso_ref - cam_forward * 6.3 + Vector3(0.0, 2.2, 0.0))

	var side_w := clampf(absf(face_3d.dot(cam_right)), 0.0, 1.0)
	d_pack = _apply_custom_9dir_frames_and_depth(row, flip, d_pack)
	var d_ov := _get_custom_16dir_depths(r_is_near)
	if not d_ov.is_empty():
		d_pack = float(d_ov.get("d_pack", d_pack))
		d_head = float(d_ov.get("d_head", d_head))
		d_weap = float(d_ov.get("d_weap", d_weap))
		d_uarm_l = float(d_ov.get("d_uarm_l", d_uarm_l))
		d_farm_l = float(d_ov.get("d_farm_l", d_farm_l))
		d_uarm_r = float(d_ov.get("d_uarm_r", d_uarm_r))
		d_farm_r = float(d_ov.get("d_farm_r", d_farm_r))
	elif _is_16dir_rig():
		d_head = minf(d_head, d_pack - 0.015)
	var pack_off := _get_custom_pack_off(-face_3d * lerpf(0.11, 0.215, side_w), face_3d, side_w)
	var pack_roll_y := (0.14 * peak_w if roll_mode == RollMode.FORWARD_ROLL else (-0.04 * tuck_w)) if dodge_slide_pose else 0.0
	var pack_world := torso_ref + upright_basis.x * pack_off.dot(cam_right) + upright_basis.y * ((0.365 + 0.025 * side_w) * vert_roll_scale.y + pack_roll_y) + cam_forward * pack_off.dot(cam_forward)
	var pelvis_roll_y := (0.14 * peak_w if roll_mode == RollMode.BACKWARD_ROLL else 0.0) if dodge_slide_pose else 0.0
	var pelvis_world := hip_hinge + upright_basis.y * (PELVIS_TUCK_UP_M + pelvis_roll_y)

	if dodge_slide_pose and roll_mode == RollMode.FORWARD_ROLL and peak_w > 0.15:
		# Forward roll apex: backpack sits on top of back, head tucks beneath, legs flip over behind
		d_pack = -0.095
		d_head = maxf(d_head, 0.035)
		d_thigh_l = maxf(d_thigh_l, 0.055)
		d_thigh_r = maxf(d_thigh_r, 0.055)
		d_shin_l = maxf(d_shin_l, 0.070)
		d_shin_r = maxf(d_shin_r, 0.070)
	elif dodge_slide_pose and roll_mode == RollMode.BACKWARD_ROLL and peak_w > 0.15:
		# Backward roll apex: pelvis & legs kick HIGH in front of torso/head/arms!
		d_pelvis = -0.105
		d_thigh_l = -0.115
		d_thigh_r = -0.115
		d_shin_l = -0.125
		d_shin_r = -0.125
		d_head = maxf(d_head, -0.015)

	var part_cam_basis := cam_basis
	var roll_torso_ref := torso_ref
	var roll_head_world := head_world
	var roll_pack_world := pack_world
	var roll_pelvis_world := pelvis_world
	var r_hip_l_w := hip_l_pivot.global_position
	var r_knee_l_w := knee_l_pivot.global_position
	var r_ankle_l_w := ankle_l_pivot.global_position
	var r_hip_r_w := hip_r_pivot.global_position
	var r_knee_r_w := knee_r_pivot.global_position
	var r_ankle_r_w := ankle_r_pivot.global_position
	var r_thigh_dir_l := thigh_dir_l
	var r_shin_dir_l := shin_dir_l
	var r_thigh_dir_r := thigh_dir_r
	var r_shin_dir_r := shin_dir_r
	var r_sh_l := shoulder_l_pos
	var r_el_l := elbow_l_pos
	var r_gr_l := solved_gr_l
	var r_sh_r := shoulder_r_pos
	var r_el_r := elbow_r_pos
	var r_gr_r := solved_gr_r
	var r_weap_pos := weapon_world_pos
	var r_weap_dir := weap_dir
	var r_arm_aim := arm_aim_3d
	var sh_uarm_l_vec := uarm_l_vec
	var sh_uarm_r_vec := uarm_r_vec
	var sh_farm_l_vec := farm_l_vec
	var sh_farm_r_vec := farm_r_vec
	var roll_part_scale := vert_roll_scale
	if dodge_slide_pose and is_side_roll:
		var spin_rot := Basis(-cam_forward, roll_spin_rad)
		part_cam_basis = cam_basis * Basis(Vector3.BACK, roll_spin_rad)
		roll_part_scale = Vector3.ONE * (1.0 - 0.12 * tuck_w)
		roll_torso_ref = hip_hinge + spin_rot * (torso_ref - hip_hinge)
		roll_head_world = hip_hinge + spin_rot * (head_world - hip_hinge)
		roll_pack_world = hip_hinge + spin_rot * (pack_world - hip_hinge)
		roll_pelvis_world = hip_hinge + spin_rot * (pelvis_world - hip_hinge)
		r_hip_l_w = hip_hinge + spin_rot * (hip_l_pivot.global_position - hip_hinge)
		r_knee_l_w = hip_hinge + spin_rot * (knee_l_pivot.global_position - hip_hinge)
		r_ankle_l_w = hip_hinge + spin_rot * (ankle_l_pivot.global_position - hip_hinge)
		r_hip_r_w = hip_hinge + spin_rot * (hip_r_pivot.global_position - hip_hinge)
		r_knee_r_w = hip_hinge + spin_rot * (knee_r_pivot.global_position - hip_hinge)
		r_ankle_r_w = hip_hinge + spin_rot * (ankle_r_pivot.global_position - hip_hinge)
		r_thigh_dir_l = (spin_rot * thigh_dir_l).normalized()
		r_shin_dir_l = (spin_rot * shin_dir_l).normalized()
		r_thigh_dir_r = (spin_rot * thigh_dir_r).normalized()
		r_shin_dir_r = (spin_rot * shin_dir_r).normalized()
		r_sh_l = hip_hinge + spin_rot * (shoulder_l_pos - hip_hinge)
		r_el_l = hip_hinge + spin_rot * (elbow_l_pos - hip_hinge)
		r_gr_l = hip_hinge + spin_rot * (solved_gr_l - hip_hinge)
		r_sh_r = hip_hinge + spin_rot * (shoulder_r_pos - hip_hinge)
		r_el_r = hip_hinge + spin_rot * (elbow_r_pos - hip_hinge)
		r_gr_r = hip_hinge + spin_rot * (solved_gr_r - hip_hinge)
		r_weap_pos = hip_hinge + spin_rot * (weapon_world_pos - hip_hinge)
		r_weap_dir = (spin_rot * weap_dir).normalized()
		r_arm_aim = (spin_rot * arm_aim_3d).normalized()
		uarm_l_vec = r_el_l - r_sh_l
		uarm_r_vec = r_el_r - r_sh_r
		farm_l_vec = r_gr_l - r_el_l
		farm_r_vec = r_gr_r - r_el_r
		torso_pivot.global_position = roll_torso_ref
		head_pivot.global_position = roll_head_world
		shoulder_l_pivot.global_position = r_sh_l
		shoulder_r_pivot.global_position = r_sh_r
		elbow_l_pivot.global_position = r_el_l
		elbow_r_pivot.global_position = r_el_r
		weapon_pivot.global_position = r_weap_pos
		grip_target_l.global_position = r_gr_l
		grip_target_r.global_position = r_gr_r
		_arm_roll_snap = true
	else:
		if dodge_slide_pose:
			# Apply tiny diagonal tilt for Forward/Backward roll without spinning 360 around Z
			part_cam_basis = cam_basis * Basis(Vector3.BACK, roll_spin_rad)
			_arm_roll_snap = true
		torso_pivot.global_position = torso_ref
		head_pivot.global_position = head_world

	_project_body_plane_part(pelvis_sprite, _depth_ray_pos(roll_pelvis_world, d_pelvis, roll_torso_ref, cam_pos, cam_forward), body_basis, PELVIS_CHUNKY_SCALE * roll_part_scale)
	_project_body_plane_part(legs_walk_s_sprite, _depth_ray_pos(hip_hinge, d_pelvis, roll_torso_ref, cam_pos, cam_forward), body_basis)
	_project_body_plane_part(legs_walk_n_sprite, _depth_ray_pos(hip_hinge, d_pelvis, roll_torso_ref, cam_pos, cam_forward), body_basis)
	_project_body_plane_part(torso_sprite, _depth_ray_pos(roll_torso_ref, d_torso, roll_torso_ref, cam_pos, cam_forward), body_basis, roll_part_scale)
	_project_body_plane_part(head_sprite, _depth_ray_pos(roll_head_world, d_head, roll_torso_ref, cam_pos, cam_forward), body_basis, roll_part_scale)
	_project_body_plane_part(backpack_sprite, _depth_ray_pos(roll_pack_world, d_pack, roll_torso_ref, cam_pos, cam_forward), body_basis, roll_part_scale)

	_project_vertical_limb(thigh_l_sprite, _depth_ray_pos(r_hip_l_w, d_thigh_l, roll_torso_ref, cam_pos, cam_forward), r_thigh_dir_l, part_cam_basis, is_front_rear and not dodge_slide_pose, leg_scale_l, dodge_slide_pose)
	_project_vertical_limb(shin_l_sprite, _depth_ray_pos_no_sink(r_knee_l_w, d_shin_l, roll_torso_ref, cam_pos, cam_forward), r_shin_dir_l, part_cam_basis, is_front_rear and not dodge_slide_pose, leg_scale_l, dodge_slide_pose)
	_project_boot_sprite(boot_l_sprite, _depth_ray_pos_no_sink(r_ankle_l_w, d_shin_l - 0.004, roll_torso_ref, cam_pos, cam_forward), part_cam_basis, boot_pitch_l, flip)
	_project_vertical_limb(thigh_r_sprite, _depth_ray_pos(r_hip_r_w, d_thigh_r, roll_torso_ref, cam_pos, cam_forward), r_thigh_dir_r, part_cam_basis, is_front_rear and not dodge_slide_pose, leg_scale_r, dodge_slide_pose)
	_project_vertical_limb(shin_r_sprite, _depth_ray_pos_no_sink(r_knee_r_w, d_shin_r, roll_torso_ref, cam_pos, cam_forward), r_shin_dir_r, part_cam_basis, is_front_rear and not dodge_slide_pose, leg_scale_r, dodge_slide_pose)
	_project_boot_sprite(boot_r_sprite, _depth_ray_pos_no_sink(r_ankle_r_w, d_shin_r - 0.004, roll_torso_ref, cam_pos, cam_forward), part_cam_basis, boot_pitch_r, flip)

	var knee_cap_lift := Vector3(0.0, 0.014 if row == 4 else 0.0, 0.0)
	var knee_cap_d := 0.008 if row == 4 else 0.004
	var knee_cap_sc := 1.15 if row == 4 else 1.05
	var cap_roll := roll_spin_rad if dodge_slide_pose else 0.0
	_project_upright_part(knee_cap_l, _depth_ray_pos(r_knee_l_w + knee_cap_lift, d_thigh_l - knee_cap_d, roll_torso_ref, cam_pos, cam_forward), cam_forward, cam_right, cap_roll, knee_cap_sc)
	_project_upright_part(knee_cap_r, _depth_ray_pos(r_knee_r_w + knee_cap_lift, d_thigh_r - knee_cap_d, roll_torso_ref, cam_pos, cam_forward), cam_forward, cam_right, cap_roll, knee_cap_sc)

	_apply_combined_modulate()

	_last_roll_smooth_t = 1.0 if _arm_roll_snap else clampf(anim_dt * 26.0, 0.0, 1.0)
	_project_upright_part(_shoulder_cap_l, _depth_ray_pos(r_sh_l, d_uarm_l + 0.008, roll_torso_ref, cam_pos, cam_forward), cam_forward, cam_right, cap_roll, 1.0)
	_project_upper_arm_limb(upper_arm_l_sprite, _depth_ray_pos(r_sh_l, d_uarm_l, roll_torso_ref, cam_pos, cam_forward), uarm_l_vec, part_cam_basis, row, flip, uarm_is_far_l, &"l" if show_arm_l else &"snap_l")
	_project_upright_part(elbow_cap_l, _depth_ray_pos(r_el_l, d_farm_l + 0.006, roll_torso_ref, cam_pos, cam_forward), cam_forward, cam_right, cap_roll, 1.0)
	_project_forearm_limb(forearm_l_sprite, _depth_ray_pos(r_el_l, d_farm_l, roll_torso_ref, cam_pos, cam_forward), _depth_ray_pos(r_gr_l, d_farm_l, roll_torso_ref, cam_pos, cam_forward), farm_l_vec, part_cam_basis, row, flip, _get_custom_forearm_foreshorten_x(uarm_is_far_l), r_arm_aim, &"l" if show_arm_l else &"snap_l")

	_project_upright_part(_shoulder_cap_r, _depth_ray_pos(r_sh_r, d_uarm_r + 0.008, roll_torso_ref, cam_pos, cam_forward), cam_forward, cam_right, cap_roll, 1.0)
	_project_upper_arm_limb(upper_arm_r_sprite, _depth_ray_pos(r_sh_r, d_uarm_r, roll_torso_ref, cam_pos, cam_forward), uarm_r_vec, part_cam_basis, row, flip, uarm_is_far_r, &"r" if show_arm_r else &"snap_r")
	_project_upright_part(elbow_cap_r, _depth_ray_pos(r_el_r, d_farm_r + 0.006, roll_torso_ref, cam_pos, cam_forward), cam_forward, cam_right, cap_roll, 1.0)
	_project_forearm_limb(forearm_r_sprite, _depth_ray_pos(r_el_r, d_farm_r, roll_torso_ref, cam_pos, cam_forward), _depth_ray_pos(r_gr_r, d_farm_r, roll_torso_ref, cam_pos, cam_forward), farm_r_vec, part_cam_basis, row, flip, _get_custom_forearm_foreshorten_x(uarm_is_far_r), r_arm_aim, &"r" if show_arm_r else &"snap_r")

	var low_ready_s_profile := (row == 0) and (not is_reloading) and (not dodge_slide_pose) and (not climb_active) and (ready_w < 0.45)
	var weap_row_used := _get_weapon_row_override(row, low_ready_s_profile)
	var weap_flip_used := false if low_ready_s_profile else flip
	weapon_sprite.frame = weap_row_used
	weapon_sprite.flip_h = weap_flip_used
	var low_ready_s_tilt_rad := deg_to_rad(-88.0) if low_ready_s_profile else 0.0
	var eff_weap_ready_w := 0.0 if (climb_active and climb_pct < 0.80) else ready_w
	_project_weapon_sprite(
		weapon_sprite,
		_depth_ray_pos(r_weap_pos, d_weap, roll_torso_ref, cam_pos, cam_forward),
		r_weap_dir,
		part_cam_basis,
		weap_row_used,
		weap_flip_used,
		low_ready_s_tilt_rad,
		dodge_slide_pose,
		eff_weap_ready_w < 0.98,
		false,
		eff_weap_ready_w,
		combat_pitch_rad
	)

	var grip_off_px: Vector2 = _get_weapon_grip_off_px(weap_row_used)
	var actual_grip_px := Vector2(22.0 - grip_off_px.x, 12.0 + grip_off_px.y)
	var m_px: Vector2 = _get_weapon_muzzle_px(weap_row_used)
	var mx_rel := (m_px.x - actual_grip_px.x) * WEAPON_PIXEL_SIZE
	var my_rel := (actual_grip_px.y - m_px.y) * WEAPON_PIXEL_SIZE
	muzzle_point.position = Vector3(-mx_rel if weap_flip_used else mx_rel, my_rel, 0.016)
	var c_px: Vector2 = _get_weapon_cylinder_px(weap_row_used)
	var cx_rel := (c_px.x - actual_grip_px.x) * WEAPON_PIXEL_SIZE
	var cy_rel := (actual_grip_px.y - c_px.y) * WEAPON_PIXEL_SIZE
	casing_eject_point.position = Vector3(-cx_rel if weap_flip_used else cx_rel, cy_rel, 0.018)
	_last_weap_world_dir = r_weap_dir
	_update_flashlight_mount_pose(weap_row_used, weap_flip_used, r_weap_dir, actual_grip_px)
	_update_weapon_flashlight_pose(r_weap_dir, aim_3d, face_3d, dodge_slide_pose, climb_active, eff_weap_ready_w, aim_3d_pitched, anim_dt, _arm_roll_snap)
	_arm_roll_snap = false
	_sync_shadow_caster_rig(
		face_3d,
		d_dir_vis,
		horiz_speed,
		dodge_slide_pose,
		slide_blend,
		torso_ref,
		head_world,
		hip_hinge,
		shoulder_l_pos,
		shoulder_r_pos,
		elbow_l_pos,
		elbow_r_pos,
		sh_uarm_l_vec,
		sh_uarm_r_vec,
		sh_farm_l_vec,
		sh_farm_r_vec,
		thigh_dir_l,
		thigh_dir_r,
		shin_dir_l,
		shin_dir_r,
		leg_scale_l,
		leg_scale_r,
		boot_pitch_l,
		boot_pitch_r,
		weapon_world_pos,
		weap_dir,
		low_ready_s_profile
	)


func _solve_2bone_ik(shoulder_pos: Vector3, target_pos: Vector3, l1: float, l2: float, pole_dir: Vector3, bend_sign: float = 1.0, cam_r: Vector3 = Vector3.RIGHT, min_drop_y: float = 0.0) -> Dictionary:
	var to_target := target_pos - shoulder_pos
	var raw_dist := to_target.length()
	# Anatomical elbow flexion clamped strictly within [15 deg .. 125 deg] -> interior angle [55 deg .. 165 deg]
	var min_flex_d := sqrt(maxf(0.0025, l1 * l1 + l2 * l2 - 2.0 * l1 * l2 * cos(deg_to_rad(180.0 - IK_ELBOW_FLEX_MAX_DEG))))
	var max_flex_d := sqrt(maxf(0.0025, l1 * l1 + l2 * l2 - 2.0 * l1 * l2 * cos(deg_to_rad(180.0 - IK_ELBOW_FLEX_MIN_DEG))))
	var max_reach_d := minf((l1 + l2) * IK_MAX_REACH_RATIO, max_flex_d)
	var min_dist := maxf(0.05, maxf(absf(l1 - l2) + 0.02, min_flex_d))
	var d := clampf(raw_dist, min_dist, max_reach_d)
	var fwd := to_target / raw_dist if raw_dist > 0.0001 else Vector3.DOWN
	var clamped_target := shoulder_pos + fwd * d

	var cos_a := clampf((l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d), -1.0, 1.0)
	var sin_a := sqrt(maxf(0.0, 1.0 - cos_a * cos_a))

	# Locked per-side anti-elbow-flip pole projection (never flips sign automatically!)
	var ortho_pole := pole_dir - fwd * pole_dir.dot(fwd)
	if ortho_pole.length_squared() < 0.0005:
		var locked_pole := (Vector3.DOWN * 0.94 + cam_r * (0.34 * bend_sign)).normalized()
		ortho_pole = locked_pole - fwd * locked_pole.dot(fwd)
	if ortho_pole.length_squared() < 0.0005:
		ortho_pole = cam_r * bend_sign
	ortho_pole = ortho_pole.normalized()

	var elbow := shoulder_pos + (fwd * cos_a + ortho_pole * sin_a) * l1
	var max_elbow_y := shoulder_pos.y - min_drop_y
	if elbow.y > max_elbow_y:
		elbow.y = max_elbow_y
		var off := elbow - shoulder_pos
		if off.length_squared() > 0.0001:
			elbow = shoulder_pos + off.normalized() * l1
		else:
			elbow = shoulder_pos + Vector3.DOWN * l1
	return {"elbow": elbow, "target": clamped_target}


func _project_upright_part(
	sp: Sprite3D,
	world_pos: Vector3,
	cam_fwd: Vector3,
	cam_right: Vector3,
	roll_rad: float = 0.0,
	scale_y: float = 1.0
) -> void:
	sp.global_position = world_pos
	sp.global_basis = Basis(cam_right, Vector3.UP, -cam_fwd).orthonormalized() * Basis(Vector3.BACK, roll_rad)
	sp.scale = Vector3(1.0, scale_y, 1.0)


func _update_ik_debug_draw(sh_l: Vector3, el_l: Vector3, gr_l: Vector3, sh_r: Vector3, el_r: Vector3, gr_r: Vector3, shin_dl: Vector3, shin_dr: Vector3) -> void:
	if not is_instance_valid(_debug_ik_mesh_inst):
		_debug_ik_mesh = ImmediateMesh.new()
		_debug_ik_mesh_inst = MeshInstance3D.new()
		_debug_ik_mesh_inst.name = "IKDebugLines"
		_debug_ik_mesh_inst.top_level = true
		_debug_ik_mesh_inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.vertex_color_use_as_albedo = true
		mat.no_depth_test = true
		_debug_ik_mesh_inst.material_override = mat
		_debug_ik_mesh_inst.mesh = _debug_ik_mesh
		rig_root.add_child(_debug_ik_mesh_inst)
	_debug_ik_mesh_inst.visible = true
	_debug_ik_mesh.clear_surfaces()
	_debug_ik_mesh.surface_begin(Mesh.PRIMITIVE_LINES)
	_debug_ik_mesh.surface_set_color(Color.CYAN)
	_debug_ik_mesh.surface_add_vertex(sh_l); _debug_ik_mesh.surface_add_vertex(el_l)
	_debug_ik_mesh.surface_add_vertex(el_l); _debug_ik_mesh.surface_add_vertex(gr_l)
	_debug_ik_mesh.surface_set_color(Color.YELLOW)
	_debug_ik_mesh.surface_add_vertex(sh_r); _debug_ik_mesh.surface_add_vertex(el_r)
	_debug_ik_mesh.surface_add_vertex(el_r); _debug_ik_mesh.surface_add_vertex(gr_r)
	_debug_ik_mesh.surface_set_color(Color.MAGENTA)
	_debug_ik_mesh.surface_add_vertex(hip_l_pivot.global_position); _debug_ik_mesh.surface_add_vertex(knee_l_pivot.global_position)
	_debug_ik_mesh.surface_add_vertex(knee_l_pivot.global_position); _debug_ik_mesh.surface_add_vertex(ankle_l_pivot.global_position)
	_debug_ik_mesh.surface_add_vertex(ankle_l_pivot.global_position); _debug_ik_mesh.surface_add_vertex(ankle_l_pivot.global_position + Vector3.DOWN * BOOT_SOLE_LEN)
	_debug_ik_mesh.surface_set_color(Color.GREEN)
	_debug_ik_mesh.surface_add_vertex(hip_r_pivot.global_position); _debug_ik_mesh.surface_add_vertex(knee_r_pivot.global_position)
	_debug_ik_mesh.surface_add_vertex(knee_r_pivot.global_position); _debug_ik_mesh.surface_add_vertex(ankle_r_pivot.global_position)
	_debug_ik_mesh.surface_add_vertex(ankle_r_pivot.global_position); _debug_ik_mesh.surface_add_vertex(ankle_r_pivot.global_position + Vector3.DOWN * BOOT_SOLE_LEN)
	_debug_ik_mesh.surface_end()

	# Distinct colored 3D diamond markers for F2 Sendi: Shoulder=Blue, Elbow=Gold/Yellow, Wrist/Grip=Lime Green
	_debug_ik_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_debug_joint_dot(_debug_ik_mesh, sh_l, 0.024, Color(0.18, 0.65, 1.0))
	_add_debug_joint_dot(_debug_ik_mesh, sh_r, 0.024, Color(0.18, 0.65, 1.0))
	_add_debug_joint_dot(_debug_ik_mesh, el_l, 0.024, Color(1.0, 0.85, 0.12))
	_add_debug_joint_dot(_debug_ik_mesh, el_r, 0.024, Color(1.0, 0.85, 0.12))
	_add_debug_joint_dot(_debug_ik_mesh, gr_l, 0.026, Color(0.22, 1.0, 0.36))
	_add_debug_joint_dot(_debug_ik_mesh, gr_r, 0.026, Color(0.22, 1.0, 0.36))
	_debug_ik_mesh.surface_end()


func _add_debug_joint_dot(mesh: ImmediateMesh, center: Vector3, r: float, col: Color) -> void:
	mesh.surface_set_color(col)
	var top := center + Vector3(0.0, r, 0.0)
	var bot := center + Vector3(0.0, -r, 0.0)
	var xp := center + Vector3(r, 0.0, 0.0)
	var xm := center + Vector3(-r, 0.0, 0.0)
	var zp := center + Vector3(0.0, 0.0, r)
	var zm := center + Vector3(0.0, 0.0, -r)
	for tri in [
		[top, xp, zp], [top, zp, xm], [top, xm, zm], [top, zm, xp],
		[bot, zp, xp], [bot, xm, zp], [bot, zm, xm], [bot, xp, zm]
	]:
		mesh.surface_add_vertex(tri[0])
		mesh.surface_add_vertex(tri[1])
		mesh.surface_add_vertex(tri[2])


func _depth_ray_pos(world_pos: Vector3, d_m: float, torso_pos: Vector3, cam_pos: Vector3, cam_fwd: Vector3) -> Vector3:
	var v := world_pos - cam_pos
	var cur_z := v.dot(cam_fwd)
	var torso_z := (torso_pos - cam_pos).dot(cam_fwd)
	if cur_z <= 0.2 or torso_z <= 0.2:
		return world_pos + cam_fwd * d_m
	var target_z := maxf(0.25, torso_z + d_m)
	return cam_pos + v * (target_z / cur_z)


func _depth_ray_pos_no_sink(world_pos: Vector3, d_m: float, torso_pos: Vector3, cam_pos: Vector3, cam_fwd: Vector3) -> Vector3:
	# Prevent foreground shins/boots from being pushed back along the downward camera ray below floor y=0
	var v := world_pos - cam_pos
	var cur_z := v.dot(cam_fwd)
	var torso_z := (torso_pos - cam_pos).dot(cam_fwd)
	if cur_z <= 0.2 or torso_z <= 0.2:
		return world_pos + cam_fwd * d_m
	var target_z := maxf(0.25, minf(torso_z + d_m, cur_z))
	return cam_pos + v * (target_z / cur_z)


func _project_body_plane_part(sp: Sprite3D, world_pos: Vector3, body_basis: Basis, part_scale: Vector3 = Vector3.ONE) -> void:
	sp.global_position = world_pos
	sp.global_basis = body_basis
	sp.scale = part_scale


func _project_boot_sprite(sp: Sprite3D, world_pos: Vector3, cam_basis: Basis, pitch_rad: float, flip: bool) -> void:
	sp.global_position = world_pos
	var sign_flip := -1.0 if flip else 1.0
	sp.global_basis = cam_basis * Basis(Vector3.BACK, pitch_rad * sign_flip)
	sp.scale = Vector3.ONE


func _project_upper_arm_limb(
	sp: Sprite3D,
	world_pos: Vector3,
	bone_vec: Vector3,
	cam_basis: Basis,
	row: int,
	flip: bool,
	is_far: bool,
	smooth_key: StringName = &"none"
) -> void:
	sp.global_position = world_pos
	var dx := bone_vec.dot(cam_basis.x)
	var dy := bone_vec.dot(cam_basis.y)
	var d_2d := Vector2(dx, dy)
	var len_2d := d_2d.length()
	var rest_arr := UPPER_ARM_FAR_REST_SCREEN_DEG if is_far else UPPER_ARM_REST_SCREEN_DEG
	var rest_rad := deg_to_rad(rest_arr[clampi(row, 0, rest_arr.size() - 1)])
	var n_x := -cos(rest_rad) if flip else cos(rest_rad)
	var n_dir := Vector2(n_x, sin(rest_rad)).normalized()
	var target_roll := n_dir.angle_to(d_2d / len_2d) if len_2d > 0.025 else 0.0
	var roll := target_roll
	if smooth_key == &"l":
		_smooth_roll_uarm_l = target_roll if _arm_roll_snap else lerp_angle(_smooth_roll_uarm_l, target_roll, _last_roll_smooth_t)
		roll = _smooth_roll_uarm_l
	elif smooth_key == &"snap_l":
		_smooth_roll_uarm_l = target_roll
	elif smooth_key == &"r":
		_smooth_roll_uarm_r = target_roll if _arm_roll_snap else lerp_angle(_smooth_roll_uarm_r, target_roll, _last_roll_smooth_t)
		roll = _smooth_roll_uarm_r
	elif smooth_key == &"snap_r":
		_smooth_roll_uarm_r = target_roll
	sp.global_basis = cam_basis * Basis(Vector3.BACK, roll)
	sp.scale = Vector3(1.0, clampf(len_2d / UPPER_ARM_RAW_M, 0.80, 1.20), 1.0)


func _project_vertical_limb(
	sp: Sprite3D,
	world_pos: Vector3,
	bone_vec: Vector3,
	cam_basis: Basis,
	is_front_rear: bool,
	scale_param: Variant = 1.0,
	allow_fold: bool = false
) -> void:
	sp.global_position = world_pos
	var dx := bone_vec.dot(cam_basis.x)
	var dy := bone_vec.dot(cam_basis.y)
	if scale_param is bool and scale_param:
		# Upper arm driven by 2-Bone IK: keep sleeve overlapping elbow & cover shoulder->elbow stretch cleanly
		var d_2d := Vector2(dx, dy)
		var len_2d := d_2d.length()
		var roll := Vector2.DOWN.angle_to(d_2d / len_2d) if len_2d > 0.015 else clampf(dx * 0.34, -0.35, 0.35)
		sp.global_basis = cam_basis * Basis(Vector3.BACK, roll)
		sp.scale = Vector3(1.0, clampf(len_2d / UPPER_ARM_RAW_M, 0.72, 1.25), 1.0)
		return

	var scale_y := float(scale_param)
	var dir_n := bone_vec.normalized() if bone_vec.length_squared() > 0.0001 else Vector3.DOWN
	var ndx := dir_n.dot(cam_basis.x)
	var ndy := dir_n.dot(cam_basis.y)
	var l_roll := 0.0
	if is_front_rear:
		l_roll = clampf(ndx * 0.34, -0.35, 0.35)
	else:
		if not allow_fold and ndy > -0.10:
			ndy = -0.10
		var desired := atan2(ndy, ndx)
		var max_fold := deg_to_rad(125.0) if allow_fold else deg_to_rad(82.0)
		l_roll = clampf(wrapf(desired + PI * 0.5, -PI, PI), -max_fold, max_fold)
	sp.global_basis = cam_basis * Basis(Vector3.BACK, l_roll)
	sp.scale = Vector3(1.0, scale_y, 1.0)


func _project_forearm_limb(
	sp: Sprite3D,
	elbow_world_pos: Vector3,
	grip_world_pos: Vector3,
	bone_vec: Vector3,
	cam_basis: Basis,
	row: int,
	flip: bool,
	extra_sx: float = 1.0,
	fallback_aim_3d: Vector3 = Vector3.DOWN,
	smooth_key: StringName = &"none"
) -> void:
	var dx := bone_vec.dot(cam_basis.x)
	var dy := bone_vec.dot(cam_basis.y)
	var d_2d := Vector2(dx, dy)
	var len_2d := d_2d.length()

	var rest_rad := deg_to_rad(FOREARM_REST_SCREEN_DEG[clampi(row, 0, FOREARM_REST_SCREEN_DEG.size() - 1)])
	var n_x := -cos(rest_rad) if flip else cos(rest_rad)
	var n_dir := Vector2(n_x, sin(rest_rad)).normalized()

	# Stabilize foreshortened direction when arm points toward/away from camera (prevents 180-deg flip spin!)
	var aim_2d := Vector2(fallback_aim_3d.dot(cam_basis.x), fallback_aim_3d.dot(cam_basis.y)) + Vector2(0.0, -0.35)
	if aim_2d.length_squared() < 0.001:
		aim_2d = Vector2(n_x, -0.8)
	aim_2d = aim_2d.normalized()
	var dir_2d := d_2d.normalized() if len_2d > 0.012 else aim_2d
	if len_2d < 0.055:
		dir_2d = aim_2d.slerp(dir_2d, smoothstep(0.012, 0.055, len_2d)).normalized()

	# Proportional foreshortening without squashing into a wide pancake, plus smooth lerp_angle
	var sx := clampf(FOREARM_VISUAL_SCALE * clampf(extra_sx, 0.76, 1.08), 0.74, 0.96)
	var sy := clampf(len_2d / FOREARM_FIST_BONE_M, 0.56, 1.08)
	var scaled_rest := Vector2(n_dir.x * sx, n_dir.y * sy).normalized()
	var target_roll := scaled_rest.angle_to(dir_2d)

	var roll := target_roll
	if smooth_key == &"l":
		_smooth_roll_farm_l = target_roll if _arm_roll_snap else lerp_angle(_smooth_roll_farm_l, target_roll, _last_roll_smooth_t)
		roll = _smooth_roll_farm_l
	elif smooth_key == &"snap_l":
		_smooth_roll_farm_l = target_roll
	elif smooth_key == &"r":
		_smooth_roll_farm_r = target_roll if _arm_roll_snap else lerp_angle(_smooth_roll_farm_r, target_roll, _last_roll_smooth_t)
		roll = _smooth_roll_farm_r
	elif smooth_key == &"snap_r":
		_smooth_roll_farm_r = target_roll

	var rot_basis := cam_basis * Basis(Vector3.BACK, roll)
	sp.global_basis = rot_basis
	sp.scale = Vector3(sx, sy, 1.0)
	# Pin visual FIST endpoint strictly onto grip_world_pos (0.000 m separation from brown handle!)
	var fist_offset_world := rot_basis * Vector3(n_dir.x * sx * FOREARM_FIST_BONE_M, n_dir.y * sy * FOREARM_FIST_BONE_M, 0.0)
	if len_2d > 0.012:
		sp.global_position = grip_world_pos - fist_offset_world
	else:
		sp.global_position = elbow_world_pos


func _project_weapon_sprite(
	sp: Sprite3D,
	world_pos: Vector3,
	bone_dir: Vector3,
	cam_basis: Basis,
	row: int,
	flip: bool,
	low_ready_s_tilt_rad: float = 0.0,
	is_sliding: bool = false,
	is_low_ready_side: bool = false,
	is_shadow: bool = false,
	ready_w: float = 1.0,
	elev_rad: float = 0.0
) -> float:
	sp.global_position = world_pos
	sp.scale = Vector3.ONE
	var g_off: Vector2 = _get_weapon_grip_off_px(row)
	sp.offset = Vector2(-g_off.x if flip else g_off.x, g_off.y)

	var dx := bone_dir.dot(cam_basis.x)
	var dy := bone_dir.dot(cam_basis.y)
	var target_roll := 0.0
	if low_ready_s_tilt_rad != 0.0:
		target_roll = low_ready_s_tilt_rad + deg_to_rad(_muzzle_flip_deg * 0.45)
	elif row == 0 or row == _get_flashlight_hidden_rear_row():
		target_roll = clampf(dx * 0.36, -0.38, 0.38) + deg_to_rad(_muzzle_flip_deg * 0.45)
	else:
		var n_dir := Vector2(-1.0 if flip else 1.0, 0.0)
		var d_2d := Vector2(dx, dy)
		if d_2d.length_squared() < 0.015:
			d_2d = n_dir
		else:
			d_2d = d_2d.normalized()
		var raw_ang := n_dir.angle_to(d_2d)
		var base_ang := raw_ang
		# Clamp visual diagonal barrel angle to natural isometric camera projection + 3D elevation in SIAGA,
		# and point steeply downward (60-75 deg toward ground) in LOW_READY (ready_w == 0)
		if is_reloading:
			base_ang = clampf(raw_ang, deg_to_rad(-42.0), deg_to_rad(42.0))
		elif is_sliding:
			base_ang = clampf(raw_ang, deg_to_rad(-24.0), deg_to_rad(24.0))
		else:
			var elev_offset := clampf(elev_rad, deg_to_rad(-42.0), deg_to_rad(38.0)) * (-1.0 if flip else 1.0)
			var combat_ang := raw_ang
			if row == 3:
				combat_ang = (clampf(raw_ang, deg_to_rad(-19.0), deg_to_rad(-13.0)) if flip else clampf(raw_ang, deg_to_rad(13.0), deg_to_rad(19.0))) + elev_offset
			elif row == 1:
				combat_ang = (clampf(raw_ang, deg_to_rad(14.0), deg_to_rad(20.0)) if flip else clampf(raw_ang, deg_to_rad(-20.0), deg_to_rad(-14.0))) + elev_offset
			else:
				combat_ang = clampf(raw_ang, deg_to_rad(-8.0), deg_to_rad(8.0)) + elev_offset
			if is_low_ready_side or ready_w < 0.99:
				var low_min_deg := 85.0 if row == 3 else 90.0
				var low_max_deg := 94.0
				var low_ang := clampf(raw_ang, deg_to_rad(low_min_deg), deg_to_rad(low_max_deg)) if flip else clampf(raw_ang, deg_to_rad(-low_max_deg), deg_to_rad(-low_min_deg))
				base_ang = lerp_angle(low_ang, combat_ang, clampf(ready_w, 0.0, 1.0))
			else:
				base_ang = combat_ang
		target_roll = base_ang + deg_to_rad(_muzzle_flip_deg)
	var roll := target_roll
	if not is_shadow:
		_smooth_roll_weapon = target_roll if _arm_roll_snap else lerp_angle(_smooth_roll_weapon, target_roll, _last_roll_smooth_t)
		roll = _smooth_roll_weapon
	sp.global_basis = cam_basis * Basis(Vector3.BACK, roll)
	return roll


func _spawn_dodge_afterimage() -> void:
	var spawn_parent := get_parent().get_node_or_null("EntitiesRoot")
	if spawn_parent == null:
		spawn_parent = get_parent()
	if spawn_parent == null:
		return

	var ghost_root := Node3D.new()
	ghost_root.name = "DodgeAfterimage"
	ghost_root.add_to_group("dodge_afterimages")
	spawn_parent.add_child(ghost_root)

	var tint := Color(0.62, 0.80, 0.96, 0.34)
	var clones: Array[Sprite3D] = []
	for src in _all_part_sprites:
		if not is_instance_valid(src) or not src.visible:
			continue
		var dup := Sprite3D.new()
		dup.texture = src.texture
		dup.hframes = src.hframes
		dup.vframes = src.vframes
		dup.frame = src.frame
		dup.flip_h = src.flip_h
		dup.offset = src.offset
		dup.pixel_size = src.pixel_size
		dup.billboard = src.billboard
		dup.shaded = false
		dup.alpha_cut = SpriteBase3D.ALPHA_CUT_DISABLED
		dup.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		dup.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		dup.modulate = tint
		ghost_root.add_child(dup)
		dup.global_transform = src.global_transform
		clones.append(dup)

	var tw := ghost_root.create_tween()
	tw.set_parallel(true)
	for dup in clones:
		tw.tween_property(dup, "modulate:a", 0.0, 0.18)
	tw.chain().tween_callback(ghost_root.queue_free)


func _update_muzzle_flash(delta: float) -> void:
	if _muzzle_timer > 0.0:
		_muzzle_timer -= delta
		if _muzzle_timer <= 0.0:
			muzzle_flash.visible = false
			muzzle_light.visible = false


func _update_reload_bar() -> void:
	reload_bar_3d.visible = is_reloading
	if is_reloading:
		var pct := clampf(1.0 - (reload_timer.time_left / maxf(reload_duration, 0.01)), 0.0, 1.0)
		reload_fill.scale.x = maxf(0.02, pct)
		reload_fill.position.x = -0.39 * (1.0 - pct)


func _update_camera_occlusion() -> void:
	var space := get_world_3d().direct_space_state
	var cam_pos := camera.global_position
	var player_focus := global_position + Vector3(0.0, 1.05, 0.0)
	var sample_targets := [
		player_focus,
		global_position + Vector3(0.0, 0.48, 0.0),
		global_position + Vector3(-0.35, 0.52, 0.0),
		global_position + Vector3(0.35, 0.52, 0.0),
		global_position + Vector3(-0.45, 1.25, 0.0),
		global_position + Vector3(0.45, 1.25, 0.0),
	]

	var hit_now: Array[Node] = []
	for pt: Vector3 in sample_targets:
		var excludes: Array[RID] = [get_rid()]
		for _step in range(5):
			var q := PhysicsRayQueryParameters3D.create(cam_pos, pt, 193, excludes)
			q.collide_with_areas = true
			q.collide_with_bodies = true
			q.hit_from_inside = true
			var res := space.intersect_ray(q)
			if res.is_empty():
				break
			var col: Object = res["collider"]
			if col is CollisionObject3D:
				excludes.append((col as CollisionObject3D).get_rid())
			var occ_target: Object = col.get_parent() if (col is Area3D and col.get_parent() != null) else col
			if occ_target and occ_target.has_method("set_occluded"):
				if not hit_now.has(occ_target):
					hit_now.append(occ_target)
					occ_target.set_occluded(true)

	for occ in get_tree().get_nodes_in_group("tall_occluders"):
		if not is_instance_valid(occ) or not occ.has_method("set_occluded"):
			continue
		var canopy_pt: Vector3 = occ.get_canopy_world_pos() if occ.has_method("get_canopy_world_pos") else (occ as Node3D).global_position + Vector3(0.0, 2.5, 0.0)
		var canopy_r: float = occ.get_canopy_radius() if occ.has_method("get_canopy_radius") else 2.2
		var closest := Geometry3D.get_closest_point_to_segment(canopy_pt, cam_pos, player_focus)
		var dist_seg := canopy_pt.distance_to(closest)
		var dist_cam := canopy_pt.distance_to(cam_pos)
		if dist_seg <= canopy_r + 0.65 or dist_cam <= canopy_r + 1.45:
			if not hit_now.has(occ):
				hit_now.append(occ)
				occ.set_occluded(true)

	for prev in _occluded_objs:
		if is_instance_valid(prev) and not hit_now.has(prev) and prev.has_method("set_occluded"):
			prev.set_occluded(false)
	_occluded_objs = hit_now


func _clear_occluded_objects() -> void:
	for prev in _occluded_objs:
		if is_instance_valid(prev) and prev.has_method("set_occluded"):
			prev.set_occluded(false)
	_occluded_objs.clear()


func try_dodge() -> void:
	_try_dodge()


func _try_dodge() -> void:
	if not gameplay_active or _is_dead or _is_climbing:
		return
	if _dodge_timer > 0.0 or _dodge_cd_timer > 0.0 or (not training_mode and stamina < dodge_cost):
		return
	if is_reloading:
		is_reloading = false
		_reload_shells_ejected = false
		reload_timer.stop()
		reload_bar_3d.visible = false
	is_crouching = false
	var mv := _camera_xz_from_input(input_ctrl.move_vector)
	if mv.length_squared() > 0.01:
		_dodge_dir = mv.normalized()
	else:
		_dodge_dir = Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y).normalized()

	var cam_r_now := camera_rig.get_horizontal_right() if is_instance_valid(camera_rig) else Vector3.RIGHT
	var cam_f_now := camera_rig.get_horizontal_forward() if is_instance_valid(camera_rig) else Vector3.FORWARD
	var r_x := _dodge_dir.dot(cam_r_now)
	var r_z := -_dodge_dir.dot(cam_f_now)
	if absf(r_x) >= absf(r_z) * 0.85:
		_active_roll_mode = RollMode.SIDE_ROLL
	elif r_z < 0.0:
		_active_roll_mode = RollMode.FORWARD_ROLL
	else:
		_active_roll_mode = RollMode.BACKWARD_ROLL

	var d2 := Vector2(_dodge_dir.x, _dodge_dir.z).normalized()
	var aim2 := _aim_dir_xz.normalized()
	_dodge_is_side_dash = absf(d2.dot(aim2)) <= 0.42
	var aim_right := Vector2(-aim2.y, aim2.x)
	_dodge_side_sign = 1.0 if d2.dot(aim_right) >= 0.0 else -1.0
	_dodge_afterimage_stage = 0
	_dodge_land_dust_emitted = false

	if not training_mode:
		stamina -= dodge_cost
		_dodge_cd_timer = dodge_cooldown
		_stamina_regen_delay = 0.55
	else:
		stamina = max_stamina
		_dodge_cd_timer = 0.08
	_dodge_timer = dodge_duration
	_dodge_iframe_timer = dodge_iframe_duration
	_grass_dodge_boost = 1.0
	AudioManager.play_sfx(&"dodge", -3.0)
	dust_particles.global_position = Vector3(global_position.x, global_position.y + 0.06, global_position.z)
	dust_particles.emitting = true
	dust_particles.restart()
	if _step_dust:
		_step_dust.position = Vector3(0.0, 0.05, 0.0)
		_step_dust.restart()
	camera_rig.add_fov_kick(dodge_fov_punch * 0.45)
	_trigger_squash(1.10, 0.90, 0.14)
	_emit_stats()


func _slerp_vec2(from_v: Vector2, to_v: Vector2, weight: float) -> Vector2:
	if to_v.length_squared() < 0.0001:
		return from_v
	if from_v.length_squared() < 0.0001:
		return to_v.normalized()
	var ang := from_v.angle_to(to_v)
	return from_v.rotated(ang * clampf(weight, 0.0, 1.0)).normalized()


func _trigger_squash(sx: float, sy: float, duration: float = 0.16) -> void:
	if _squash_tween and _squash_tween.is_valid():
		_squash_tween.kill()
	rig_root.scale = Vector3(sx, sy, sx)
	_squash_tween = create_tween()
	_squash_tween.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_squash_tween.tween_property(rig_root, "scale", Vector3.ONE, duration)


func _try_fire(from_auto_stick: bool = false) -> void:
	if not gameplay_active or _is_dead or _is_climbing or is_reloading or _dodge_timer > 0.0 or _fire_cd_timer > 0.0 or _fire_block_timer > 0.0:
		return
	if ammo <= 0:
		if reserve_ammo > 0:
			start_reload()
		elif not from_auto_stick:
			AudioManager.play_sfx(&"empty_click", -2.5)
		return

	ammo -= 1
	_fire_cd_timer = fire_cooldown
	fire_stance_timer = fire_stance_duration
	aim_hold_timer = 0.05
	aim_weight = 1.0
	_combat_aim_lock_timer = combat_aim_lock_duration
	_body_facing_xz = _aim_dir_xz
	_update_aim_and_facing(true)
	_play_weapon_recoil()
	_update_procedural_anim(0.016)

	_muzzle_timer = 0.05
	muzzle_flash.scale = Vector3.ONE * randf_range(0.88, 1.08)
	muzzle_flash.visible = true
	muzzle_light.visible = true
	camera_rig.add_trauma(0.24)
	camera_rig.add_fov_kick(0.85)
	AudioManager.play_sfx(&"shot", -1.0)

	var chest_origin := global_position + Vector3(0.0, lerpf(0.85, 0.78, _crouch_blend), 0.0)
	var muzzle_pos := muzzle_point.global_position
	var ray_origin := muzzle_pos
	var sp := get_world_3d().direct_space_state
	if sp != null and chest_origin.distance_squared_to(muzzle_pos) > 0.0025:
		var ob_q := PhysicsRayQueryParameters3D.create(chest_origin, muzzle_pos, 65, [get_rid()])
		if not sp.intersect_ray(ob_q).is_empty():
			ray_origin = chest_origin

	var to_target := _aim_world_point - ray_origin
	var dir_3d: Vector3
	if to_target.length_squared() > 0.04:
		dir_3d = to_target.normalized()
	else:
		var el_r := deg_to_rad(_aim_elevation_deg)
		dir_3d = Vector3(_aim_dir_xz.x * cos(el_r), sin(el_r), _aim_dir_xz.y * cos(el_r)).normalized()

	var spawn_parent := get_parent().get_node_or_null("EntitiesRoot")
	if spawn_parent == null:
		spawn_parent = get_parent()

	var tracer := Node3D.new()
	tracer.set_script(TRACER_SCRIPT)
	spawn_parent.add_child(tracer)
	tracer.launch_projectile(ray_origin, muzzle_pos, dir_3d, weapon_damage, get_rid(), muzzle_point)

	var shell := Node3D.new()
	shell.set_script(SHELL_SCRIPT)
	spawn_parent.add_child(shell)
	var horiz_aim := Vector3(dir_3d.x, 0.0, dir_3d.z)
	if horiz_aim.length_squared() < 0.001:
		horiz_aim = Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y)
	horiz_aim = horiz_aim.normalized()
	var right_dir := Vector3(-horiz_aim.z, 0.0, horiz_aim.x)
	var cyl_origin := casing_eject_point.global_position if is_instance_valid(casing_eject_point) else muzzle_pos
	shell.eject(cyl_origin, right_dir)

	shot_fired.emit()
	_emit_stats()
	if ammo <= 0 and reserve_ammo > 0:
		start_reload()


func _play_weapon_recoil() -> void:
	var side_sign := -1.0 if _facing_flip else 1.0
	var crouch_damp := lerpf(1.0, 0.62, _crouch_blend)
	_recoil_kick_dist = 0.055 * crouch_damp
	_recoil_kick_vel = 0.35 * crouch_damp
	_muzzle_flip_deg = 10.5 * side_sign * crouch_damp
	_muzzle_flip_vel = 95.0 * side_sign * crouch_damp
	_torso_recoil_deg = 5.0 * crouch_damp
	_torso_recoil_vel = 36.0 * crouch_damp
	var kick_dir := -Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y).normalized()
	_hip_recoil_offset = kick_dir * (0.016 * crouch_damp)


func _ensure_shoulder_caps() -> void:
	if is_instance_valid(_shoulder_cap_l) and is_instance_valid(_shoulder_cap_r):
		return
	var img := Image.create(10, 10, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	var fill := Color8(71, 77, 86, 255)   # #474D56 sleeve slate
	var shade := Color8(62, 67, 74, 255)  # #3E434A sleeve shadow
	var border := Color8(44, 48, 54, 255)
	for y in range(10):
		for x in range(10):
			var dx := (float(x) - 4.5) / 4.2
			var dy := (float(y) - 4.5) / 4.2
			var r := dx * dx + dy * dy
			if r <= 0.62:
				img.set_pixel(x, y, fill if y < 6 else shade)
			elif r <= 0.96:
				img.set_pixel(x, y, border)
	var tex := ImageTexture.create_from_image(img)
	_shoulder_cap_l = Sprite3D.new()
	_shoulder_cap_l.name = "ShoulderCapL"
	_shoulder_cap_l.texture = tex
	shoulder_l_pivot.add_child(_shoulder_cap_l)
	_shoulder_cap_r = Sprite3D.new()
	_shoulder_cap_r.name = "ShoulderCapR"
	_shoulder_cap_r.texture = tex
	shoulder_r_pivot.add_child(_shoulder_cap_r)


func _setup_weapon_flashlight_fx() -> void:
	if not is_instance_valid(flashlight) or is_instance_valid(_beam_cone):
		return
	# Physical under-barrel tactical flashlight mount (rail clamp + body tube + bezel + lens tip)
	if not is_instance_valid(_flashlight_mount):
		_flashlight_mount = Node3D.new()
		_flashlight_mount.name = "FlashlightMount"
		weapon_sprite.add_child(_flashlight_mount)

		var gunmetal_mat := StandardMaterial3D.new()
		gunmetal_mat.albedo_color = Color8(42, 46, 53) # #2A2E35 gunmetal
		gunmetal_mat.roughness = 0.55
		gunmetal_mat.metallic = 0.35

		var bezel_mat := StandardMaterial3D.new()
		bezel_mat.albedo_color = Color8(94, 100, 110) # #5E646E metallic bezel
		bezel_mat.roughness = 0.35
		bezel_mat.metallic = 0.72

		# Rail clamp (0.055 x 0.022 x 0.026 along barrel -Z)
		var clamp_inst := MeshInstance3D.new()
		clamp_inst.name = "RailClamp"
		var clamp_mesh := BoxMesh.new()
		clamp_mesh.size = Vector3(0.026, 0.022, 0.055)
		clamp_mesh.material = gunmetal_mat
		clamp_inst.mesh = clamp_mesh
		clamp_inst.position = Vector3(0.0, 0.024, 0.060)
		clamp_inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_flashlight_mount.add_child(clamp_inst)

		# Body tube (0.115 x 0.036 x 0.034 extending back under barrel from flashlight_px lens tip)
		var tube_inst := MeshInstance3D.new()
		tube_inst.name = "BodyTube"
		var tube_mesh := BoxMesh.new()
		tube_mesh.size = Vector3(0.034, 0.036, 0.115)
		tube_mesh.material = gunmetal_mat
		tube_inst.mesh = tube_mesh
		tube_inst.position = Vector3(0.0, 0.0, 0.066)
		tube_inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_flashlight_mount.add_child(tube_inst)

		# Front bezel (0.024 x 0.042 x 0.040 terminating right at flashlight_px origin z = 0)
		var bezel_inst := MeshInstance3D.new()
		bezel_inst.name = "Bezel"
		var bezel_mesh := BoxMesh.new()
		bezel_mesh.size = Vector3(0.040, 0.042, 0.024)
		bezel_mesh.material = bezel_mat
		bezel_inst.mesh = bezel_mesh
		bezel_inst.position = Vector3(0.0, 0.0, 0.010)
		bezel_inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_flashlight_mount.add_child(bezel_inst)

		_flashlight_lens_tip = Marker3D.new()
		_flashlight_lens_tip.name = "LensTip"
		_flashlight_lens_tip.position = Vector3.ZERO
		_flashlight_mount.add_child(_flashlight_lens_tip)

	# Volumetric soft additive beam cone (under barrel, pointing -Z in flashlight local space)
	var beam_shader := Shader.new()
	beam_shader.code = """
shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;
uniform float beam_alpha = 0.048;
uniform vec3 beam_col = vec3(1.0, 0.95, 0.80);
varying float local_t;
void vertex() {
	local_t = clamp((2.25 - VERTEX.y) / 4.5, 0.0, 1.0);
}
void fragment() {
	float fade_len = pow(smoothstep(0.98, 0.0, local_t), 2.15) * smoothstep(0.0, 0.03, local_t);
	float rim = mix(0.35, 1.0, pow(clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0), 1.35));
	ALBEDO = beam_col;
	ALPHA = clamp(fade_len * rim * beam_alpha, 0.0, 0.14);
}
"""
	_beam_cone_mat = ShaderMaterial.new()
	_beam_cone_mat.shader = beam_shader
	var cone_mesh := CylinderMesh.new()
	cone_mesh.top_radius = 0.026
	cone_mesh.bottom_radius = 1.02
	cone_mesh.height = 4.5
	cone_mesh.radial_segments = 16
	cone_mesh.rings = 1
	cone_mesh.cap_top = false
	cone_mesh.cap_bottom = false
	cone_mesh.material = _beam_cone_mat

	_beam_cone = MeshInstance3D.new()
	_beam_cone.name = "WeaponBeamCone"
	_beam_cone.mesh = cone_mesh
	_beam_cone.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_beam_cone.position = Vector3(0.0, 0.0, -2.25)
	_beam_cone.rotation_degrees = Vector3(90.0, 0.0, 0.0)
	flashlight.add_child(_beam_cone)

	# Crossed light quads so beam volume stays clearly legible at 90-deg side & back-diagonal views
	var quad_shader := Shader.new()
	quad_shader.code = """
shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;
uniform float beam_alpha = 0.036;
uniform vec3 beam_col = vec3(1.0, 0.95, 0.80);
varying float q_t;
varying float q_lat;
void vertex() {
	q_t = clamp((2.25 - VERTEX.y) / 4.5, 0.0, 1.0);
	q_lat = abs(VERTEX.x) / 1.02;
}
void fragment() {
	float half_w = mix(0.026, 0.96, q_t);
	float inside = 1.0 - smoothstep(half_w * 0.38, half_w, q_lat);
	float fade_len = pow(smoothstep(0.98, 0.0, q_t), 2.15) * smoothstep(0.0, 0.03, q_t);
	float view_soft = 0.35 + 0.65 * abs(dot(NORMAL, VIEW));
	ALBEDO = beam_col;
	ALPHA = clamp(fade_len * inside * view_soft * beam_alpha, 0.0, 0.12);
}
"""
	_beam_quad_mat = ShaderMaterial.new()
	_beam_quad_mat.shader = quad_shader
	var q_mesh := QuadMesh.new()
	q_mesh.size = Vector2(2.04, 4.5)
	q_mesh.material = _beam_quad_mat

	_beam_cone_cross = Node3D.new()
	_beam_cone_cross.name = "WeaponBeamCross"
	flashlight.add_child(_beam_cone_cross)

	var quad_h := MeshInstance3D.new()
	quad_h.name = "BeamQuadH"
	quad_h.mesh = q_mesh
	quad_h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	quad_h.position = Vector3(0.0, 0.0, -2.25)
	quad_h.rotation_degrees = Vector3(90.0, 0.0, 0.0)
	_beam_cone_cross.add_child(quad_h)

	var quad_v := MeshInstance3D.new()
	quad_v.name = "BeamQuadV"
	quad_v.mesh = q_mesh
	quad_v.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	quad_v.position = Vector3(0.0, 0.0, -2.25)
	quad_v.rotation = (Basis(Vector3.FORWARD, PI * 0.5) * Basis(Vector3.RIGHT, PI * 0.5)).get_euler()
	_beam_cone_cross.add_child(quad_v)

	# Tiny flat LED lens disc (~35% of old sphere size) mounted flush on front bezel
	var led_mat := StandardMaterial3D.new()
	led_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	led_mat.albedo_color = Color(1.0, 0.96, 0.85, 1.0)
	led_mat.emission_enabled = true
	led_mat.emission = Color(1.0, 0.94, 0.80, 1.0)
	led_mat.emission_energy_multiplier = 2.6
	var led_mesh := CylinderMesh.new()
	led_mesh.top_radius = 0.010
	led_mesh.bottom_radius = 0.010
	led_mesh.height = 0.008
	led_mesh.radial_segments = 8
	led_mesh.material = led_mat
	_weapon_led_dot = MeshInstance3D.new()
	_weapon_led_dot.name = "WeaponLedDot"
	_weapon_led_dot.mesh = led_mesh
	_weapon_led_dot.rotation_degrees = Vector3(90.0, 0.0, 0.0)
	_weapon_led_dot.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if is_instance_valid(_flashlight_lens_tip):
		_flashlight_lens_tip.add_child(_weapon_led_dot)
	else:
		flashlight.add_child(_weapon_led_dot)


func _update_flashlight_mount_pose(weap_row: int, weap_flip: bool, weap_dir: Vector3, actual_grip_px: Vector2 = Vector2(22.0, 16.0)) -> void:
	if not is_instance_valid(_flashlight_mount):
		return
	var show_mount := (weap_row != _get_flashlight_hidden_rear_row())
	_flashlight_mount.visible = show_mount
	if not show_mount:
		return

	var custom_pos: Variant = _get_custom_weapon_flashlight_local_pos(weap_row, weap_flip, actual_grip_px)
	if weap_row == 0:
		var fwd_3d := weap_dir.normalized()
		if fwd_3d.length_squared() < 0.001:
			fwd_3d = Vector3.BACK
		if custom_pos is Vector3:
			_flashlight_mount.position = custom_pos
		else:
			_flashlight_mount.position = Vector3(muzzle_point.position.x, muzzle_point.position.y - 0.044, 0.032)
		var m_up := Vector3.UP if absf(fwd_3d.dot(Vector3.UP)) < 0.98 else Vector3.FORWARD
		_flashlight_mount.look_at(_flashlight_mount.global_position + fwd_3d * 4.0, m_up)
	else:
		var x_sign := -1.0 if weap_flip else 1.0
		if custom_pos is Vector3:
			_flashlight_mount.position = custom_pos
		else:
			_flashlight_mount.position = Vector3(muzzle_point.position.x - 0.118 * x_sign, muzzle_point.position.y - 0.042, 0.014)
		_flashlight_mount.rotation = Vector3(0.0, PI * 0.5 if weap_flip else -PI * 0.5, 0.0)


func _update_weapon_flashlight_pose(
	weap_dir: Vector3,
	aim_3d: Vector3,
	face_3d: Vector3,
	is_sliding: bool,
	is_climbing: bool,
	ready_w: float,
	aim_3d_pitched: Vector3,
	step_dt: float,
	snap_instant: bool
) -> void:
	if not is_instance_valid(flashlight):
		return
	var dir_use := Vector3(weap_dir.x, weap_dir.y, weap_dir.z)
	if dir_use.length_squared() < 0.001:
		dir_use = aim_3d
	dir_use = dir_use.normalized()

	if is_instance_valid(_flashlight_mount) and _flashlight_mount.visible and is_instance_valid(_flashlight_lens_tip):
		flashlight.global_position = _flashlight_lens_tip.global_position
	elif is_instance_valid(_flashlight_mount) and _flashlight_mount.visible:
		flashlight.global_position = _flashlight_mount.global_position
	else:
		flashlight.global_position = muzzle_point.global_position + Vector3(0.0, -0.042, 0.0) - dir_use * 0.02

	var target_dir := dir_use
	if is_reloading or is_sliding or is_climbing:
		# Reload, Roll, and Climb follow the physical weapon barrel angle
		target_dir = dir_use
	else:
		var f_hz := Vector3(face_3d.x, 0.0, face_3d.z)
		if f_hz.length_squared() < 0.0001:
			f_hz = Vector3(_body_facing_xz.x, 0.0, _body_facing_xz.y)
		if f_hz.length_squared() < 0.0001:
			f_hz = Vector3.BACK
		f_hz = f_hz.normalized()
		var low_pitch := deg_to_rad(LOW_READY_ANGLE_DEG)
		var low_target := (f_hz * cos(low_pitch) + Vector3.DOWN * sin(low_pitch)).normalized()

		var to_aim := _aim_world_point - flashlight.global_position
		var to_aim_hz := Vector3(to_aim.x, 0.0, to_aim.z)
		var horiz_aligned := to_aim_hz.length_squared() > 0.04 and to_aim_hz.normalized().dot(Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y)) > 0.25
		var ready_target := to_aim.normalized() if (to_aim.length_squared() > 0.12 and horiz_aligned) else aim_3d_pitched.normalized()
		if ready_target.length_squared() < 0.001:
			ready_target = aim_3d.normalized()

		var stance_t := smoothstep(0.02, 0.98, ready_w)
		target_dir = low_target.slerp(ready_target, stance_t).normalized()

	if snap_instant or _flashlight_dir.length_squared() < 0.001:
		_flashlight_dir = target_dir
	else:
		_flashlight_dir = _flashlight_dir.slerp(target_dir, clampf(step_dt * 16.0, 0.0, 1.0)).normalized()

	var fl_up := Vector3.UP if absf(_flashlight_dir.dot(Vector3.UP)) < 0.98 else Vector3.FORWARD
	flashlight.look_at(flashlight.global_position + _flashlight_dir * 6.0, fl_up)


func _update_flashlight_weather_visuals(instant: bool = false) -> void:
	if not is_instance_valid(flashlight):
		return
	var target_energy := 0.22
	var target_beam_alpha := 0.0
	if _atmo_preset == 2: # Malam
		target_energy = 4.6
		target_beam_alpha = 0.048
	elif _atmo_preset == 1: # Berkabut
		target_energy = 2.1
		target_beam_alpha = 0.024
	else: # Sore Cerah (subtle / non-blowing-out)
		target_energy = 0.22
		target_beam_alpha = 0.0

	if instant:
		flashlight.light_energy = target_energy
	else:
		var tw := create_tween()
		tw.tween_property(flashlight, "light_energy", target_energy, 0.55)

	var show_beam := flashlight.visible and target_beam_alpha > 0.005
	if is_instance_valid(_beam_cone):
		_beam_cone.visible = show_beam
		if _beam_cone_mat:
			_beam_cone_mat.set_shader_parameter("beam_alpha", target_beam_alpha)
	if is_instance_valid(_beam_cone_cross):
		_beam_cone_cross.visible = show_beam
		if _beam_quad_mat:
			_beam_quad_mat.set_shader_parameter("beam_alpha", target_beam_alpha * 0.78)
	if is_instance_valid(_weapon_led_dot):
		_weapon_led_dot.visible = flashlight.visible


func _setup_shadow_caster_rig() -> void:
	if is_instance_valid(_shadow_caster_root):
		return
	if get_parent() != null:
		var sun := get_parent().find_child("DirectionalLight3D", true, false)
		if sun is DirectionalLight3D:
			var lz := (sun as Node3D).global_transform.basis.z
			var lh := Vector3(lz.x, 0.0, lz.z)
			if lh.length_squared() > 0.001:
				_sun_horiz_dir = lh.normalized()

	_shadow_caster_root = Node3D.new()
	_shadow_caster_root.name = "ShadowCasterRig"
	rig_root.add_child(_shadow_caster_root)

	for src in _all_part_sprites:
		if not is_instance_valid(src):
			continue
		var dup := Sprite3D.new()
		dup.name = "Shadow_" + src.name
		dup.texture = src.texture
		dup.hframes = src.hframes
		dup.vframes = src.vframes
		dup.frame = src.frame
		dup.offset = src.offset
		dup.centered = src.centered
		dup.pixel_size = src.pixel_size
		dup.billboard = BaseMaterial3D.BILLBOARD_DISABLED
		dup.double_sided = true
		dup.shaded = false
		dup.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		dup.alpha_cut = SpriteBase3D.ALPHA_CUT_DISCARD
		dup.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		_shadow_caster_root.add_child(dup)
		_shadow_mirrors[src.get_instance_id()] = dup


func _sync_shadow_caster_rig(
	face_3d: Vector3,
	d_dir_vis: Vector3,
	horiz_speed: float,
	dodge_slide_pose: bool,
	slide_blend: float,
	torso_ref: Vector3,
	head_world: Vector3,
	hip_hinge: Vector3,
	shoulder_l_pos: Vector3,
	shoulder_r_pos: Vector3,
	elbow_l_pos: Vector3,
	elbow_r_pos: Vector3,
	uarm_l_vec: Vector3,
	uarm_r_vec: Vector3,
	farm_l_vec: Vector3,
	farm_r_vec: Vector3,
	thigh_dir_l: Vector3,
	thigh_dir_r: Vector3,
	shin_dir_l: Vector3,
	shin_dir_r: Vector3,
	leg_scale_l: float,
	leg_scale_r: float,
	boot_pitch_l: float,
	boot_pitch_r: float,
	weap_world_pos: Vector3,
	weap_dir: Vector3,
	_low_ready_s: bool
) -> void:
	if not is_inside_tree() or not is_instance_valid(_shadow_caster_root):
		return
	var sun_fwd := -_sun_horiz_dir
	var sun_right := sun_fwd.cross(Vector3.UP).normalized()
	if sun_right.length_squared() < 0.001:
		sun_right = Vector3.RIGHT
	var sun_basis := Basis(sun_right, Vector3.UP, -sun_fwd).orthonormalized()

	var s_fwd_dot := face_3d.dot(sun_fwd)
	var s_side_dot := face_3d.dot(sun_right)
	var s_ang := rad_to_deg(atan2(absf(s_side_dot), -s_fwd_dot))
	var s_row := clampi(int(round(s_ang / 45.0)), 0, 4)
	var s_flip := (s_side_dot < 0.0) if (s_row > 0 and s_row < 4) else false
	var s_is_front_rear := (s_row == 0 or s_row == 4)
	var s_using_walk_sheet := (not dodge_slide_pose) and is_on_floor() and (_crouch_blend < 0.25) and (horiz_speed > 0.35) and s_is_front_rear

	var s_roll := -d_dir_vis.dot(sun_right) * deg_to_rad(14.0) * slide_blend if dodge_slide_pose else 0.0
	var s_body_basis := sun_basis * Basis(Vector3.BACK, s_roll)

	var single_ids := [
		elbow_cap_l.get_instance_id(), elbow_cap_r.get_instance_id(),
		knee_cap_l.get_instance_id(), knee_cap_r.get_instance_id(),
		_shoulder_cap_l.get_instance_id(), _shoulder_cap_r.get_instance_id(),
	]
	var walk_s_id := legs_walk_s_sprite.get_instance_id()
	var walk_n_id := legs_walk_n_sprite.get_instance_id()
	var step_idx := posmod(int(floor(_walk_phase / (TAU * 0.25))), 4)

	for src in _all_part_sprites:
		var sid := src.get_instance_id()
		if not _shadow_mirrors.has(sid):
			continue
		var dup: Sprite3D = _shadow_mirrors[sid]
		if not single_ids.has(sid) and sid != walk_s_id and sid != walk_n_id:
			dup.frame = s_row
		if sid != walk_s_id and sid != walk_n_id:
			dup.flip_h = s_flip
	_apply_shadow_9dir_frames(face_3d, sun_fwd, sun_right)

	var leg_mod_vis := not s_using_walk_sheet
	for leg_sp in [pelvis_sprite, thigh_l_sprite, knee_cap_l, shin_l_sprite, thigh_r_sprite, knee_cap_r, shin_r_sprite]:
		(_shadow_mirrors[leg_sp.get_instance_id()] as Sprite3D).visible = leg_mod_vis
	(_shadow_mirrors[boot_l_sprite.get_instance_id()] as Sprite3D).visible = leg_mod_vis and use_split_ankle
	(_shadow_mirrors[boot_r_sprite.get_instance_id()] as Sprite3D).visible = leg_mod_vis and use_split_ankle

	var sh_ws: Sprite3D = _shadow_mirrors[walk_s_id]
	var sh_wn: Sprite3D = _shadow_mirrors[walk_n_id]
	sh_ws.visible = s_using_walk_sheet and (s_row == 0)
	sh_wn.visible = s_using_walk_sheet and (s_row == 4)
	sh_ws.frame = step_idx
	sh_wn.frame = WALK_N_ORDER[step_idx]
	sh_ws.flip_h = false
	sh_wn.flip_h = false

	for sh_arm in [_shoulder_cap_l, _shoulder_cap_r]:
		(_shadow_mirrors[sh_arm.get_instance_id()] as Sprite3D).visible = (s_row != 4)

	var s_side_w := clampf(absf(face_3d.dot(sun_right)), 0.0, 1.0)
	var s_pack_off := -face_3d * lerpf(0.11, 0.215, s_side_w)
	var s_pack_world := torso_ref + s_body_basis.x * s_pack_off.dot(sun_right) + s_body_basis.y * 0.365 + sun_fwd * s_pack_off.dot(sun_fwd)
	var s_pelvis_world := hip_hinge + s_body_basis.y * PELVIS_TUCK_UP_M

	_project_body_plane_part(_shadow_mirrors[pelvis_sprite.get_instance_id()], s_pelvis_world, s_body_basis, PELVIS_CHUNKY_SCALE)
	_project_body_plane_part(sh_ws, hip_hinge, s_body_basis)
	_project_body_plane_part(sh_wn, hip_hinge, s_body_basis)
	_project_body_plane_part(_shadow_mirrors[torso_sprite.get_instance_id()], torso_ref, s_body_basis)
	_project_body_plane_part(_shadow_mirrors[head_sprite.get_instance_id()], head_world, s_body_basis)
	_project_body_plane_part(_shadow_mirrors[backpack_sprite.get_instance_id()], s_pack_world, s_body_basis)

	_project_vertical_limb(_shadow_mirrors[thigh_l_sprite.get_instance_id()], hip_l_pivot.global_position, thigh_dir_l, sun_basis, s_is_front_rear and not dodge_slide_pose, leg_scale_l, dodge_slide_pose)
	_project_vertical_limb(_shadow_mirrors[shin_l_sprite.get_instance_id()], knee_l_pivot.global_position, shin_dir_l, sun_basis, s_is_front_rear and not dodge_slide_pose, leg_scale_l, dodge_slide_pose)
	_project_boot_sprite(_shadow_mirrors[boot_l_sprite.get_instance_id()], ankle_l_pivot.global_position, sun_basis, boot_pitch_l, s_flip)
	_project_vertical_limb(_shadow_mirrors[thigh_r_sprite.get_instance_id()], hip_r_pivot.global_position, thigh_dir_r, sun_basis, s_is_front_rear and not dodge_slide_pose, leg_scale_r, dodge_slide_pose)
	_project_vertical_limb(_shadow_mirrors[shin_r_sprite.get_instance_id()], knee_r_pivot.global_position, shin_dir_r, sun_basis, s_is_front_rear and not dodge_slide_pose, leg_scale_r, dodge_slide_pose)
	_project_boot_sprite(_shadow_mirrors[boot_r_sprite.get_instance_id()], ankle_r_pivot.global_position, sun_basis, boot_pitch_r, s_flip)

	_project_upright_part(_shadow_mirrors[knee_cap_l.get_instance_id()], knee_l_pivot.global_position, sun_fwd, sun_right, 0.0, 1.05)
	_project_upright_part(_shadow_mirrors[knee_cap_r.get_instance_id()], knee_r_pivot.global_position, sun_fwd, sun_right, 0.0, 1.05)

	_project_upright_part(_shadow_mirrors[_shoulder_cap_l.get_instance_id()], shoulder_l_pos, sun_fwd, sun_right, 0.0, 1.0)
	_project_upper_arm_limb(_shadow_mirrors[upper_arm_l_sprite.get_instance_id()], shoulder_l_pos, uarm_l_vec, sun_basis, s_row, s_flip, false, &"none")
	_project_upright_part(_shadow_mirrors[elbow_cap_l.get_instance_id()], elbow_l_pos, sun_fwd, sun_right, 0.0, 1.0)
	_project_forearm_limb(_shadow_mirrors[forearm_l_sprite.get_instance_id()], elbow_l_pos, elbow_l_pos + farm_l_vec, farm_l_vec, sun_basis, s_row, s_flip, 1.0, face_3d, &"none")

	_project_upright_part(_shadow_mirrors[_shoulder_cap_r.get_instance_id()], shoulder_r_pos, sun_fwd, sun_right, 0.0, 1.0)
	_project_upper_arm_limb(_shadow_mirrors[upper_arm_r_sprite.get_instance_id()], shoulder_r_pos, uarm_r_vec, sun_basis, s_row, s_flip, false, &"none")
	_project_upright_part(_shadow_mirrors[elbow_cap_r.get_instance_id()], elbow_r_pos, sun_fwd, sun_right, 0.0, 1.0)
	_project_forearm_limb(_shadow_mirrors[forearm_r_sprite.get_instance_id()], elbow_r_pos, elbow_r_pos + farm_r_vec, farm_r_vec, sun_basis, s_row, s_flip, 1.0, face_3d, &"none")

	var s_low_s := (s_row == 0) and (not is_reloading) and (not dodge_slide_pose) and (aim_weight < 0.45)
	var sh_w: Sprite3D = _shadow_mirrors[weapon_sprite.get_instance_id()]
	var sw_row := _get_weapon_row_override(sh_w.frame if _is_16dir_rig() else s_row, s_low_s)
	var sw_flip := false if s_low_s else s_flip
	sh_w.frame = sw_row
	sh_w.flip_h = sw_flip
	_project_weapon_sprite(sh_w, weap_world_pos, weap_dir, sun_basis, sw_row, sw_flip, deg_to_rad(-40.0) if s_low_s else 0.0, dodge_slide_pose, false, true)


func try_reload() -> void:
	start_reload()


func start_reload() -> void:
	if not gameplay_active or _is_dead or _dodge_timer > 0.0 or _is_climbing:
		return
	if is_reloading:
		return
	if not training_mode and (ammo >= mag_size or reserve_ammo <= 0):
		return
	if training_mode and reserve_ammo < mag_size:
		reserve_ammo = initial_reserve_ammo
	is_reloading = true
	_reload_shells_ejected = false
	AudioManager.play_sfx(&"reload_start", -3.0)
	reload_timer.start()
	_emit_stats()


func _eject_reload_shells() -> void:
	var spawn_parent := get_parent().get_node_or_null("EntitiesRoot")
	if spawn_parent == null:
		spawn_parent = get_parent()
	if spawn_parent == null:
		return
	var dir_3d := Vector3(_body_facing_xz.x, 0.0, _body_facing_xz.y).normalized()
	var right_dir := Vector3(-dir_3d.z, 0.0, dir_3d.x)
	var base_origin := casing_eject_point.global_position if is_instance_valid(casing_eject_point) else weapon_pivot.global_position
	var shell_count := clampi(mag_size - ammo, 2, 3)
	for i in range(shell_count):
		var shell := Node3D.new()
		shell.set_script(SHELL_SCRIPT)
		spawn_parent.add_child(shell)
		var spread_dir := (-right_dir + dir_3d * randf_range(-0.35, 0.35) + Vector3(0.0, randf_range(0.05, 0.25), 0.0)).normalized()
		var origin := base_origin + Vector3(0.0, float(i) * 0.012, 0.0)
		shell.eject(origin, spread_dir)


func _on_reload_timer_timeout() -> void:
	if not is_reloading:
		return
	is_reloading = false
	_reload_shells_ejected = false
	reload_timer.stop()
	var needed := maxi(0, mag_size - ammo)
	var taken := mini(needed, reserve_ammo)
	ammo += taken
	reserve_ammo -= taken
	AudioManager.play_sfx(&"reload_done", -2.5)
	_emit_stats()


func _emit_stats() -> void:
	stats_changed.emit(hp, max_hp, stamina, max_stamina, ammo, mag_size, reserve_ammo, is_reloading)


func is_climbing() -> bool:
	return _is_climbing


func get_weapon_stance_name() -> String:
	if _is_climbing:
		return "CLIMBING"
	if _dodge_timer > 0.0:
		return "ROLL"
	return "SIAGA" if aim_weight >= 0.45 else "LOW_READY"


func get_crosshair_aim_info() -> Dictionary:
	var rel_prog := clampf(1.0 - (reload_timer.time_left / maxf(reload_duration, 0.01)), 0.0, 1.0) if is_reloading else 0.0
	var move_r := clampf(Vector2(velocity.x, velocity.z).length() / maxf(move_speed, 0.1), 0.0, 1.25)
	return {
		"aim_world_point": _aim_world_point,
		"is_enemy": _aim_target_is_enemy,
		"move_ratio": move_r,
		"is_crouching": is_crouching or _crouch_blend > 0.35,
		"is_reloading": is_reloading,
		"reload_progress": rel_prog,
		"elevation_deg": _aim_elevation_deg,
	}


func _try_start_climb() -> bool:
	if not gameplay_active or _is_dead or _is_climbing:
		return false
	var ledge_info := _find_climb_ledge()
	if ledge_info.is_empty():
		return false
	is_crouching = false
	_crouch_blend = 0.0
	_update_crouch_collision(0.0)
	if is_reloading:
		is_reloading = false
		_reload_shells_ejected = false
		reload_timer.stop()
		reload_bar_3d.visible = false
	if _dodge_timer > 0.0:
		_dodge_timer = 0.0
		_was_dodging = false
		_dodge_afterimage_stage = 0
		camera_rig.set_dodge_camera_effect(0.0, 0.0, 0.0)
	_jump_buffer_timer = 0.0
	_coyote_timer = 0.0
	velocity = Vector3.ZERO
	_is_climbing = true
	_climb_timer = 0.0
	_climb_start_pos = global_position
	_climb_ledge_pos = ledge_info["ledge"]
	_climb_edge_grab_pos = ledge_info["edge"]
	_climb_wall_pos = ledge_info["wall"]
	_climb_dir = ledge_info["dir"]
	_climb_shadow_y = _last_floor_y
	_body_facing_xz = Vector2(_climb_dir.x, _climb_dir.z).normalized()
	if is_instance_valid(collision_shape):
		collision_shape.disabled = true
	AudioManager.play_sfx(&"dodge", -6.5)
	_trigger_squash(0.92, 1.09, 0.14)
	_emit_stats()
	return true


func _find_climb_ledge() -> Dictionary:
	var sp := get_world_3d().direct_space_state
	if sp == null:
		return {}
	const CLIMB_MASK := 97
	var exclude_list := [get_rid()]
	var cap_r := 0.58
	if is_instance_valid(collision_shape) and collision_shape.shape is CapsuleShape3D:
		cap_r = (collision_shape.shape as CapsuleShape3D).radius

	var candidates: Array[Vector3] = []
	var mv := _camera_xz_from_input(input_ctrl.move_vector)
	if mv.length_squared() > 0.04:
		candidates.append(Vector3(mv.x, 0.0, mv.z).normalized())
	else:
		var f_dir := Vector3(_body_facing_xz.x, 0.0, _body_facing_xz.y)
		if f_dir.length_squared() > 0.01:
			candidates.append(f_dir.normalized())
		var a_dir := Vector3(_aim_dir_xz.x, 0.0, _aim_dir_xz.y)
		if a_dir.length_squared() > 0.01:
			var a_norm := a_dir.normalized()
			if candidates.is_empty() or candidates[0].dot(a_norm) < 0.94:
				candidates.append(a_norm)

	var ray_reach := maxf(climb_check_distance, cap_r + 0.18)
	var head_sphere := SphereShape3D.new()
	head_sphere.radius = 0.30

	for dir in candidates:
		# Ray 1: Chest/Waist detector (+0.48m, fallback to min_climb_height - 0.03m for ~0.40m curbs)
		var hit1: Dictionary = {}
		var probe_heights: Array[float] = [0.48, maxf(0.18, min_climb_height - 0.03)]
		for probe_h in probe_heights:
			var o1 := global_position + Vector3(0.0, probe_h, 0.0)
			var q1 := PhysicsRayQueryParameters3D.create(o1, o1 + dir * ray_reach, CLIMB_MASK, exclude_list)
			hit1 = sp.intersect_ray(q1)
			if not hit1.is_empty():
				break
		if hit1.is_empty():
			continue
		var col1 = hit1.get("collider")
		if col1 is CollisionObject3D and ((col1 as CollisionObject3D).collision_layer & 32) != 0:
			continue
		if absf((hit1.normal as Vector3).y) > 0.65:
			continue

		# Ray 2: Overhead wall/height clearance (+max_climb_height + 0.15m)
		var o2 := global_position + Vector3(0.0, max_climb_height + 0.15, 0.0)
		var q2 := PhysicsRayQueryParameters3D.create(o2, o2 + dir * (ray_reach + 0.25), CLIMB_MASK, exclude_list)
		if not sp.intersect_ray(q2).is_empty():
			continue

		var wall_in := -Vector3(float(hit1.normal.x), 0.0, float(hit1.normal.z))
		wall_in = wall_in.normalized() if wall_in.length_squared() > 0.01 else dir
		var step_dir := (dir * 0.35 + wall_in * 0.65).normalized()
		var hit1_pos: Vector3 = hit1.position

		# Ray 3: Downward probe onto top surface past the obstacle face
		var hit3: Dictionary = {}
		var inward_offsets: Array[float] = [0.24, 0.12]
		for inward_m in inward_offsets:
			var probe_xz: Vector3 = Vector3(hit1_pos.x, global_position.y, hit1_pos.z) + step_dir * inward_m
			var o3_top: Vector3 = probe_xz + Vector3(0.0, max_climb_height + 0.20, 0.0)
			var o3_bot: Vector3 = probe_xz + Vector3(0.0, min_climb_height - 0.12, 0.0)
			var q3 := PhysicsRayQueryParameters3D.create(o3_top, o3_bot, CLIMB_MASK, exclude_list)
			var cand3 := sp.intersect_ray(q3)
			if not cand3.is_empty() and (cand3.normal as Vector3).y >= 0.65:
				hit3 = cand3
				break
		if hit3.is_empty():
			continue
		var col3 = hit3.get("collider")
		if col3 is CollisionObject3D and ((col3 as CollisionObject3D).collision_layer & 32) != 0:
			continue

		var hit3_pos: Vector3 = hit3.position
		var ledge_y := float(hit3_pos.y)
		var h_delta := ledge_y - global_position.y
		if h_delta < min_climb_height or h_delta > max_climb_height:
			continue

		var landing_pos: Vector3 = Vector3(hit1_pos.x, ledge_y, hit1_pos.z) + step_dir * 0.34
		# Confirm solid footing at final landing XZ; fall back to hit3 spot if obstacle is narrow
		var foot_q := PhysicsRayQueryParameters3D.create(
			landing_pos + Vector3(0.0, 0.18, 0.0),
			landing_pos - Vector3(0.0, 0.20, 0.0),
			CLIMB_MASK,
			exclude_list
		)
		var foot_hit := sp.intersect_ray(foot_q)
		if foot_hit.is_empty() or absf(float(foot_hit.position.y) - ledge_y) > 0.16:
			landing_pos = hit3_pos
		else:
			landing_pos.y = float(foot_hit.position.y)

		# Confirm obstacle-free headroom above landing spot (body & head)
		var blocked := false
		var check_heights: Array[float] = [0.55, 1.05]
		for h_check in check_heights:
			var sq := PhysicsShapeQueryParameters3D.new()
			sq.shape = head_sphere
			sq.collision_mask = CLIMB_MASK
			sq.exclude = exclude_list
			sq.transform = Transform3D(Basis.IDENTITY, landing_pos + Vector3(0.0, h_check, 0.0))
			if not sp.intersect_shape(sq, 1).is_empty():
				blocked = true
				break
		if blocked:
			continue

		var edge_grab := Vector3(hit1_pos.x, ledge_y, hit1_pos.z)
		var wall_stand := Vector3(hit1_pos.x, global_position.y, hit1_pos.z) - step_dir * maxf(cap_r * 0.90, 0.22)
		return {"ledge": landing_pos, "edge": edge_grab, "wall": wall_stand, "dir": step_dir}

	return {}
